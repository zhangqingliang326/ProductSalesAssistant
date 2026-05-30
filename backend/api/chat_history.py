"""
API routes - Chat history persistence
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
import json
from pathlib import Path
from config import settings

router = APIRouter(prefix="/api/chat-history", tags=["chat-history"])

HISTORY_FILE = settings.data_dir / "chat_history.json"


def _read_history() -> list[dict]:
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def _write_history(history: list[dict]):
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


@router.get("/")
async def get_history():
    """Get saved chat history"""
    return {"history": _read_history()}


@router.post("/save")
async def save_history(request: dict):
    """Save chat history"""
    history = request.get("history", [])
    _write_history(history)
    return {"success": True, "message": "对话已保存"}


@router.post("/clear")
async def clear_history():
    """Clear chat history"""
    _write_history([])
    return {"success": True, "message": "对话已清空"}
