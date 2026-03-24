"""Qdrant 向量数据库实现"""

from __future__ import annotations

import logging

import numpy as np

from app.core.config import settings
from app.vector_stores.base import BaseVectorStore, VectorSearchResult

logger = logging.getLogger(__name__)

COLLECTION_NAME = "poems"


class QdrantVectorStore(BaseVectorStore):
    """基于 Qdrant 的向量存储

    支持丰富的元数据过滤，适合带筛选条件的检索场景。
    """

    def __init__(self, host: str | None = None, port: int | None = None, dim: int | None = None):
        self.host = host or settings.qdrant_host
        self.port = port or settings.qdrant_port
        self.dim = dim or settings.embedding_dim
        self.client = None

    async def initialize(self) -> None:
        from qdrant_client import QdrantClient
        from qdrant_client.models import Distance, VectorParams

        self.client = QdrantClient(host=self.host, port=self.port)

        collections = self.client.get_collections().collections
        if not any(c.name == COLLECTION_NAME for c in collections):
            logger.info(f"Creating Qdrant collection: {COLLECTION_NAME}")
            self.client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=self.dim, distance=Distance.COSINE),
            )

    async def add_vectors(
        self,
        ids: list[str],
        vectors: np.ndarray,
        metadata: list[dict] | None = None,
    ) -> None:
        from qdrant_client.models import PointStruct

        points = []
        for i, (poem_id, vector) in enumerate(zip(ids, vectors)):
            payload = metadata[i] if metadata and i < len(metadata) else {}
            payload["poem_id"] = poem_id
            points.append(
                PointStruct(
                    id=i if not hasattr(self, "_base_idx") else self._base_idx + i,
                    vector=vector.tolist(),
                    payload=payload,
                )
            )

        # 分批上传 (每批 100 条)
        batch_size = 100
        for batch_start in range(0, len(points), batch_size):
            batch = points[batch_start : batch_start + batch_size]
            self.client.upsert(collection_name=COLLECTION_NAME, points=batch)

    async def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 100,
        filter_ids: set[str] | None = None,
        metadata_filter: dict | None = None,
    ) -> list[VectorSearchResult]:
        from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue

        # 构建 Qdrant 过滤条件
        conditions = []
        if filter_ids:
            conditions.append(
                FieldCondition(key="poem_id", match=MatchAny(any=list(filter_ids)))
            )
        if metadata_filter:
            for key, value in metadata_filter.items():
                if isinstance(value, list):
                    conditions.append(FieldCondition(key=key, match=MatchAny(any=value)))
                else:
                    conditions.append(FieldCondition(key=key, match=MatchValue(value=value)))

        query_filter = Filter(must=conditions) if conditions else None

        results = self.client.search(
            collection_name=COLLECTION_NAME,
            query_vector=query_vector.tolist() if isinstance(query_vector, np.ndarray) else query_vector,
            limit=top_k,
            query_filter=query_filter,
        )

        return [
            VectorSearchResult(
                id=hit.payload.get("poem_id", ""),
                score=hit.score,
                vector_idx=hit.id if isinstance(hit.id, int) else 0,
            )
            for hit in results
        ]

    async def delete_vectors(self, ids: list[str]) -> None:
        from qdrant_client.models import FieldCondition, Filter, MatchAny

        self.client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=Filter(
                must=[FieldCondition(key="poem_id", match=MatchAny(any=ids))]
            ),
        )

    async def count(self) -> int:
        info = self.client.get_collection(COLLECTION_NAME)
        return info.points_count

    async def close(self) -> None:
        if self.client:
            self.client.close()
