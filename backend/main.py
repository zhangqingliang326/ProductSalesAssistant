"""
Main FastAPI application
"""
import time
import logging
import json
from pathlib import Path
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import sys

sys.path.insert(0, str(Path(__file__).parent))

from config import settings, reload_settings
from api import knowledge, chat, recommend, config as config_api
from api import chat_history, feedback

app = FastAPI(
    title="联想产品销售助手",
    description="内部产品知识库 + AI问答 + 智能推荐",
    version="2.0.0",
)

# === API Call Logging ===
api_logger = logging.getLogger("api_calls")
api_logger.setLevel(logging.INFO)
log_dir = settings.data_dir / "logs"
log_dir.mkdir(parents=True, exist_ok=True)
log_handler = logging.FileHandler(
    str(log_dir / "api.log"), encoding="utf-8"
)
log_handler.setFormatter(logging.Formatter(
    "%(message)s"
))
api_logger.addHandler(log_handler)


@app.middleware("http")
async def log_api_calls(request: Request, call_next):
    """Log API calls: endpoint, method, status, latency, token usage"""
    start = time.time()
    reload_settings()  # hot-reload config before each request

    response = await call_next(request)

    latency = round((time.time() - start) * 1000)
    log_entry = {
        "time": datetime.now().isoformat(),
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "latency_ms": latency,
    }

    # Try to extract token usage from response body
    if hasattr(response, "body"):
        try:
            import asyncio
            body_data = response.body
            if body_data and request.url.path in ("/api/chat/ask", "/api/recommend/products"):
                body = json.loads(body_data)
                if isinstance(body, dict):
                    log_entry["tokens"] = body.get("tokens_used")
        except Exception:
            pass

    api_logger.info(json.dumps(log_entry, ensure_ascii=False))
    return response


# === CORS (tightened: allow common local + LAN origins) ===
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(knowledge.router)
app.include_router(chat.router)
app.include_router(recommend.router)
app.include_router(config_api.router)
app.include_router(chat_history.router)
app.include_router(feedback.router)


# === Static file serving ===
frontend_dir = settings.base_dir / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")


# === Health check ===
@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "version": "2.0.0",
        "knowledge_chunks": 0,
    }


# === Serve frontend index ===
@app.get("/")
async def serve_index():
    index = settings.base_dir / "frontend" / "index.html"
    if index.exists():
        from fastapi.responses import FileResponse
        return FileResponse(str(index))
    return JSONResponse({"message": "前端文件未找到，请确认 frontend/index.html 存在"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
