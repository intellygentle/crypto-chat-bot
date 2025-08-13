# # utils.py
# import os
# import json
# import hashlib
# from typing import List
# from pathlib import Path

# # PDF
# import pypdf
# # DOCX
# import docx
# # OCR
# from PIL import Image
# import pytesseract
# # BLIP captioning (transformers)
# import warnings

# def compute_file_hash(path: str) -> str:
#     """
#     Compute a SHA256 hash for a file's content.
#     Used for detecting content changes even if timestamps don't change.
#     """
#     h = hashlib.sha256()
#     with open(path, "rb") as f:
#         for chunk in iter(lambda: f.read(8192), b""):
#             h.update(chunk)
#     return h.hexdigest()

# def extract_text_from_pdf(path: str) -> str:
#     texts = []
#     with open(path, "rb") as fh:
#         reader = pypdf.PdfReader(fh)
#         for page in reader.pages:
#             try:
#                 t = page.extract_text() or ""
#                 texts.append(t)
#             except Exception:
#                 continue
#     return "\n".join(texts)

# def extract_text_from_docx(path: str) -> str:
#     doc = docx.Document(path)
#     paragraphs = [p.text for p in doc.paragraphs if p.text]
#     return "\n".join(paragraphs)

# def extract_text_from_textfile(path: str) -> str:
#     with open(path, "r", encoding="utf-8", errors="ignore") as f:
#         return f.read()

# def ocr_image(path: str) -> str:
#     img = Image.open(path)
#     text = pytesseract.image_to_string(img)
#     return text

# # Lazy load BLIP model (cache)
# _BLIP_PIPELINE = None
# def _load_blip():
#     global _BLIP_PIPELINE
#     if _BLIP_PIPELINE is not None:
#         return _BLIP_PIPELINE
#     try:
#         from transformers import BlipForConditionalGeneration, BlipProcessor
#         import torch
#         model_name = "Salesforce/blip-image-captioning-base"
#         processor = BlipProcessor.from_pretrained(model_name)
#         model = BlipForConditionalGeneration.from_pretrained(model_name)
#         device = "cuda" if torch.cuda.is_available() else "cpu"
#         model.to(device)
#         _BLIP_PIPELINE = (processor, model, device)
#         return _BLIP_PIPELINE
#     except Exception as e:
#         warnings.warn(f"BLIP model not available: {e}. Falling back to OCR-only for images.")
#         _BLIP_PIPELINE = None
#         return None

# def caption_with_blip(path: str) -> str:
#     pipeline = _load_blip()
#     if pipeline is None:
#         return ""
#     processor, model, device = pipeline
#     image = Image.open(path).convert("RGB")
#     inputs = processor(images=image, return_tensors="pt").to(device)
#     out = model.generate(**inputs)
#     caption = processor.decode(out[0], skip_special_tokens=True)
#     return caption

# def image_to_text_and_caption(path: str) -> str:
#     texts = []
#     caption = ""
#     try:
#         caption = caption_with_blip(path)
#     except Exception:
#         caption = ""
#     ocr = ""
#     try:
#         ocr = ocr_image(path)
#     except Exception:
#         ocr = ""
#     combined = ""
#     if caption:
#         combined += f"Image caption (BLIP): {caption}\n\n"
#     if ocr:
#         combined += f"Image OCR text: {ocr}\n\n"
#     if not combined:
#         combined = ""
#     return combined.strip()

# def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 150) -> List[str]:
#     text = text.replace("\r\n", "\n")
#     if len(text) <= chunk_size:
#         return [text]
#     chunks = []
#     start = 0
#     while start < len(text):
#         end = start + chunk_size
#         chunk = text[start:end]
#         if "\n" in chunk:
#             last_nl = chunk.rfind("\n")
#             if last_nl > int(chunk_size * 0.4):
#                 end = start + last_nl
#                 chunk = text[start:end]
#         chunks.append(chunk.strip())
#         start = end - overlap
#         if start < 0:
#             start = 0
#         if start >= len(text):
#             break
#     return chunks

# def simple_chat_prompt(user_question: str, context_texts: List[str], project: str = None) -> str:
#     header = "You are Crypto Companion, a helpful assistant specialized in on-chain project docs and testnets."
#     if project:
#         header += f" The user asked specifically about: {project}."
#     ctx = "\n\n".join(context_texts) if context_texts else "No context found."
#     prompt = (
#         f"{header}\n\nUse the following extracted document snippets to answer the user's question.\n\n"
#         f"DOCUMENT SNIPPETS:\n{ctx}\n\nQUESTION: {user_question}\n\n"
#         "Answer concisely and provide step-by-step guidance where appropriate. If instructions involve testnet RPC/faucet/explorer, include safe example commands and warnings about private key security."
#     )
#     return prompt

