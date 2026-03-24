"""向量数据库抽象基类"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np


@dataclass
class VectorSearchResult:
    """向量搜索单条结果"""

    id: str  # poem_id
    score: float
    vector_idx: int


class BaseVectorStore(ABC):
    """向量数据库抽象接口"""

    @abstractmethod
    async def initialize(self) -> None:
        """初始化向量数据库连接/索引"""
        ...

    @abstractmethod
    async def add_vectors(
        self,
        ids: list[str],
        vectors: np.ndarray,
        metadata: list[dict] | None = None,
    ) -> None:
        """批量添加向量

        Args:
            ids: 诗词 ID 列表
            vectors: embedding 向量矩阵 (N, dim)
            metadata: 元数据列表 (可选，用于带过滤检索)
        """
        ...

    @abstractmethod
    async def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 100,
        filter_ids: set[str] | None = None,
        metadata_filter: dict | None = None,
    ) -> list[VectorSearchResult]:
        """向量检索

        Args:
            query_vector: 查询向量 (dim,)
            top_k: 返回 top-K 结果
            filter_ids: 候选 ID 集合 (预筛选结果)
            metadata_filter: 元数据过滤条件
        """
        ...

    @abstractmethod
    async def delete_vectors(self, ids: list[str]) -> None:
        """删除向量"""
        ...

    @abstractmethod
    async def count(self) -> int:
        """返回总向量数"""
        ...

    @abstractmethod
    async def close(self) -> None:
        """关闭连接"""
        ...
