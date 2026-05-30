"""
AI Chat with RAG - uses configured LLM API with knowledge base context
"""
import httpx
from typing import Optional
from config import settings, reload_settings
from knowledge_base.vector_store import get_store


async def chat_with_rag(question: str, history: list[dict]) -> dict:
    """
    Chat with RAG: search knowledge base, build context, call LLM.
    Returns: {answer, sources, tokens_used}
    """
    reload_settings()

    # Search knowledge base
    store = get_store()
    relevant_docs = store.search(question, n_results=settings.max_context_chunks)

    # Build context from retrieved docs
    context_parts = []
    sources = []
    for doc in relevant_docs:
        meta = doc["metadata"]
        context_parts.append(doc["content"])
        source = meta.get("title", "未知来源")
        if source not in sources:
            sources.append(source)

    context = "\n\n---\n\n".join(context_parts)

    # Build system prompt
    system_prompt = """你是联想产品销售助手，一个专业的内部咨询顾问。

你的职责：
1. 基于知识库中的产品信息回答用户问题
2. 回答要准确、专业、有帮助
3. 如果知识库中没有相关信息，诚实告知用户，不要编造
4. 回答时注明信息来源（产品名称或链接）
5. 比较多个产品时，列出优缺点

以下是从知识库中检索到的相关内容，请基于这些信息回答：
{context}
""".format(context=context if context else "（知识库中暂无相关内容）")

    # Build messages
    messages = [{"role": "system", "content": system_prompt}]
    for msg in history:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": question})

    # Call LLM API
    answer, tokens_used = await _call_llm(messages)

    return {
        "answer": answer,
        "sources": sources,
        "tokens_used": tokens_used,
    }


async def _call_llm(messages: list[dict]) -> tuple[str, Optional[int]]:
    """Call the configured LLM API (OpenAI compatible format)
    Returns (answer_text, tokens_used)
    """
    reload_settings()
    headers = {
        "Content-Type": "application/json",
    }
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"

    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "max_tokens": settings.chat_max_tokens,
        "temperature": 0.7,
    }

    url = f"{settings.llm_api_url}/chat/completions"

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            answer = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            tokens = usage.get("total_tokens")
            return answer, tokens
    except httpx.HTTPStatusError as e:
        return f"AI 服务错误 (HTTP {e.response.status_code}): {e.response.text[:200]}", None
    except Exception as e:
        return f"AI 服务连接失败: {str(e)}", None
