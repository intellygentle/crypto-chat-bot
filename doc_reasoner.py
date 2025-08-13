# doc_reasoner.py
import re
from collections import defaultdict
from typing import List, Dict, Tuple
from pathlib import Path

# Heuristic patterns to detect procedure-like content and status claims
STEP_PATTERNS = [
    r'^\s*\d+\.',           # numbered steps "1. ..."
    r'^\s*step\b',          # lines starting with 'step'
    r'^\s*-\s',             # bullet lines "- "
    r'\bhow to\b',
    r'\binstructions?\b',
    r'\bexample\b',
    r'\bcommand\b',
    r'\bcurl\b',
    r'\brpc\b',
    r'\bendpoint\b',
    r'https?://',
    r'\bfaucet\b',
    r'\bgeth\b',
    r'\bsolana\b',
    r'\btransfer\b',
    r'\bwallet\b',
]

# Positive (live) and negative (not live) claim indicators
POSITIVE_STATUS_PATTERNS = [
    r'\bis\s+live\b',
    r'\bis\s+launched\b',
    r'\bis\s+available\b',
    r'\bis\s+open\b',
    r'\bis\s+active\b',
    r'\bnow\s+live\b',
    r'\bgo\s+live\b',
    r'\bpublic\s+mainnet\b',
]
NEGATIVE_STATUS_PATTERNS = [
    r'\bnot\s+live\b',
    r'\bnot\s+yet\b',
    r'\bcoming\s+soon\b',
    r'\bplanned\b',
    r'\bpermissioned\b',
    r'\bprivate\b',
    r'\brestricted\b',
    r'\bclosed\b',
    r'\bpaused\b',
]

def _count_matches(patterns: List[str], text: str) -> int:
    count = 0
    for p in patterns:
        count += len(re.findall(p, text, flags=re.I | re.M))
    return count

def _normalize_text(s: str) -> str:
    return " ".join(s.split())

def analyze_documents(metadata_list: List[Dict]) -> Dict[str, Dict]:
    """
    Build a mapping of source -> aggregated content & signals.
    metadata_list: list of metadata objects saved in vectorstore (each has 'source', 'text', maybe 'file_hash', 'project')
    Returns a dict: { source_path: { 'text': combined_text, 'procedural_score': int, 'len': int, 'positive':int, 'negative':int } }
    """
    src_bucket = defaultdict(list)
    for meta in metadata_list:
        src = meta.get("source")
        txt = meta.get("text", "")
        if src:
            src_bucket[src].append(txt)

    result = {}
    for src, texts in src_bucket.items():
        combined = "\n\n".join(texts)
        norm = _normalize_text(combined)
        procedural_score = _count_matches(STEP_PATTERNS, combined)
        positive = _count_matches(POSITIVE_STATUS_PATTERNS, combined)
        negative = _count_matches(NEGATIVE_STATUS_PATTERNS, combined)
        length = len(norm)
        result[src] = {
            "text": combined,
            "procedural_score": procedural_score,
            "positive_claims": positive,
            "negative_claims": negative,
            "length": length
        }
    return result

def decide_authoritative_source(doc_signals: Dict[str, Dict]) -> Tuple[List[str], Dict]:
    """
    Decide which source(s) should be treated as authoritative for operational/how-to guidance:
    - Prefer sources with high procedural_score (they contain explicit step-by-step guidance).
    - If none have procedural content, prefer the longest / most informative doc(s).
    Returns:
      (ordered_sources, chosen_source_info)
    ordered_sources: list of source paths in preferred order
    chosen_source_info: the single top authoritative source's signals (or {} if none)
    """
    if not doc_signals:
        return [], {}

    # compute an authority score per doc
    scores = []
    for src, sig in doc_signals.items():
        # authority = procedurality * 10 + length_in_kb (scaled)
        proc = sig.get("procedural_score", 0)
        length = sig.get("length", 0)
        positive = sig.get("positive_claims", 0)
        negative = sig.get("negative_claims", 0)
        score = proc * 10 + (length / 1000.0) + positive * 5 - negative * 2
        scores.append((score, src, sig))

    # sort descending by score
    scores.sort(reverse=True, key=lambda x: x[0])
    ordered_sources = [s for _, s, _ in scores]
    chosen = scores[0][2] if scores else {}
    chosen_src = scores[0][1] if scores else None
    return ordered_sources, {"source": chosen_src, **chosen} if chosen_src else {}