# def load_and_split_docs(path: str):
#     """
#     Load a document or image from path, extract text, and split into chunks.
#     Returns a list of chunk strings.
#     """
#     path_lower = path.lower()
#     text_content = ""

#     try:
#         if path_lower.endswith(".pdf"):
#             text_content = extract_text_from_pdf(path)
#         elif path_lower.endswith(".docx"):
#             text_content = extract_text_from_docx(path)
#         elif path_lower.endswith(".txt") or path_lower.endswith(".md"):
#             text_content = extract_text_from_textfile(path)
#         elif path_lower.endswith((".png", ".jpg", ".jpeg")):
#             text_content = image_to_text_and_caption(path)
#         else:
#             raise ValueError(f"Unsupported file type: {path}")
#     except Exception as e:
#         raise RuntimeError(f"Failed to read {path}: {e}")

#     if not text_content.strip():
#         return []

#     return chunk_text(text_content)

# def discover_project_names(projects_dir: Path) -> List[str]:
#     names = []
#     if not projects_dir.exists():
#         return names
#     for f in projects_dir.glob("*.json"):
#         try:
#             data = json.loads(f.read_text(encoding="utf-8"))
#             name = data.get("project") or data.get("name") or f.stem
#             names.append(str(name))
#         except Exception:
#             names.append(f.stem)
#     return names

# def load_projects() -> dict:
#     projects_path = Path("projects")
#     projects = {}
#     if not projects_path.exists():
#         return projects
#     for f in projects_path.glob("*.json"):
#         try:
#             data = json.loads(f.read_text(encoding="utf-8"))
#             key = data.get("project") or data.get("name") or f.stem
#             projects[key] = data
#         except Exception:
#             continue
#     return projects


# utils.py
import os
import hashlib
import json
from typing import List
from pathlib import Path

# PDF
import pypdf

# DOCX
import docx

# OCR
from PIL import Image
import pytesseract

# BLIP captioning (transformers)
import warnings


def compute_file_hash(path: str) -> str:
    """
    Compute SHA256 hash of a file's binary contents.
    Used to detect changes even if modification time is unchanged.
    """
    sha256 = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def extract_text_from_pdf(path: str) -> str:
    texts = []
    with open(path, "rb") as fh:
        reader = pypdf.PdfReader(fh)
        for page in reader.pages:
            try:
                t = page.extract_text() or ""
                texts.append(t)
            except Exception:
                continue
    return "\n".join(texts)


def extract_text_from_docx(path: str) -> str:
    doc = docx.Document(path)
    paragraphs = [p.text for p in doc.paragraphs if p.text]
    return "\n".join(paragraphs)


def extract_text_from_textfile(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def ocr_image(path: str) -> str:
    img = Image.open(path)
    text = pytesseract.image_to_string(img)
    return text


# Lazy load BLIP model (cache)
_BLIP_PIPELINE = None
def _load_blip():
    global _BLIP_PIPELINE
    if _BLIP_PIPELINE is not None:
        return _BLIP_PIPELINE
    try:
        from transformers import BlipForConditionalGeneration, BlipProcessor
        import torch
        model_name = "Salesforce/blip-image-captioning-base"
        processor = BlipProcessor.from_pretrained(model_name)
        model = BlipForConditionalGeneration.from_pretrained(model_name)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model.to(device)
        _BLIP_PIPELINE = (processor, model, device)
        return _BLIP_PIPELINE
    except Exception as e:
        warnings.warn(f"BLIP model not available: {e}. Falling back to OCR-only for images.")
        _BLIP_PIPELINE = None
        return None


def caption_with_blip(path: str) -> str:
    """
    Return a caption string for the image using BLIP. Raises or returns empty if not available.
    """
    pipeline = _load_blip()
    if pipeline is None:
        return ""
    processor, model, device = pipeline
    image = Image.open(path).convert("RGB")
    inputs = processor(images=image, return_tensors="pt").to(device)
    out = model.generate(**inputs)
    caption = processor.decode(out[0], skip_special_tokens=True)
    return caption


def image_to_text_and_caption(path: str) -> str:
    """
    Try BLIP captioning first for diagrams. Then append OCR text (if any).
    Return combined descriptive text.
    """
    caption = ""
    try:
        caption = caption_with_blip(path)
    except Exception:
        caption = ""
    ocr = ""
    try:
        ocr = ocr_image(path)
    except Exception:
        ocr = ""

    combined = ""
    if caption:
        combined += f"Image caption (BLIP): {caption}\n\n"
    if ocr:
        combined += f"Image OCR text: {ocr}\n\n"
    return combined.strip()


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 150) -> List[str]:
    text = text.replace("\r\n", "\n")
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        if "\n" in chunk:
            last_nl = chunk.rfind("\n")
            if last_nl > int(chunk_size * 0.4):
                end = start + last_nl
                chunk = text[start:end]
        chunks.append(chunk.strip())
        start = end - overlap
        if start < 0:
            start = 0
        if start >= len(text):
            break
    return chunks


