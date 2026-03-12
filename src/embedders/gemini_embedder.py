from __future__ import annotations

from typing import Any

import requests

from src.utils.config import settings


class GeminiEmbedder:
    def __init__(self) -> None:
        self._base_url = settings.gemini_embedding_endpoint.rstrip("/")
        self._model = settings.gemini_embedding_model
        self._api_key = settings.gemini_api_key

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vectors.append(self._embed_single(text))
        return vectors

    def _embed_single(self, text: str) -> list[float]:
        url = f"{self._base_url}/{self._model}:embedContent"
        payload: dict[str, Any] = {
            "model": self._model,
            "content": {"parts": [{"text": text}]},
        }
        response = requests.post(
            url,
            params={"key": self._api_key},
            json=payload,
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        return data["embedding"]["values"]
