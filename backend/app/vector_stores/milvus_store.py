"""Milvus Lite 向量数据库实现"""

from __future__ import annotations

import logging

import numpy as np

from app.core.config import settings
from app.vector_stores.base import BaseVectorStore, VectorSearchResult

logger = logging.getLogger(__name__)

COLLECTION_NAME = "poems"


class MilvusVectorStore(BaseVectorStore):
    """基于 Milvus Lite 的向量存储"""

    def __init__(self, db_path: str | None = None, dim: int | None = None):
        self.db_path = db_path or settings.milvus_db_path
        self.dim = dim or settings.embedding_dim
        self.client = None

    async def initialize(self) -> None:
        from pymilvus import MilvusClient

        self.client = MilvusClient(self.db_path)

        if not self.client.has_collection(COLLECTION_NAME):
            from pymilvus import CollectionSchema, DataType, FieldSchema

            fields = [
                FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=36),
                FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=self.dim),
                FieldSchema(name="country", dtype=DataType.VARCHAR, max_length=128),
                FieldSchema(name="form", dtype=DataType.VARCHAR, max_length=128),
                FieldSchema(name="language", dtype=DataType.VARCHAR, max_length=16),
            ]
            schema = CollectionSchema(fields=fields)
            self.client.create_collection(
                collection_name=COLLECTION_NAME,
                schema=schema,
            )
            # 创建向量索引
            self.client.create_index(
                collection_name=COLLECTION_NAME,
                field_name="vector",
                index_params={"index_type": "FLAT", "metric_type": "COSINE"},
            )

    async def add_vectors(
        self,
        ids: list[str],
        vectors: np.ndarray,
        metadata: list[dict] | None = None,
    ) -> None:
        data = []
        for i, (poem_id, vector) in enumerate(zip(ids, vectors)):
            row = {
                "id": poem_id,
                "vector": vector.tolist(),
            }
            if metadata and i < len(metadata):
                row.update({
                    "country": metadata[i].get("country", ""),
                    "form": metadata[i].get("form", ""),
                    "language": metadata[i].get("language", ""),
                })
            data.append(row)

        batch_size = 100
        for start in range(0, len(data), batch_size):
            self.client.insert(
                collection_name=COLLECTION_NAME,
                data=data[start : start + batch_size],
            )

    async def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 100,
        filter_ids: set[str] | None = None,
        metadata_filter: dict | None = None,
    ) -> list[VectorSearchResult]:
        # 构建过滤表达式
        filter_expr = ""
        conditions = []
        if filter_ids:
            ids_str = ", ".join(f'"{pid}"' for pid in filter_ids)
            conditions.append(f"id in [{ids_str}]")
        if metadata_filter:
            for key, value in metadata_filter.items():
                if isinstance(value, list):
                    vals = ", ".join(f'"{v}"' for v in value)
                    conditions.append(f"{key} in [{vals}]")
                else:
                    conditions.append(f'{key} == "{value}"')
        if conditions:
            filter_expr = " and ".join(conditions)

        results = self.client.search(
            collection_name=COLLECTION_NAME,
            data=[query_vector.tolist()],
            limit=top_k,
            output_fields=["id"],
            filter=filter_expr or None,
        )

        search_results = []
        if results and results[0]:
            for hit in results[0]:
                search_results.append(
                    VectorSearchResult(
                        id=hit["id"],
                        score=hit["distance"],
                        vector_idx=0,
                    )
                )
        return search_results

    async def delete_vectors(self, ids: list[str]) -> None:
        ids_str = ", ".join(f'"{pid}"' for pid in ids)
        self.client.delete(
            collection_name=COLLECTION_NAME,
            filter=f"id in [{ids_str}]",
        )

    async def count(self) -> int:
        stats = self.client.get_collection_stats(COLLECTION_NAME)
        return stats.get("row_count", 0)

    async def close(self) -> None:
        if self.client:
            self.client.close()
