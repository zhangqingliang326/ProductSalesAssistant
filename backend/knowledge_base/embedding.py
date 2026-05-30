"""
Embedding management - uses LLM API for embeddings
to avoid HuggingFace dependency (blocked in China).
"""
import httpx
import hashlib
import math
from typing import Optional
import asyncio
import concurrent.futures
import os

from config import settings


# Simple hash-based fallback embedding (384 dims)
def _fallback_embed(text: str) -> list[float]:
    """Generate a deterministic embedding from text using char n-grams"""
    vec = [0.0] * 384
    text_lower = text.lower()
    for i in range(len(text_lower) - 2):
        gram = text_lower[i:i+3]
        h = int(hashlib.md5(gram.encode()).hexdigest(), 16)
        idx = h % 384
        vec[idx] += 1.0
    mag = math.sqrt(sum(v*v for v in vec)) or 1.0
    return [v / mag for v in vec]


def _fallback_embed_texts(texts: list[str]) -> list[list[float]]:
    return [_fallback_embed(t) for t in texts]


async def _api_embed_texts(texts: list[str]) -> list[list[float]]:
    """Use LLM API's embedding endpoint"""
    if not settings.llm_api_key:
        return _fallback_embed_texts(texts)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.llm_api_key}",
    }
    payload = {
        "model": settings.llm_embedding_model,
        "input": texts,
    }
    url = f"{settings.llm_api_url}/embeddings"

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                embeddings = sorted(data["data"], key=lambda x: x["index"])
                return [e["embedding"] for e in embeddings]
    except Exception:
        pass
    return _fallback_embed_texts(texts)


def _run_async(coro) -> list[list[float]]:
    """Run async coroutine from sync context safely (works inside async loops too)"""
    try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(asyncio.run, coro)
                return future.result(timeout=30)
        else:
            return asyncio.run(coro)
    except RuntimeError:
        return asyncio.run(coro)


def embed_text(text: str) -> list[float]:
    """Embed a single text"""
    return _run_async(_api_embed_texts([text]))[0]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts"""
    return _run_async(_api_embed_texts(texts))
