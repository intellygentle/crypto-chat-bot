# ingest.py
import os
from pathlib import Path
from utils import load_and_split_docs, compute_file_hash
from vectorstore import VectorStore

def ingest_directory(docs_dir, vectorstore, rebuild=False):
    """
    Ingest all docs in docs_dir into the vectorstore.
    If rebuild=True, clears index first.
    """
    docs_path = Path(docs_dir)
    if not docs_path.exists():
        raise FileNotFoundError(f"Docs directory not found: {docs_dir}")

    # Get all files recursively
    all_files = []
    for ext in ["*.pdf", "*.docx", "*.txt", "*.md", "*.png", "*.jpg", "*.jpeg"]:
        all_files.extend(docs_path.rglob(ext))

    if not all_files:
        print(f"[ingest] No documents found in {docs_dir}")
        return

    if rebuild:
        print("[ingest] Rebuilding index from scratch...")
        vectorstore.index = None
        vectorstore.metadata = []

    for file_path in all_files:
        print(f"[ingest] Processing {file_path}...")
        try:
            chunks = load_and_split_docs(str(file_path))
            file_hash = compute_file_hash(file_path)
            metadatas = []

            # Auto-tag project by filename keywords
            project_tag = _extract_project_tag(file_path.name)
            for chunk in chunks:
                metadatas.append({
                    "source": str(file_path),
                    "text": chunk,
                    "project": project_tag,
                    "file_hash": file_hash
                })

            vectorstore.add_texts(chunks, metadatas)
        except Exception as e:
            print(f"[ingest] Failed to process {file_path}: {e}")

    print(f"[ingest] Completed ingestion. Total docs in index: {len(vectorstore.metadata)}")


def _extract_project_tag(filename):
    """
    Extract a project tag from the filename (before extension).
    Example: 'fogoTestnet.txt' → 'fogo'
    """
    name = filename.lower()
    # Take the first word-like chunk as the project tag
    tag = name.split("_")[0].split("-")[0].split(".")[0]
    return tag.strip()


def auto_ingest_if_empty(docs_dir, vectorstore):
    """
    If vectorstore index is empty OR docs_dir contents differ from index,
    run ingestion automatically.
    Returns:
        (added_files, removed_files) - both are lists of absolute paths
    """
    added_files = []
    removed_files = []

    try:
        # Check for empty index
        if vectorstore.index_is_empty():
            print("[auto_ingest] Vector store empty. Attempting ingestion from docs...")
            ingest_directory(docs_dir, vectorstore, rebuild=True)
            added_files = [str(p) for p in Path(docs_dir).rglob("*") if p.is_file()]
            return added_files, removed_files

        # --- Detect changes using file hashes ---
        existing_sources = {m.get("source"): m.get("file_hash") for m in vectorstore.metadata}

        current_files = {}
        for ext in ["*.pdf", "*.docx", "*.txt", "*.md", "*.png", "*.jpg", "*.jpeg"]:
            for file_path in Path(docs_dir).rglob(ext):
                current_files[str(file_path)] = compute_file_hash(file_path)

        # Files to add or update
        for src, fhash in current_files.items():
            if src not in existing_sources or existing_sources[src] != fhash:
                added_files.append(src)

        # Files to remove
        for src in list(existing_sources.keys()):
            if src not in current_files:
                removed_files.append(src)

        if added_files or removed_files:
            print(f"[auto_ingest] Adding/updating {len(added_files)} file(s):")
            for f in added_files:
                print(f"   [ADDED/UPDATED] {f}")
            print(f"[auto_ingest] Removing {len(removed_files)} file(s):")
            for f in removed_files:
                print(f"   [REMOVED] {f}")

            # Remove deleted files
            if removed_files:
                vectorstore.remove_by_sources(removed_files)

            # Add/update files
            for file_path in added_files:
                try:
                    chunks = load_and_split_docs(file_path)
                    metadatas = []
                    project_tag = _extract_project_tag(Path(file_path).name)
                    file_hash = compute_file_hash(file_path)
                    for chunk in chunks:
                        metadatas.append({
                            "source": file_path,
                            "text": chunk,
                            "project": project_tag,
                            "file_hash": file_hash
                        })
                    vectorstore.add_texts(chunks, metadatas)
                except Exception as e:
                    print(f"[auto_ingest] Failed to process {file_path}: {e}")

        return added_files, removed_files

    except Exception as e:
        print(f"[auto_ingest] Failed to auto-ingest: {e}")
        return added_files, removed_files  # Always return lists
