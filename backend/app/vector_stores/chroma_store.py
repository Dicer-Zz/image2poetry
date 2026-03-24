"""Chroma 向量数据库实现"""

from __future__ import annotations

import logging

import numpy as np

from app.core.config import settings
from app.vector_stores.base import BaseVectorStore, VectorSearchResult

logger = logging.getLogger(__name__)

COLLECTION_NAME = "poems"


class ChromaVectorStore(BaseVectorStore):
    """基于 Chroma 的向量存储"""

    def __init__(self, persist_dir: str | None = None, dim: int | None = None):
        self.persist_dir = persist_dir or settings.chroma_persist_dir
        self.dim = dim or settings.embedding_dim
        self.client = None
        self.collection = None

    async def initialize(self) -> None:
        import chromadb

        self.client = chromadb.PersistentClient(path=self.persist_dir)
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    async def add_vectors(
        self,
        ids: list[str],
        vectors: np.ndarray,
        metadata: list[dict] | None = None,
    ) -> None:
        embeddings = vectors.tolist()
        metadatas = metadata if metadata else [{}] * len(ids)

        # 分批上传
        batch_size = 100
        for start in range(0, len(ids), batch_size):
            end = min(start + batch_size, len(ids))
            self.collection.upsert(
                ids=ids[start:end],
                embeddings=embeddings[start:end],
                metadatas=metadatas[start:end],
            )

    async def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 100,
        filter_ids: set[str] | None = None,
        metadata_filter: dict | None = None,
    ) -> list[VectorSearchResult]:
        where = {}
        if metadata_filter:
            where = metadata_filter

        where_ids = list(filter_ids) if filter_ids else None

        query_result = self.collection.query(
            query_embeddings=[query_vector.tolist()],
            n_results=top_k,
            where=where if where else None,
            include=["distances"],
        )

        results = []
        if query_result["ids"] and query_result["ids"][0]:
            for poem_id, distance in zip(query_result["ids"][0], query_result["distances"][0]):
                if filter_ids and poem_id not in filter_ids:
                    continue
                # Chroma 余弦距离 -> 相似度分数
                score = 1.0 - distance
                results.append(
                    VectorSearchResult(id=poem_id, score=score, vector_idx=0)
                )

        return results[:top_k]

    async def delete_vectors(self, ids: list[str]) -> None:
        self.collection.delete(ids=ids)

    async def count(self) -> int:
        return self.collection.count() if self.collection else 0

    async def close(self) -> None:
        pass  # Chroma PersistentClient 自动持久化
