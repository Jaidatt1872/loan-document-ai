import hashlib
import logging
import math
import re
from pathlib import Path
from typing import Any

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class DeterministicHashEmbeddingFunction(EmbeddingFunction[Documents]):
    """Offline-safe deterministic token-hash embedding function (384-d) for air-gapped/CI environments."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def __call__(self, input: Documents) -> Embeddings:
        vectors: list[list[float]] = []
        for doc in input:
            vec = [0.0] * self.dim
            tokens = re.findall(r"[a-z0-9]+", doc.lower())
            # Unigrams + bigrams for strong lexical + phrase matching
            features = tokens + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
            for tok in features:
                digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
                idx = int.from_bytes(digest[:4], "big") % self.dim
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


class SentenceTransformerEmbeddingAdapter(EmbeddingFunction[Documents]):
    """Wrapper around sentence-transformers when installed and downloadable."""

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)

    def __call__(self, input: Documents) -> Embeddings:
        return self._model.encode(list(input), normalize_embeddings=True).tolist()


class ApplicantVectorStore:
    """ChromaDB vector store with strict applicant-level metadata isolation."""

    COLLECTION_NAME = "loan_document_chunks"

    def __init__(
        self,
        persist_dir: str | None = None,
        ephemeral: bool = False,
        use_offline_embeddings: bool = False,
    ) -> None:
        settings = get_settings()
        if ephemeral:
            self._client = chromadb.EphemeralClient()
        else:
            path = Path(persist_dir or settings.chroma_persist_dir)
            path.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=str(path))

        self._embedding_fn = self._build_embedding_fn(
            settings.embedding_model,
            force_offline=use_offline_embeddings,
        )
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            embedding_function=self._embedding_fn,
            metadata={"hnsw:space": "cosine"},
        )

    @staticmethod
    def _build_embedding_fn(model_name: str, force_offline: bool = False) -> EmbeddingFunction[Documents]:
        if force_offline:
            return DeterministicHashEmbeddingFunction()
        try:
            return SentenceTransformerEmbeddingAdapter(model_name)
        except Exception:
            logger.info("SentenceTransformers unavailable locally; using deterministic 384-d embeddings")
            return DeterministicHashEmbeddingFunction()

    def upsert_chunks(
        self,
        *,
        ids: list[str],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        if not ids:
            return
        self._collection.upsert(ids=ids, documents=documents, metadatas=metadatas)

    def delete_document_chunks(self, document_id: str) -> None:
        try:
            self._collection.delete(where={"document_id": document_id})
        except Exception:
            pass

    def query_applicant(
        self,
        *,
        applicant_id: str,
        query_text: str,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k chunks strictly isolated to a single applicant_id."""
        if not applicant_id:
            raise ValueError("applicant_id is required for isolated retrieval")

        results = self._collection.query(
            query_texts=[query_text],
            n_results=top_k,
            where={"applicant_id": applicant_id},
            include=["documents", "metadatas", "distances"],
        )

        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        dists = (results.get("distances") or [[]])[0]

        hits: list[dict[str, Any]] = []
        for text, meta, dist in zip(docs, metas, dists, strict=False):
            # Defense-in-depth verification of applicant isolation
            if meta.get("applicant_id") != applicant_id:
                continue
            similarity = round(max(0.0, 1.0 - float(dist)), 4)
            hits.append(
                {
                    "content": text,
                    "document_id": meta.get("document_id"),
                    "document_name": meta.get("document_name"),
                    "document_type": meta.get("document_type"),
                    "page_number": meta.get("page_number", 1),
                    "similarity": similarity,
                }
            )
        return hits
