from __future__ import annotations

from dataclasses import dataclass

from .azure_search import AzureSearchIndexer
from .config import Settings
from .index import RetrievalIndex, SearchResult


@dataclass
class ChatAnswer:
    answer: str
    citations: list[dict[str, object]]
    retrieved_chunks: list[dict[str, object]]

    def to_dict(self) -> dict[str, object]:
        return {
            "answer": self.answer,
            "citations": self.citations,
            "retrieved_chunks": self.retrieved_chunks,
        }


class TroubleshootingChat:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.index = RetrievalIndex(settings.retrieval_index_path)
        self.azure_search = AzureSearchIndexer(settings)

    def answer(self, question: str, top_k: int = 5) -> ChatAnswer:
        results = self._retrieve(question, top_k=top_k)
        if not results:
            return ChatAnswer(
                answer="I could not find a relevant OneNote passage for that question.",
                citations=[],
                retrieved_chunks=[],
            )

        answer_text = self._llm_answer(question, results) or self._extractive_answer(question, results)
        citations = [_citation(result, i + 1) for i, result in enumerate(results)]
        return ChatAnswer(
            answer=answer_text,
            citations=citations,
            retrieved_chunks=[result.to_dict() for result in results],
        )

    def search(self, query: str, top_k: int = 5) -> list[dict[str, object]]:
        return [result.to_dict() for result in self._retrieve(query, top_k=top_k)]

    def _retrieve(self, query: str, top_k: int) -> list[SearchResult]:
        if self.settings.retrieval_backend == "azure_search":
            return self.azure_search.search(query, top_k=top_k)
        return self.index.search(query, top_k=top_k)

    def _llm_answer(self, question: str, results: list[SearchResult]) -> str | None:
        key = self.settings.openai_api_key
        if key is None or not key.get_secret_value():
            return None

        try:
            from openai import OpenAI
        except ImportError:
            return None

        client_kwargs = {"api_key": key.get_secret_value()}
        if self.settings.openai_base_url:
            client_kwargs["base_url"] = self.settings.openai_base_url
        client = OpenAI(**client_kwargs)

        context = "\n\n".join(
            f"[{i + 1}] {result.chunk.title}\n{result.chunk.text}"
            for i, result in enumerate(results)
        )
        response = client.chat.completions.create(
            model=self.settings.chat_model,
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Answer troubleshooting questions using only the supplied OneNote "
                        "context. If the answer is not in the context, say so. Cite sources "
                        "as [1], [2], etc."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Question: {question}\n\nOneNote context:\n{context}",
                },
            ],
        )
        return response.choices[0].message.content or None

    def _extractive_answer(self, question: str, results: list[SearchResult]) -> str:
        lines = [f"Question: {question}", "", "Most relevant OneNote notes:"]
        for i, result in enumerate(results, start=1):
            excerpt = _excerpt(result.chunk.text, max_chars=650)
            lines.append(f"[{i}] {result.chunk.title}: {excerpt}")
        return "\n".join(lines)


def _citation(result: SearchResult, number: int) -> dict[str, object]:
    return {
        "number": number,
        "title": result.chunk.title,
        "source_url": result.chunk.source_url,
        "section_name": result.chunk.section_name,
        "notebook_name": result.chunk.notebook_name,
        "score": result.score,
    }


def _excerpt(text: str, max_chars: int) -> str:
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rstrip() + "..."
