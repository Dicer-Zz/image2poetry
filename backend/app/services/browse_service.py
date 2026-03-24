"""关键字搜索 & 维度浏览服务

- 关键字搜索: 基于 FTS5 倒排索引 + jieba 分词
- 维度浏览: 按国家/朝代/作者等条件查询（SQL 筛选 + 分页）
"""

from __future__ import annotations

import asyncio
import logging
import re
import sqlite3
import time
from functools import lru_cache

from sqlalchemy import and_, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.poem import PoemORM
from app.models.schemas import (
    AuthorInfo,
    AuthorListResponse,
    BrowsePoemItem,
    BrowseResponse,
    DimensionStatsResponse,
    DimensionValue,
    KeywordPoemResult,
    KeywordSearchRequest,
    KeywordSearchResponse,
    SearchFilters,
)

logger = logging.getLogger(__name__)


# ─── jieba 分词工具 ────────────────────────────────────────────────

_jieba_instance = None


def _get_jieba():
    """延迟加载 jieba 分词器（单例）"""
    global _jieba_instance
    if _jieba_instance is None:
        import jieba
        jieba.initialize()
        _jieba_instance = jieba
        logger.info("jieba 分词器已初始化")
    return _jieba_instance


def _clean_text(text: str) -> str:
    """清理文本，去除标点"""
    if not text:
        return ""
    text = re.sub(r'[^\u4e00-\u9fff\u3400-\u4dbfa-zA-Z0-9\s]', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def _tokenize_query(keyword: str) -> str:
    """将用户查询分词，返回 FTS5 MATCH 语法"""
    jieba_mod = _get_jieba()
    cleaned = _clean_text(keyword)
    if not cleaned:
        return ""
    tokens = [w.strip() for w in jieba_mod.cut(cleaned, cut_all=False) if w.strip()]
    if not tokens:
        return ""
    # 用 OR 连接多个词，提升召回率
    # 同时用引号包裹原始输入以支持精确匹配
    # FTS5 语法: "明月" OR 明 OR 月
    parts = []
    if len(tokens) > 1:
        # 原始整词优先匹配（在 title 和 content 列中搜索）
        parts.append(f'"{cleaned}"')
    for t in tokens:
        parts.append(t)
    return " OR ".join(parts)


def _make_snippet(content: str, max_lines: int = 2, max_chars: int = 120) -> str:
    """提取诗词片段"""
    if not content:
        return ""
    lines = [l.strip() for l in content.split("\n") if l.strip()]
    snippet = "\n".join(lines[:max_lines])
    if len(snippet) > max_chars:
        snippet = snippet[:max_chars] + "…"
    return snippet


# ─── 关键字搜索服务 ────────────────────────────────────────────────

class KeywordSearchService:
    """基于 FTS5 的关键字搜索"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._fts_available = False

    async def initialize(self):
        """检查 FTS5 表是否存在"""
        def _check():
            try:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='poems_fts'"
                )
                exists = cursor.fetchone() is not None
                if exists:
                    cursor.execute("SELECT COUNT(*) FROM poems_fts")
                    count = cursor.fetchone()[0]
                    logger.info(f"FTS5 索引已加载: {count} 条记录")
                else:
                    logger.warning("FTS5 索引不存在，请运行 scripts/build_fts_index.py")
                conn.close()
                return exists
            except Exception as e:
                logger.error(f"检查 FTS5 索引失败: {e}")
                return False

        self._fts_available = await asyncio.to_thread(_check)

    @property
    def available(self) -> bool:
        return self._fts_available

    async def search(
        self,
        request: KeywordSearchRequest,
        db: AsyncSession,
    ) -> KeywordSearchResponse:
        """执行关键字搜索"""
        start_time = time.time()

        if not self._fts_available:
            return KeywordSearchResponse(
                results=[], total=0, page=request.page, page_size=request.page_size
            )

        keyword = request.keyword.strip()
        if not keyword:
            return KeywordSearchResponse(
                results=[], total=0, page=request.page, page_size=request.page_size
            )

        # 1. 在线程中执行 jieba 分词 + FTS5 查询（同步 sqlite3 操作）
        fts_query = await asyncio.to_thread(_tokenize_query, keyword)
        if not fts_query:
            return KeywordSearchResponse(
                results=[], total=0, page=request.page, page_size=request.page_size
            )

        # 2. 查询 FTS5 获取匹配的 poem_id 和 rank
        fts_results = await asyncio.to_thread(
            self._fts_search, fts_query, request.page, request.page_size, request.filters
        )
        matched_ids = [r[0] for r in fts_results["rows"]]
        rank_map = {r[0]: r[1] for r in fts_results["rows"]}

        if not matched_ids:
            elapsed = (time.time() - start_time) * 1000
            return KeywordSearchResponse(
                results=[], total=0, page=request.page, page_size=request.page_size,
                query_time_ms=round(elapsed, 2),
            )

        # 3. 从 ORM 获取完整诗词数据
        query = select(PoemORM).where(PoemORM.id.in_(matched_ids))
        result = await db.execute(query)
        poems_map = {p.id: p for p in result.scalars().all()}

        # 4. 按 rank 排序组装结果
        results = []
        for pid in matched_ids:
            poem = poems_map.get(pid)
            if poem:
                results.append(KeywordPoemResult(
                    poem_id=poem.id,
                    title=poem.title,
                    author=poem.author,
                    content_snippet=_make_snippet(poem.content),
                    country=poem.country,
                    dynasty_or_era=poem.dynasty_or_era,
                    form=poem.form,
                    language=poem.language,
                    is_traditional=bool(poem.is_traditional),
                    relevance_score=round(rank_map.get(pid, 0.0), 4),
                ))

        elapsed = (time.time() - start_time) * 1000
        return KeywordSearchResponse(
            results=results,
            total=fts_results["total"],
            page=request.page,
            page_size=request.page_size,
            query_time_ms=round(elapsed, 2),
        )

    def _fts_search(
        self, fts_query: str, page: int, page_size: int, filters: SearchFilters
    ) -> dict:
        """同步 FTS5 查询（在线程中执行）"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            # 构建带 filter 的查询
            # 先从 FTS5 获取匹配 ID，再与主表 JOIN 过滤
            where_clauses = []
            params: list = [fts_query]

            if filters.countries:
                placeholders = ",".join("?" * len(filters.countries))
                where_clauses.append(f"p.country IN ({placeholders})")
                params.extend(filters.countries)
            if filters.eras:
                placeholders = ",".join("?" * len(filters.eras))
                where_clauses.append(f"p.dynasty_or_era IN ({placeholders})")
                params.extend(filters.eras)
            if filters.language:
                where_clauses.append("p.language = ?")
                params.append(filters.language)
            if filters.forms:
                placeholders = ",".join("?" * len(filters.forms))
                where_clauses.append(f"p.form IN ({placeholders})")
                params.extend(filters.forms)
            if not filters.show_traditional:
                where_clauses.append("(p.is_traditional = 0 OR p.is_traditional IS NULL)")

            extra_where = ""
            if where_clauses:
                extra_where = " AND " + " AND ".join(where_clauses)

            # 计算总数
            count_sql = f"""
                SELECT COUNT(*)
                FROM poems_fts f
                JOIN poems p ON f.poem_id = p.id
                WHERE poems_fts MATCH ?{extra_where}
            """
            cursor.execute(count_sql, params)
            total = cursor.fetchone()[0]

            # 分页查询
            offset = (page - 1) * page_size
            query_sql = f"""
                SELECT f.poem_id, f.rank
                FROM poems_fts f
                JOIN poems p ON f.poem_id = p.id
                WHERE poems_fts MATCH ?{extra_where}
                ORDER BY f.rank
                LIMIT ? OFFSET ?
            """
            cursor.execute(query_sql, params + [page_size, offset])
            rows = cursor.fetchall()

            return {"total": total, "rows": rows}
        except Exception as e:
            logger.error(f"FTS5 查询失败: {e}, query={fts_query}")
            return {"total": 0, "rows": []}
        finally:
            conn.close()


# ─── 维度浏览服务 ──────────────────────────────────────────────────

class BrowseService:
    """按维度（国家/朝代/作者等）浏览诗词"""

    async def browse_poems(
        self,
        db: AsyncSession,
        country: str = "",
        dynasty: str = "",
        author: str = "",
        form: str = "",
        language: str = "",
        show_traditional: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> BrowseResponse:
        """按维度条件浏览诗词（分页）"""
        conditions = []

        if country:
            conditions.append(PoemORM.country == country)
        if dynasty:
            conditions.append(PoemORM.dynasty_or_era == dynasty)
        if author:
            conditions.append(PoemORM.author == author)
        if form:
            conditions.append(PoemORM.form == form)
        if language:
            conditions.append(PoemORM.language == language)
        if not show_traditional:
            conditions.append(
                (PoemORM.is_traditional == False) | (PoemORM.is_traditional.is_(None))  # noqa: E712
            )

        # 计算总数
        count_query = select(func.count(PoemORM.id))
        if conditions:
            count_query = count_query.where(and_(*conditions))
        count_result = await db.execute(count_query)
        total = count_result.scalar() or 0

        # 分页查询
        offset = (page - 1) * page_size
        data_query = select(PoemORM).order_by(PoemORM.author, PoemORM.title)
        if conditions:
            data_query = data_query.where(and_(*conditions))
        data_query = data_query.offset(offset).limit(page_size)
        result = await db.execute(data_query)
        poems = result.scalars().all()

        results = [
            BrowsePoemItem(
                poem_id=p.id,
                title=p.title,
                author=p.author,
                content_snippet=_make_snippet(p.content),
                country=p.country,
                dynasty_or_era=p.dynasty_or_era,
                form=p.form,
                language=p.language,
                is_traditional=bool(p.is_traditional),
            )
            for p in poems
        ]

        return BrowseResponse(
            results=results, total=total, page=page, page_size=page_size
        )

    async def list_authors(
        self,
        db: AsyncSession,
        country: str = "",
        dynasty: str = "",
        keyword: str = "",
        show_traditional: bool = False,
        page: int = 1,
        page_size: int = 50,
    ) -> AuthorListResponse:
        """列出作者（带诗词数量，支持筛选和分页）"""
        conditions = []

        if country:
            conditions.append(PoemORM.country == country)
        if dynasty:
            conditions.append(PoemORM.dynasty_or_era == dynasty)
        if keyword:
            conditions.append(PoemORM.author.like(f"%{keyword}%"))
        if not show_traditional:
            conditions.append(
                (PoemORM.is_traditional == False) | (PoemORM.is_traditional.is_(None))  # noqa: E712
            )

        # 查询作者及其诗词数量
        base_query = (
            select(
                PoemORM.author,
                func.count(PoemORM.id).label("poem_count"),
                PoemORM.country,
                PoemORM.dynasty_or_era,
            )
            .group_by(PoemORM.author, PoemORM.country, PoemORM.dynasty_or_era)
        )
        if conditions:
            base_query = base_query.where(and_(*conditions))

        # 计算总数
        count_query = select(func.count()).select_from(base_query.subquery())
        count_result = await db.execute(count_query)
        total = count_result.scalar() or 0

        # 分页查询，按诗词数量降序
        offset = (page - 1) * page_size
        data_query = base_query.order_by(
            func.count(PoemORM.id).desc()
        ).offset(offset).limit(page_size)

        result = await db.execute(data_query)
        rows = result.all()

        authors = [
            AuthorInfo(
                name=row[0],
                poem_count=row[1],
                country=row[2],
                dynasty_or_era=row[3],
            )
            for row in rows
        ]

        return AuthorListResponse(
            authors=authors, total=total, page=page, page_size=page_size
        )

    async def get_dimension_stats(
        self, db: AsyncSession
    ) -> DimensionStatsResponse:
        """获取各维度的统计信息"""
        # 国家统计
        q = select(PoemORM.country, func.count(PoemORM.id)).group_by(PoemORM.country).order_by(func.count(PoemORM.id).desc())
        result = await db.execute(q)
        countries = [DimensionValue(value=r[0], count=r[1]) for r in result.all()]

        # 朝代统计
        q = select(PoemORM.dynasty_or_era, func.count(PoemORM.id)).group_by(PoemORM.dynasty_or_era).order_by(func.count(PoemORM.id).desc())
        result = await db.execute(q)
        dynasties = [DimensionValue(value=r[0], count=r[1]) for r in result.all()]

        # 语言统计
        q = select(PoemORM.language, func.count(PoemORM.id)).group_by(PoemORM.language).order_by(func.count(PoemORM.id).desc())
        result = await db.execute(q)
        languages = [DimensionValue(value=r[0], count=r[1]) for r in result.all()]

        # 形式统计
        q = select(PoemORM.form, func.count(PoemORM.id)).group_by(PoemORM.form).order_by(func.count(PoemORM.id).desc())
        result = await db.execute(q)
        forms = [DimensionValue(value=r[0], count=r[1]) for r in result.all()]

        # 总数
        q = select(func.count(PoemORM.id))
        result = await db.execute(q)
        total_poems = result.scalar() or 0

        q = select(func.count(func.distinct(PoemORM.author)))
        result = await db.execute(q)
        total_authors = result.scalar() or 0

        return DimensionStatsResponse(
            countries=countries,
            dynasties=dynasties,
            languages=languages,
            forms=forms,
            total_poems=total_poems,
            total_authors=total_authors,
        )
