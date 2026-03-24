"""检索服务 - 两阶段检索: 筛选+粗排(Embedding)+精排(Reranker)"""

from __future__ import annotations

import logging
import time

import numpy as np
from PIL import Image
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.poem import PoemORM
from app.models.schemas import PoemResult, SearchFilters, SearchResponse
from app.services.model_service import BaseEmbeddingModel, BaseRerankerModel
from app.vector_stores.base import BaseVectorStore

logger = logging.getLogger(__name__)

SEARCH_INSTRUCTION = "Find poems that match this input."


class SearchService:
    """核心检索服务

    实现两阶段检索:
    1. 筛选: 根据 filters 从 SQLite 获取候选 ID
    2. 粗排: 使用 Embedding 模型在向量数据库中检索 top-K
    3. 精排: 使用 Reranker 模型对 top-K 精排，返回 top-N
    """

    def __init__(
        self,
        embedding_model: BaseEmbeddingModel,
        reranker_model: BaseRerankerModel | None,
        vector_store: BaseVectorStore,
    ):
        self.embedding_model = embedding_model
        self.reranker_model = reranker_model
        self.vector_store = vector_store

    async def search_by_text(
        self,
        text: str,
        filters: SearchFilters,
        top_k: int,
        db: AsyncSession,
    ) -> SearchResponse:
        """文字配诗检索"""
        start_time = time.time()

        # 1. 生成 query embedding
        query_embedding = await self.embedding_model.encode_text(
            text, instruction=SEARCH_INSTRUCTION
        )

        # 2 & 3. 筛选 + 粗排 + 精排
        results = await self._search_pipeline(
            query_embedding=query_embedding,
            query_for_rerank={"text": text},
            filters=filters,
            top_k=top_k,
            db=db,
        )

        elapsed_ms = (time.time() - start_time) * 1000
        return SearchResponse(results=results, total=len(results), query_time_ms=round(elapsed_ms, 2))

    async def search_by_image(
        self,
        image: Image.Image,
        filters: SearchFilters,
        top_k: int,
        db: AsyncSession,
    ) -> SearchResponse:
        """图片配诗检索"""
        start_time = time.time()

        query_embedding = await self.embedding_model.encode_image(
            image, instruction=SEARCH_INSTRUCTION
        )

        results = await self._search_pipeline(
            query_embedding=query_embedding,
            query_for_rerank={"image": image},
            filters=filters,
            top_k=top_k,
            db=db,
        )

        elapsed_ms = (time.time() - start_time) * 1000
        return SearchResponse(results=results, total=len(results), query_time_ms=round(elapsed_ms, 2))

    async def search_by_mixed(
        self,
        text: str,
        image: Image.Image,
        filters: SearchFilters,
        top_k: int,
        db: AsyncSession,
    ) -> SearchResponse:
        """混合模态配诗检索"""
        start_time = time.time()

        query_embedding = await self.embedding_model.encode_mixed(
            text, image, instruction=SEARCH_INSTRUCTION
        )

        results = await self._search_pipeline(
            query_embedding=query_embedding,
            query_for_rerank={"text": text, "image": image},
            filters=filters,
            top_k=top_k,
            db=db,
        )

        elapsed_ms = (time.time() - start_time) * 1000
        return SearchResponse(results=results, total=len(results), query_time_ms=round(elapsed_ms, 2))

    async def _search_pipeline(
        self,
        query_embedding: np.ndarray,
        query_for_rerank: dict,
        filters: SearchFilters,
        top_k: int,
        db: AsyncSession,
    ) -> list[PoemResult]:
        """通用检索管道"""

        # Step 1: 筛选 - 从 SQLite 获取符合条件的候选 ID
        filter_ids = await self._apply_filters(filters, db)

        # Step 2: 粗排 - 向量检索 top-K
        coarse_k = settings.search_top_k_coarse
        vector_results = await self.vector_store.search(
            query_vector=query_embedding,
            top_k=coarse_k,
            filter_ids=filter_ids,
        )

        if not vector_results:
            return []

        # 获取候选诗词元数据
        candidate_ids = [r.id for r in vector_results]
        poems_map = await self._get_poems_by_ids(candidate_ids, db)

        # Step 3: 精排 (如果启用 Reranker)
        if settings.reranker_enabled and self.reranker_model is not None:
            documents = []
            valid_candidates = []
            for vr in vector_results:
                poem = poems_map.get(vr.id)
                if poem:
                    documents.append({"text": poem.content})
                    valid_candidates.append((vr, poem))

            if documents:
                scores = await self.reranker_model.rerank(
                    query=query_for_rerank,
                    documents=documents,
                    instruction="为用户的输入检索最匹配的诗句。",
                )

                # 按精排分数重新排序
                scored = list(zip(valid_candidates, scores))
                scored.sort(key=lambda x: x[1], reverse=True)

                results = []
                for (vr, poem), score in scored[:top_k]:
                    results.append(self._to_poem_result(poem, float(score)))
                return results
        else:
            # 不使用 Reranker，直接用粗排分数
            results = []
            for vr in vector_results[:top_k]:
                poem = poems_map.get(vr.id)
                if poem:
                    # 归一化分数到 0-1
                    score = max(0.0, min(1.0, (vr.score + 1) / 2))
                    results.append(self._to_poem_result(poem, score))
            return results

    async def _apply_filters(
        self, filters: SearchFilters, db: AsyncSession
    ) -> set[str] | None:
        """根据筛选条件从 SQLite 获取候选诗词 ID 集合"""
        conditions = []
    
        # 默认过滤繁体诗词，除非用户勾选 show_traditional
        if not filters.show_traditional:
            conditions.append(
                (PoemORM.is_traditional == False) | (PoemORM.is_traditional.is_(None))  # noqa: E712
            )
    
        if filters.countries:
            conditions.append(PoemORM.country.in_(filters.countries))
        if filters.eras:
            conditions.append(PoemORM.dynasty_or_era.in_(filters.eras))
        if filters.forms:
            conditions.append(PoemORM.form.in_(filters.forms))
        if filters.language:
            conditions.append(PoemORM.language == filters.language)
        # tags 过滤需要 JSON 查询，这里简化处理
        if filters.themes:
            # SQLite JSON 支持有限，使用 LIKE 匹配
            tag_conditions = []
            for theme in filters.themes:
                tag_conditions.append(PoemORM.tags.like(f'%"{theme}"%'))
            if tag_conditions:
                from sqlalchemy import or_
                conditions.append(or_(*tag_conditions))

        if not conditions:
            return None  # 无筛选条件，搜索全部

        query = select(PoemORM.id).where(and_(*conditions))
        result = await db.execute(query)
        ids = {row[0] for row in result.fetchall()}
        return ids if ids else set()

    async def _get_poems_by_ids(
        self, ids: list[str], db: AsyncSession
    ) -> dict[str, PoemORM]:
        """批量获取诗词元数据"""
        query = select(PoemORM).where(PoemORM.id.in_(ids))
        result = await db.execute(query)
        poems = result.scalars().all()
        return {p.id: p for p in poems}

    @staticmethod
    def _to_poem_result(poem: PoemORM, score: float) -> PoemResult:
        """将 ORM 对象转换为 API 响应"""
        # 提取诗词片段（取前两行或前80字符）
        content = poem.content or ""
        lines = [l.strip() for l in content.split("\n") if l.strip()]
        snippet = "\n".join(lines[:2]) if lines else content[:80]

        return PoemResult(
            poem_id=poem.id,
            title=poem.title,
            author=poem.author,
            content_snippet=snippet,
            score=round(score, 4),
            country=poem.country,
            dynasty_or_era=poem.dynasty_or_era,
            form=poem.form,
            language=poem.language,
            is_traditional=bool(poem.is_traditional),
        )
