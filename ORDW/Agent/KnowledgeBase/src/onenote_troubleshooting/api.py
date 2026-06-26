from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .chat import TroubleshootingChat
from .config import Settings, load_settings
from .pipeline import OneNotePipeline


class ChatRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=50)


class RefreshRequest(BaseModel):
    modified_since: str | None = None
    limit: int | None = Field(default=None, ge=1)
    mode: str = Field(default="overwrite", pattern="^(overwrite|append)$")


def create_app(settings: Settings | None = None) -> FastAPI:
    runtime_settings = settings or load_settings()
    chat_service = TroubleshootingChat(runtime_settings)

    app = FastAPI(title="OneNote Troubleshooting Chat API", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/chat")
    def chat(request: ChatRequest) -> dict[str, object]:
        try:
            return chat_service.answer(request.question, top_k=request.top_k).to_dict()
        except FileNotFoundError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/search")
    def search(request: SearchRequest) -> dict[str, object]:
        try:
            return {"results": chat_service.search(request.query, top_k=request.top_k)}
        except FileNotFoundError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/refresh")
    def refresh(request: RefreshRequest) -> dict[str, object]:
        pipeline = OneNotePipeline(runtime_settings)
        ingest_result, index_result = pipeline.run_all(
            modified_since=request.modified_since,
            limit=request.limit,
            mode=request.mode,
        )
        chat_service.index.load()
        return {
            "pages_written": ingest_result.pages_written,
            "chunks_written": ingest_result.chunks_written,
            "chunks_indexed": index_result.chunks_indexed,
            "site_id": ingest_result.site_id,
            "index_path": index_result.index_path,
        }

    return app


app = create_app()
