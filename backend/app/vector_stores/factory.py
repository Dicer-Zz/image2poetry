"""向量数据库工厂 - 根据配置创建对应实现"""

from __future__ import annotations

from app.core.config import settings
from app.vector_stores.base import BaseVectorStore


def create_vector_store(store_type: str | None = None) -> BaseVectorStore:
    """根据类型创建向量数据库实例

    Args:
        store_type: 向量数据库类型 (faiss/qdrant/milvus/chroma)，默认从配置读取
    """
    db_type = store_type or settings.vector_db_type

    if db_type == "faiss":
        from app.vector_stores.faiss_store import FAISSVectorStore
        return FAISSVectorStore()
    elif db_type == "qdrant":
        from app.vector_stores.qdrant_store import QdrantVectorStore
        return QdrantVectorStore()
    elif db_type == "milvus":
        from app.vector_stores.milvus_store import MilvusVectorStore
        return MilvusVectorStore()
    elif db_type == "chroma":
        from app.vector_stores.chroma_store import ChromaVectorStore
        return ChromaVectorStore()
    else:
        raise ValueError(f"Unsupported vector store type: {db_type}")
