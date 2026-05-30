"""
API routes - AI Chat
"""
from fastapi import APIRouter, HTTPException
from models import ChatRequest, ChatResponse
from ai.chat import chat_with_rag


router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/ask", response_model=ChatResponse)
async def ask(req: ChatRequest):
    """Ask a question to the AI with knowledge base context"""
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="问题不能为空")

    history = [{"role": m.role, "content": m.content} for m in req.history]

    result = await chat_with_rag(req.question, history)
    return ChatResponse(
        answer=result["answer"],
        sources=result.get("sources", []),
    )
