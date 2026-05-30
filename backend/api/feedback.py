"""
API routes - Message feedback (thumbs up/down)
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import json
from pathlib import Path
from datetime import datetime
from config import settings

router = APIRouter(prefix="/api/feedback", tags=["feedback"])

FEEDBACK_FILE = settings.data_dir / "feedback.json"


class FeedbackRequest(BaseModel):
    message_id: str
    rating: str  # "up" or "down"
    message_snippet: str = ""


def _read_feedback() -> list[dict]:
    if FEEDBACK_FILE.exists():
        try:
            with open(FEEDBACK_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def _write_feedback(data: list[dict]):
    FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(FEEDBACK_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


@router.post("/")
async def submit_feedback(req: FeedbackRequest):
    """Submit feedback for a chat message"""
    feedbacks = _read_feedback()

    # Check if already rated
    existing = next((f for f in feedbacks if f["message_id"] == req.message_id), None)
    if existing:
        existing["rating"] = req.rating
        existing["updated_at"] = datetime.now().isoformat()
    else:
        feedbacks.append({
            "message_id": req.message_id,
            "rating": req.rating,
            "message_snippet": req.message_snippet[:100],
            "created_at": datetime.now().isoformat(),
        })

    _write_feedback(feedbacks)
    return {"success": True, "message": "反馈已记录"}


@router.get("/stats")
async def feedback_stats():
    """Get feedback statistics"""
    feedbacks = _read_feedback()
    up = sum(1 for f in feedbacks if f["rating"] == "up")
    down = sum(1 for f in feedbacks if f["rating"] == "down")
    return {
        "total": len(feedbacks),
        "up": up,
        "down": down,
    }
