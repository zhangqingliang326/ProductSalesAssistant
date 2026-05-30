"""
API routes - Knowledge Base management
"""
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from models import (
    ScrapeRequest, ScrapeResponse,
    TextAddRequest, TextAddResponse,
    FileUploadResponse, KnowledgeItem, KnowledgeListResponse,
    DeleteRequest, SearchRequest, SearchResponse, SearchResultItem
)
from knowledge_base import add_scraped_content, add_manual_content, add_file_content, get_all_knowledge, delete_knowledge, search_knowledge
import uuid
import zipfile
import io
import base64
from datetime import datetime
from pathlib import Path
from config import settings


router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


class SearchRequest(BaseModel):
    query: str = Field(..., description="Search query")
    limit: int = Field(default=10, description="Max results")


class SearchResultItem(BaseModel):
    id: str
    title: str
    content: str
    source: str
    distance: float


class SearchResponse(BaseModel):
    query: str
    total: int
    items: list[SearchResultItem]


@router.post("/scrape", response_model=ScrapeResponse)
async def scrape_url(req: ScrapeRequest):
    """Scrape product info from a URL and add to knowledge base"""
    result = add_scraped_content(req.url)
    if result["success"]:
        return ScrapeResponse(
            success=True,
            message=result["message"],
            title=result.get("title", ""),
            source="网页抓取",
        )
    else:
        raise HTTPException(status_code=400, detail=result["message"])


@router.post("/add-text", response_model=TextAddResponse)
async def add_text(req: TextAddRequest):
    """Manually add text content to knowledge base"""
    result = add_manual_content(req.title, req.content, req.source)
    if result["success"]:
        return TextAddResponse(
            success=True,
            message=result["message"],
            chunks_added=result.get("chunks_added", 0),
        )
    else:
        raise HTTPException(status_code=400, detail=result["message"])


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(file_content: str = "", filename: str = "", content_base64: str = ""):
    """Upload and parse a file (PDF, Word, Excel, PPT, TXT) or ZIP archive"""
    if not content_base64:
        raise HTTPException(status_code=400, detail="请上传文件内容")

    try:
        file_bytes = base64.b64decode(content_base64)
    except Exception:
        raise HTTPException(status_code=400, detail="文件解码失败")

    # Handle ZIP files
    if filename.lower().endswith(".zip"):
        return _handle_zip_upload(filename, file_bytes)

    result = add_file_content(filename or "uploaded_file", file_bytes)
    if result["success"]:
        return FileUploadResponse(
            success=True,
            message=result["message"],
            filename=filename,
            chunks_added=result.get("chunks_added", 0),
        )
    else:
        raise HTTPException(status_code=400, detail=result["message"])


def _handle_zip_upload(zip_filename: str, zip_bytes: bytes) -> FileUploadResponse:
    """Extract and process all files from a ZIP archive"""
    supported_exts = {".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".txt", ".md"}
    total_chunks = 0
    processed_files = 0
    errors = []

    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="ZIP 文件损坏，无法解压")

    for info in zf.infolist():
        if info.is_dir():
            continue
        ext = Path(info.filename).suffix.lower()
        if ext not in supported_exts:
            continue

        try:
            file_bytes = zf.read(info)
            result = add_file_content(info.filename, file_bytes)
            if result["success"]:
                total_chunks += result.get("chunks_added", 0)
                processed_files += 1
            else:
                errors.append(f"{info.filename}: {result['message']}")
        except Exception as e:
            errors.append(f"{info.filename}: {str(e)}")

    zf.close()

    msg_parts = [f"ZIP 处理完成，成功导入 {processed_files} 个文件，共 {total_chunks} 个片段"]
    if errors:
        msg_parts.append(f"（{len(errors)} 个文件失败）")

    return FileUploadResponse(
        success=processed_files > 0,
        message="；".join(msg_parts),
        filename=zip_filename,
        chunks_added=total_chunks,
    )


@router.get("/list", response_model=KnowledgeListResponse)
async def list_knowledge():
    """List all documents in knowledge base"""
    docs = get_all_knowledge()
    items = [
        KnowledgeItem(
            id=d["id"],
            title=d["title"],
            source=d["source"],
            content_preview=d["content_preview"],
            created_at=d["created_at"],
        )
        for d in docs
    ]
    return KnowledgeListResponse(total=len(items), items=items)


@router.delete("/delete")
async def delete_item(req: DeleteRequest):
    """Delete a document from knowledge base"""
    result = delete_knowledge(req.id)
    return result


@router.get("/stats")
async def get_stats():
    """Get knowledge base statistics"""
    from knowledge_base.vector_store import get_store
    store = get_store()
    return {
        "total_chunks": store.get_count(),
        "total_documents": len(get_all_knowledge()),
    }


@router.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest):
    """Search knowledge base for relevant content"""
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="搜索关键词不能为空")

    results = search_knowledge(req.query, req.limit)
    items = [
        SearchResultItem(
            id=r["id"],
            title=r["metadata"].get("title", ""),
            content=r["content"],
            source=r["metadata"].get("source", ""),
            distance=round(r.get("distance", 0), 4),
        )
        for r in results
    ]
    return SearchResponse(query=req.query, total=len(items), items=items)

