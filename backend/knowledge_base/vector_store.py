"""
ChromaDB vector store for knowledge base
"""
import chromadb
from chromadb.config import Settings as ChromaSettings
from typing import Optional
from knowledge_base.embedding import embed_texts, embed_text
from config import settings


class VectorStore:
    """Manages ChromaDB collection for product knowledge"""

    def __init__(self):
        self.client = chromadb.PersistentClient(
            path=str(settings.chroma_dir),
            settings=ChromaSettings(anonymized_telemetry=False)
        )
        self.collection = self.client.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine"}
        )

    def add_documents(self, ids: list[str], texts: list[str], metadatas: list[dict]):
        """Add documents to the vector store"""
        embeddings = embed_texts(texts)
        self.collection.add(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas
        )

    def search(self, query: str, n_results: int = 5) -> list[dict]:
        """Search for relevant documents"""
        query_embedding = embed_text(query)
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results
        )

        documents = []
        if results["documents"] and len(results["documents"][0]) > 0:
            for i in range(len(results["documents"][0])):
                documents.append({
                    "id": results["ids"][0][i],
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i] if "distances" in results else 0
                })
        return documents

    def delete_document(self, doc_id: str):
        """Delete a document and all its chunks by parent_id"""
        self.collection.delete(where={"parent_id": doc_id})

    def get_all_documents(self) -> list[dict]:
        """Get all unique documents (by parent_id)"""
        results = self.collection.get(include=["documents", "metadatas"])

        # Group chunks by parent_id
        docs = {}
        for i, meta in enumerate(results["metadatas"]):
            pid = meta.get("parent_id", results["ids"][i])
            if pid not in docs:
                docs[pid] = {
                    "id": pid,
                    "title": meta.get("title", ""),
                    "source": meta.get("source", ""),
                    "chunks": 0,
                    "created_at": meta.get("created_at", ""),
                }
            docs[pid]["chunks"] += 1
            # Use first 100 chars as preview
            content = results["documents"][i]
            if len(content) > 100:
                content = content[:100] + "..."
            docs[pid]["content_preview"] = content

        return list(docs.values())

    def get_count(self) -> int:
        """Get total number of chunks"""
        return self.collection.count()


# Singleton
_store = None


def get_store() -> VectorStore:
    global _store
    if _store is None:
        _store = VectorStore()
    return _store