def extract_status_conclusion(doc_signals: Dict[str, Dict]) -> Tuple[str, Dict]:
    """
    If documents express a status (live/not live), reconcile:
      - Count positive vs negative claims across sources, weigh by authority
      - If conflicting but a top source has procedural evidence, prefer that source's status
    Returns:
      (summary_text, decision_details)
    """
    # build scores by source
    ordered_sources, top_info = decide_authoritative_source(doc_signals)
    # aggregate weighted votes
    total_pos = 0.0
    total_neg = 0.0
    votes = []
    for src, sig in doc_signals.items():
        # weight by a simple proxy: procedural_score*2 + length/1000
        weight = sig.get("procedural_score", 0) * 2 + (sig.get("length", 0) / 1000.0) + 1.0
        pos = sig.get("positive_claims", 0)
        neg = sig.get("negative_claims", 0)
        total_pos += pos * weight
        total_neg += neg * weight
        votes.append((src, pos, neg, weight))

    # Decision rule:
    # - If total_pos > total_neg by margin -> "live"
    # - If total_neg > total_pos -> "not_live"
    # - If close or zero, "unknown"
    if total_pos == 0 and total_neg == 0:
        return "unknown", {"total_pos": total_pos, "total_neg": total_neg, "votes": votes, "top_info": top_info}

    if total_pos > total_neg * 1.05:  # small margin
        decision = "live"
    elif total_neg > total_pos * 1.05:
        decision = "not_live"
    else:
        # If conflicting but top_info has procedural evidence, prefer its status
        top_src = top_info.get("source")
        if top_src:
            top_pos = doc_signals[top_src].get("positive_claims", 0)
            top_neg = doc_signals[top_src].get("negative_claims", 0)
            if top_pos > top_neg:
                decision = "live"
            elif top_neg > top_pos:
                decision = "not_live"
            else:
                decision = "unknown"
        else:
            decision = "unknown"

    summary = (
        f"Status inference: weighted positive={total_pos:.1f}, negative={total_neg:.1f} => decision='{decision}'. "
        "When conflicts exist, preference is given to documents containing concrete step-by-step "
        "procedural evidence (commands, endpoints, faucets, sample requests)."
    )
    details = {"total_pos": total_pos, "total_neg": total_neg, "votes": votes, "top_info": top_info}
    return decision, details

def build_context_for_query(metadata_list: List[Dict], user_question: str, project: str = None, max_snippet_chars: int = 1200) -> List[str]:
    """
    Given full vectorstore.metadata list and a user query, produce prioritized context snippets.
    Behavior:
      - Analyze each source (document) for procedural evidence and status claims
      - Decide authoritative source(s)
      - Produce a reconciliation summary explaining which doc(s) are considered authoritative for the user's question
      - Return a list of text blocks (first block = reconciliation summary), followed by authoritative doc snippets, then additional context.
    """
    doc_signals = analyze_documents(metadata_list)
    if not doc_signals:
        return []

    ordered_sources, top_info = decide_authoritative_source(doc_signals)
    decision, details = extract_status_conclusion(doc_signals)

    blocks = []
    # Reconciliation summary block
    summary_lines = []
    summary_lines.append("RECONCILIATION SUMMARY:")
    summary_lines.append(f"- Query: {user_question}")
    summary_lines.append(f"- Inferred status on core operational claim (live/not live/unknown): {decision}")
    if top_info.get("source"):
        summary_lines.append(f"- Top authoritative document: {top_info.get('source')}")
        summary_lines.append(f"  (procedural_score={top_info.get('procedural_score',0)}, length={top_info.get('length',0)})")
    summary_lines.append("- Rule: Prefer documents with concrete step-by-step instructions and concrete endpoints for 'how-to' guidance.")
    summary_lines.append("- If documents conflict, the assistant will favor the authoritative doc for actionable steps and will explicitly mention conflicts and where they come from.")
    blocks.append("\n".join(summary_lines))

    # Add authoritative document(s) content first (full text if possible, truncated to max_snippet_chars per chunk)
    for src in ordered_sources:
        sig = doc_signals[src]
        # include the most authoritative first, but limit snippet length to avoid overlong prompts
        text = sig.get("text", "").strip()
        if not text:
            continue
        # Split long text into chunks of max_snippet_chars if needed
        # But keep source header on each chunk
        start = 0
        while start < len(text):
            snippet = text[start:start + max_snippet_chars]
            header = f"Source: {src}\n"
            blocks.append(header + "\n" + snippet)
            start += max_snippet_chars
    return blocks
