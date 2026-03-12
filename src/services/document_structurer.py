from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from src.utils.config import settings


class DocumentStructure(BaseModel):
    cleaned_text: str = Field(..., description="Whitespace-cleaned document text")
    summary: str = Field(..., description="One-line summary for metadata")
    tags: list[str] = Field(default_factory=list)


class DocumentStructurer:
    def __init__(self) -> None:
        self._agent = Agent(
            model=settings.pydantic_ai_model,
            result_type=DocumentStructure,
            system_prompt=(
                "You normalize documents for vectorization. "
                "Keep cleaned_text faithful, concise summary, and 2-5 useful tags."
            ),
        )

    async def structure(self, text: str, metadata: dict[str, Any]) -> DocumentStructure:
        user_prompt = (
            "Normalize the document for chunking.\n"
            f"metadata={metadata}\n"
            f"document=\n{text}"
        )
        result = await self._agent.run(user_prompt)
        return result.output
