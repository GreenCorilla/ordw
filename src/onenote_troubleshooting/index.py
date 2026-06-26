from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .models import ChunkRecord


@dataclass
class SearchResult:
    chunk: ChunkRecord
    score: float

    def to_dict(self) -> dict[str, object]:
        return {
            "score": self.score,
            "chunk_id": self.chunk.id,
            "page_id": self.chunk.page_id,
            "title": self.chunk.title,
            "text": self.chunk.text,
            "source_url": self.chunk.source_url,
            "section_name": self.chunk.section_name,
            "notebook_name": self.chunk.notebook_name,
            "last_modified_at": self.chunk.last_modified_at,
        }


class RetrievalIndex:
    def __init__(self, index_path: Path) -> None:
        self.index_path = index_path
        self._payload: dict[str, object] | None = None

    def build(self, chunks: list[ChunkRecord]) -> int:
        if not chunks:
            raise ValueError("Cannot build a retrieval index without chunks.")

        try:
            import joblib
            from sklearn.feature_extraction.text import TfidfVectorizer
        except ImportError as exc:
            raise RuntimeError("Install scikit-learn and joblib to build the retrieval index.") from exc

        vectorizer = TfidfVectorizer(
            lowercase=True,
            stop_words="english",
            ngram_range=(1, 2),
            max_features=80000,
            min_df=1,
        )
        matrix = vectorizer.fit_transform([chunk.text for chunk in chunks])
        payload = {
            "built_at": datetime.now(timezone.utc).isoformat(),
            "vectorizer": vectorizer,
            "matrix": matrix,
            "chunks": chunks,
        }
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(payload, self.index_path)
        self._payload = payload
        return len(chunks)

    def load(self) -> None:
        try:
            import joblib
        except ImportError as exc:
            raise RuntimeError("Install joblib to load the retrieval index.") from exc

        if not self.index_path.exists():
            raise FileNotFoundError(f"Retrieval index does not exist: {self.index_path}")
        self._payload = joblib.load(self.index_path)

    def search(self, query: str, top_k: int = 5) -> list[SearchResult]:
        if self._payload is None:
            self.load()

        assert self._payload is not None
        vectorizer = self._payload["vectorizer"]
        matrix = self._payload["matrix"]
        chunks = self._payload["chunks"]

        query_vector = vectorizer.transform([query])
        scores = (matrix @ query_vector.T).toarray().ravel()
        ranked_indices = scores.argsort()[::-1][:top_k]

        results: list[SearchResult] = []
        for idx in ranked_indices:
            score = float(scores[idx])
            if score <= 0:
                continue
            results.append(SearchResult(chunk=chunks[idx], score=score))
        return results
