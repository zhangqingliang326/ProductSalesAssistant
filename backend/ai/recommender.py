"""
AI Product Recommendation - generates product recommendations based on customer profile
"""
import httpx
from typing import Optional
from config import settings, reload_settings
from knowledge_base.vector_store import get_store


async def recommend_products(profile: dict) -> str:
    """
    Generate product recommendations based on customer profile.
    Searches knowledge base for matching products, then uses LLM to recommend.
    """
    reload_settings()

    # Build search query from profile
    search_terms = []
    search_terms.append(profile.get("scenario", ""))
    search_terms.append(profile.get("identity", ""))
    search_terms.append(profile.get("major", ""))
    if profile.get("special_needs") and profile["special_needs"] != "无":
        search_terms.append(profile["special_needs"])
    search_query = " ".join(search_terms)

    # Search knowledge base
    store = get_store()
    relevant_docs = store.search(search_query, n_results=10)

    if not relevant_docs:
        # Try broader search
        relevant_docs = store.search("联想笔记本 产品 配置 参数", n=10)

    # Build product context
    product_context = []
    seen_titles = set()
    for doc in relevant_docs:
        meta = doc["metadata"]
        title = meta.get("title", "")
        if title not in seen_titles:
            seen_titles.add(title)
            product_context.append(doc["content"])

    context = "\n\n===\n\n".join(product_context[:8]) if product_context else "知识库暂无产品数据"

    # Build recommendation prompt
    budget = ""
    if profile.get("budget_min") and profile.get("budget_max"):
        budget = f"{profile['budget_min']}-{profile['budget_max']}元"
    elif profile.get("budget_max"):
        budget = f"不超过{profile['budget_max']}元"

    profile_desc = f"""
客户画像：
- 身份：{profile.get('identity', '未指定')}
- 性别：{profile.get('gender', '不限')}
- 专业/职业：{profile.get('major', '未指定')}
- 使用场景：{profile.get('scenario', '未指定')}
- 预算范围：{budget}
- 续航偏好：{profile.get('battery_priority', '中等')}
- 屏幕偏好：{profile.get('screen_size', '14寸')}
- 重量偏好：{profile.get('weight_preference', '中等')}
- 特殊需求：{profile.get('special_needs', '无')}
""".strip()

    system_prompt = f"""你是联想产品推荐专家。根据客户画像和知识库中的产品信息，推荐最合适的产品。

{profile_desc}

要求：
1. 从知识库产品中推荐 1-3 款最匹配的产品
2. 每款产品给出 2-3 个推荐理由（紧扣客户需求）
3. 如果预算范围内有多档位选择，推荐高中低三档
4. 说明为什么不推荐某些产品（如果有明显的排除理由）
5. 用友好、专业的语气，像门店销售顾问一样沟通
6. 如果知识库中没有完全匹配的产品，基于现有信息给出最接近的推荐并说明

知识库产品信息：
{context}
"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": "请根据以上客户画像推荐合适的联想产品。"}
    ]

    recommendation = await _call_llm(messages)
    return recommendation


async def _call_llm(messages: list[dict]) -> str:
    """Call LLM API"""
    reload_settings()
    headers = {
        "Content-Type": "application/json",
    }
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"

    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "max_tokens": settings.recommend_max_tokens,
        "temperature": 0.8,
    }

    url = f"{settings.llm_api_url}/chat/completions"

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]
    except httpx.HTTPStatusError as e:
        return f"AI 服务错误 (HTTP {e.response.status_code}): 请检查 API 配置"
    except Exception as e:
        return f"AI 服务连接失败: {str(e)}。请确保已正确配置 LLM API。"
