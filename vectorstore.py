# vectorstore.py
import os
import faiss
import pickle
import numpy as np
from sentence_transformers import SentenceTransformer

class VectorStore:
    def __init__(self, store_dir):
        self.store_dir = store_dir
        self.index_file = os.path.join(store_dir, "index.faiss")
        self.meta_file = os.path.join(store_dir, "meta.pkl")
        os.makedirs(store_dir, exist_ok=True)

        self.model = SentenceTransformer("all-MiniLM-L6-v2")

        self.index = None
        self.metadata = []

        if self.exists():
            self._load()

    def exists(self):
        """Check if both index and metadata exist."""
        return os.path.exists(self.index_file) and os.path.exists(self.meta_file)

    def index_is_empty(self):
        """Return True if the index exists but contains no vectors."""
        if self.index is None:
            return True
        return self.index.ntotal == 0

    def _load(self):
        """Load FAISS index and metadata."""
        self.index = faiss.read_index(self.index_file)
        with open(self.meta_file, "rb") as f:
            self.metadata = pickle.load(f)

    def save(self):
        """Save FAISS index and metadata."""
        if self.index is not None:
            faiss.write_index(self.index, self.index_file)
        with open(self.meta_file, "wb") as f:
            pickle.dump(self.metadata, f)

    def add_texts(self, texts, metadatas):
        """Add text embeddings and their metadata."""
        vectors = self.model.encode(texts)
        vectors = np.array(vectors).astype("float32")

        if self.index is None:
            self.index = faiss.IndexFlatL2(vectors.shape[1])

        self.index.add(vectors)
        self.metadata.extend(metadatas)
        self.save()

    def remove_by_sources(self, sources_to_remove):
        """
        Remove all vectors & metadata entries where 'source' matches any in sources_to_remove.
        Rebuilds FAISS index from scratch for remaining entries.
        """
        if not sources_to_remove:
            return

        sources_to_remove = set(sources_to_remove)
        print(f"[VectorStore] Removing entries from {len(sources_to_remove)} source(s)...")

        # Filter metadata
        kept_metadata = [m for m in self.metadata if m.get("source") not in sources_to_remove]

        if len(kept_metadata) == len(self.metadata):
            print("[VectorStore] No matching sources found to remove.")
            return

        # Rebuild embeddings from kept metadata
        kept_texts = [m.get("text", "") for m in kept_metadata]
        if kept_texts:
            vectors = self.model.encode(kept_texts)
            vectors = np.array(vectors).astype("float32")
            self.index = faiss.IndexFlatL2(vectors.shape[1])
            self.index.add(vectors)
        else:
            self.index = None

        self.metadata = kept_metadata
        self.save()

        removed_count = len(self.metadata)
        print(f"[VectorStore] Removal complete. Index now has {self.index.ntotal if self.index else 0} vectors.")

    def search(self, query, top_k=5, metadata_filter=None):
        """Search the index and return results."""
        if self.index is None or self.index.ntotal == 0:
            return []

        query_vec = self.model.encode([query])
        query_vec = np.array(query_vec).astype("float32")
        D, I = self.index.search(query_vec, top_k)

        results = []
        for idx in I[0]:
            if idx < 0 or idx >= len(self.metadata):
                continue
            meta = self.metadata[idx]
            if metadata_filter:
                match = all(meta.get(k) == v for k, v in metadata_filter.items())
                if not match:
                    continue
            results.append(meta)
        return results
