"""
Knowledge base operations - combine scraper, parser, and vector store
"""
import hashlib
import uuid
from datetime import datetime
from typing import Optional
from knowledge_base.scraper import scrape_url
from knowledge_base.file_parser import parse_file
from knowledge_base.vector_store import get_store
from config import settings


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """
    Split text into overlapping chunks for better retrieval.
    Tries to split at paragraph/sentence boundaries.
    """
    if not text.strip():
        return []

    # First try splitting by double newline (paragraphs)
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    chunks = []
    current_chunk = ""
    for para in paragraphs:
        if len(current_chunk) + len(para) + 1 <= chunk_size:
            current_chunk += ("\n" if current_chunk else "") + para
        else:
            if current_chunk:
                chunks.append(current_chunk)
            # If single paragraph is too long, split it
            if len(para) > chunk_size:
                # Split at sentence boundaries or word boundaries
                sentences = _split_sentences(para)
                current_chunk = ""
                for sent in sentences:
                    if len(current_chunk) + len(sent) + 1 <= chunk_size:
                        current_chunk += (" " if current_chunk else "") + sent
                    else:
                        if current_chunk:
                            chunks.append(current_chunk)
                        current_chunk = sent
            else:
                current_chunk = para

    if current_chunk:
        chunks.append(current_chunk)

    # Add overlap between chunks
    if overlap > 0 and len(chunks) > 1:
        overlapped = []
        for i, chunk in enumerate(chunks):
            if i == 0:
                overlapped.append(chunk)
            else:
                # Take last `overlap` chars from previous chunk
                prev_tail = chunks[i - 1][-overlap:] if len(chunks[i - 1]) > overlap else chunks[i - 1]
                overlapped.append(prev_tail + "\n" + chunk)
        return overlapped

    return chunks


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences (Chinese + English aware)"""
    import re
    # Split on Chinese/English sentence endings
    sentences = re.split(r'(?<=[。！？!?\.\!\?])\s*', text)
    return [s.strip() for s in sentences if s.strip()]


def add_scraped_content(url: str) -> dict:
    """Scrape a URL and add to knowledge base"""
    # Check if already scraped (by URL hash)
    url_hash = hashlib.md5(url.encode()).hexdigest()

    # Scrape
    result = scrape_url(url)
    if "error" in result:
        return {"success": False, "message": result["error"]}

    if not result.get("content"):
        return {"success": False, "message": "未获取到有效内容，请检查链接是否正确"}

    # Chunk and store
    chunks = chunk_text(result["content"], settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        return {"success": False, "message": "解析后的内容为空"}

    store = get_store()
    ids = [f"{url_hash}_{i}" for i in range(len(chunks))]
    metadatas = [
        {
            "parent_id": url_hash,
            "title": result["title"],
            "source": result["source"],
            "url": result.get("url", url),
            "created_at": datetime.now().isoformat(),
            "chunk_index": i,
            "total_chunks": len(chunks),
        }
        for i in range(len(chunks))
    ]

    store.add_documents(ids, chunks, metadatas)

    return {
        "success": True,
        "message": f"成功抓取「{result['title']}」，共 {len(chunks)} 个片段",
        "title": result["title"],
        "chunks_added": len(chunks),
    }


def add_manual_content(title: str, content: str, source: str = "manual") -> dict:
    """Add manually entered text to knowledge base"""
    if not content.strip():
        return {"success": False, "message": "内容不能为空"}

    doc_id = str(uuid.uuid4())
    chunks = chunk_text(content, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        return {"success": False, "message": "内容为空"}

    store = get_store()
    ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
    metadatas = [
        {
            "parent_id": doc_id,
            "title": title,
            "source": source,
            "created_at": datetime.now().isoformat(),
            "chunk_index": i,
            "total_chunks": len(chunks),
        }
        for i in range(len(chunks))
    ]

    store.add_documents(ids, chunks, metadatas)

    return {
        "success": True,
        "message": f"已添加「{title}」，共 {len(chunks)} 个片段",
        "chunks_added": len(chunks),
    }


def add_file_content(filename: str, file_bytes: bytes) -> dict:
    """Parse uploaded file and add to knowledge base"""
    content, file_type = parse_file(file_bytes, filename)
    if not content.strip():
        return {"success": False, "message": "文件内容为空或无法解析"}

    title = filename.rsplit(".", 1)[0] if "." in filename else filename
    return add_manual_content(title, content, source=f"文件:{file_type}")


def search_knowledge(query: str, n: int = 5) -> list[dict]:
    """Search knowledge base for relevant content"""
    store = get_store()
    return store.search(query, n)


def get_all_knowledge() -> list[dict]:
    """Get all documents in knowledge base"""
    store = get_store()
    return store.get_all_documents()


def delete_knowledge(doc_id: str) -> dict:
    """Delete a document from knowledge base"""
    store = get_store()
    store.delete_document(doc_id)
    return {"success": True, "message": "已删除"}