def load_and_split_docs(path: str):
    """
    Load a document or image from path, extract text, and split into chunks.
    Returns a list of chunk strings.
    """
    path_lower = path.lower()
    text_content = ""

    try:
        if path_lower.endswith(".pdf"):
            text_content = extract_text_from_pdf(path)
        elif path_lower.endswith(".docx"):
            text_content = extract_text_from_docx(path)
        elif path_lower.endswith(".txt") or path_lower.endswith(".md"):
            text_content = extract_text_from_textfile(path)
        elif path_lower.endswith((".png", ".jpg", ".jpeg")):
            text_content = image_to_text_and_caption(path)
        else:
            raise ValueError(f"Unsupported file type: {path}")
    except Exception as e:
        raise RuntimeError(f"Failed to read {path}: {e}")

    if not text_content.strip():
        return []

    return chunk_text(text_content)

# utils.py (replace existing simple_chat_prompt with this version)

def simple_chat_prompt(user_question: str, context_texts: List[str], project: str = None) -> str:
    """
    Enhanced prompt:
    - Includes a reconciliation summary (first context item) explaining which doc(s) are authoritative.
    - Strictly instructs LLM to not invent details and to prefer authoritative docs for procedures.
    - Ask the model to mention conflicting docs if relevant.
    """
    header = (
        "You are Crypto Companion, an expert assistant specialized in on-chain project docs, "
        "testnets, and developer operations. You have been given the following RECONCILIATION and DOCUMENT SNIPPETS which "
        "were assembled by a document-reasoning layer."
    )
    if project:
        header += f" The user is asking about: {project}."

    # context_texts expected to be ordered: first element is reconciliation summary
    ctx = "\n\n---\n\n".join(context_texts) if context_texts else "No relevant context was found."

    instructions = """
INSTRUCTIONS FOR THE ASSISTANT:
1. Rely ONLY on the provided reconciliation summary and document snippets. Do NOT invent commands, URLs, or procedures that are not present in the snippets.
2. If snippets conflict, follow the reconciliation summary's guidance and favor the authoritative document for step-by-step instructions.
3. Answer clearly: give a short direct answer first, then expand with supporting details extracted verbatim (or paraphrased closely) from the provided snippets.
4. If asked "how-to" or for steps, produce numbered steps that directly reflect the authoritative snippet's instructions. Quote exact commands/URLs **only if they appear in the snippets**.
5. If a topic appears in multiple documents and the documents disagree, explicitly mention that there is disagreement, say which document you consider authoritative for the steps, and why (e.g., contains explicit procedural instructions).
6. If the provided snippets do not contain the requested information, say so plainly and suggest safe next steps to find the information (e.g., check the project's official site or social channels).
7. Keep the answer precise and avoid filler or web-searching claims.
"""

    prompt = (
        f"{header}\n\nCONTEXT:\n{ctx}\n\nQUESTION: {user_question}\n\n{instructions}\n\nNow answer the question."
    )
    return prompt



def discover_project_names(projects_dir: Path) -> List[str]:
    names = []
    if not projects_dir.exists():
        return names
    for f in projects_dir.glob("*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            name = data.get("project") or data.get("name") or f.stem
            names.append(str(name))
        except Exception:
            names.append(f.stem)
    return names


def load_projects() -> dict:
    projects_path = Path("projects")
    projects = {}
    if not projects_path.exists():
        return projects
    for f in projects_path.glob("*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            key = data.get("project") or data.get("name") or f.stem
            projects[key] = data
        except Exception:
            continue
    return projects
