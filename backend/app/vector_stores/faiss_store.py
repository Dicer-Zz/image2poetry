"""FAISS 向量数据库实现"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

from app.core.config import settings
from app.vector_stores.base import BaseVectorStore, VectorSearchResult

logger = logging.getLogger(__name__)


class FAISSVectorStore(BaseVectorStore):
    """基于 FAISS 的向量存储

    使用 IndexFlatIP (内积) 作为基础索引，后续可切换为 IndexIVFFlat 等 ANN 索引。
    由于 FAISS 不原生支持 ID 映射和元数据过滤，需要额外维护 ID 映射表。
    """

    def __init__(self, index_path: str | None = None, dim: int | None = None):
        self.index_path = Path(index_path or settings.faiss_index_path)
        self.dim = dim or settings.embedding_dim
        self.index = None
        # ID 映射: vector_idx -> poem_id
        self._idx_to_id: dict[int, str] = {}
        self._id_to_idx: dict[str, int] = {}
        self._next_idx: int = 0
        # 元数据缓存 (用于过滤)
        self._metadata: dict[int, dict] = {}
        # 脏标记：只有写入新向量后才需要保存
        self._dirty: bool = False

    async def initialize(self) -> None:
        import faiss

        mapping_path = self.index_path.with_suffix(".mapping.json")
        if self.index_path.exists() and mapping_path.exists():
            logger.info(f"Loading FAISS index from {self.index_path}")
            self.index = faiss.read_index(str(self.index_path))
            with open(mapping_path) as f:
                data = json.load(f)
            self._idx_to_id = {int(k): v for k, v in data["idx_to_id"].items()}
            self._id_to_idx = data["id_to_idx"]
            self._next_idx = data.get("next_idx", len(self._idx_to_id))
            self._metadata = {int(k): v for k, v in data.get("metadata", {}).items()}
        else:
            logger.info(f"Creating new FAISS index with dim={self.dim}")
            self.index = faiss.IndexFlatIP(self.dim)
            self.index_path.parent.mkdir(parents=True, exist_ok=True)

    async def add_vectors(
        self,
        ids: list[str],
        vectors: np.ndarray,
        metadata: list[dict] | None = None,
    ) -> None:
        import faiss

        if vectors.dtype != np.float32:
            vectors = vectors.astype(np.float32)

        # L2 归一化后使用内积 = 余弦相似度
        faiss.normalize_L2(vectors)
        self.index.add(vectors)

        for i, poem_id in enumerate(ids):
            idx = self._next_idx
            self._idx_to_id[idx] = poem_id
            self._id_to_idx[poem_id] = idx
            if metadata and i < len(metadata):
                self._metadata[idx] = metadata[i]
            self._next_idx += 1

        self._dirty = True
        self._save()

    async def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 100,
        filter_ids: set[str] | None = None,
        metadata_filter: dict | None = None,
    ) -> list[VectorSearchResult]:
        import faiss

        if query_vector.ndim == 1:
            query_vector = query_vector.reshape(1, -1)
        if query_vector.dtype != np.float32:
            query_vector = query_vector.astype(np.float32)
        faiss.normalize_L2(query_vector)

        # FAISS 不支持原生过滤，先检索更多再过滤
        search_k = min(top_k * 5, self.index.ntotal) if filter_ids else top_k
        scores, indices = self.index.search(query_vector, search_k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue
            poem_id = self._idx_to_id.get(int(idx))
            if poem_id is None:
                continue
            if filter_ids and poem_id not in filter_ids:
                continue
            results.append(
                VectorSearchResult(
                    id=poem_id,
                    score=float(score),
                    vector_idx=int(idx),
                )
            )
            if len(results) >= top_k:
                break

        return results

    async def delete_vectors(self, ids: list[str]) -> None:
        # FAISS IndexFlatIP 不支持删除，需要重建索引
        logger.warning("FAISS IndexFlat does not support deletion. Use rebuild instead.")

    async def count(self) -> int:
        return self.index.ntotal if self.index else 0

    async def close(self) -> None:
        # 只有写入过新向量才保存，避免热重载时用旧索引覆盖磁盘
        if self._dirty:
            self._save()
        else:
            logger.info("Vector store closed (read-only, skip save)")

    def _save(self) -> None:
        import faiss

        if self.index is not None:
            faiss.write_index(self.index, str(self.index_path))
            mapping_path = self.index_path.with_suffix(".mapping.json")
            with open(mapping_path, "w") as f:
                json.dump(
                    {
                        "idx_to_id": {str(k): v for k, v in self._idx_to_id.items()},
                        "id_to_idx": self._id_to_idx,
                        "next_idx": self._next_idx,
                        "metadata": {str(k): v for k, v in self._metadata.items()},
                    },
                    f,
                    ensure_ascii=False,
                )
