"""API 路由 - 检索、筛选、诗词详情、健康检查、关键字搜索、维度浏览"""

from __future__ import annotations

import io
import json
import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.filter_options import FILTER_OPTIONS
from app.models.poem import PoemORM
from app.models.schemas import (
    AuthorListResponse,
    BrowseResponse,
    DimensionStatsResponse,
    FilterOptions,
    KeywordSearchRequest,
    KeywordSearchResponse,
    MixedSearchRequest,
    PoemDetail,
    SearchFilters,
    SearchResponse,
    TextSearchRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter()


def _get_search_service():
    """从应用 state 获取 search_service"""
    from app.main import app
    return app.state.search_service


def _get_keyword_service():
    """从应用 state 获取 keyword_search_service"""
    from app.main import app
    return app.state.keyword_service


def _get_browse_service():
    """从应用 state 获取 browse_service"""
    from app.main import app
    return app.state.browse_service


# ─── 健康检查 ──────────────────────────────────────────────────────

@router.get("/api/health")
async def health_check():
    """服务健康检查"""
    return {"status": "ok", "service": "image2poetry"}


# ─── 筛选选项 ──────────────────────────────────────────────────────

@router.get("/api/filters/options", response_model=FilterOptions)
async def get_filter_options():
    """获取所有筛选选项及联动关系"""
    return FILTER_OPTIONS


# ─── 文字配诗 ──────────────────────────────────────────────────────

@router.post("/api/search/text", response_model=SearchResponse)
async def search_by_text(
    request: TextSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    """文字配诗检索"""
    search_service = _get_search_service()
    return await search_service.search_by_text(
        text=request.text,
        filters=request.filters,
        top_k=request.top_k,
        db=db,
    )


# ─── 图片配诗 ──────────────────────────────────────────────────────

@router.post("/api/search/image", response_model=SearchResponse)
async def search_by_image(
    image: UploadFile = File(...),
    filters: str = Form(default="{}"),
    top_k: int = Form(default=10),
    db: AsyncSession = Depends(get_db),
):
    """图片配诗检索"""
    # 解析图片
    try:
        image_bytes = await image.read()
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"无法解析图片: {e}")

    # 解析筛选条件
    try:
        filter_data = json.loads(filters) if isinstance(filters, str) else filters
        search_filters = SearchFilters(**filter_data)
    except Exception:
        search_filters = SearchFilters()

    search_service = _get_search_service()
    return await search_service.search_by_image(
        image=pil_image,
        filters=search_filters,
        top_k=min(top_k, 50),
        db=db,
    )


# ─── 混合模态配诗 ─────────────────────────────────────────────────

@router.post("/api/search/mixed", response_model=SearchResponse)
async def search_by_mixed(
    image: UploadFile = File(...),
    text: str = Form(default=""),
    filters: str = Form(default="{}"),
    top_k: int = Form(default=10),
    db: AsyncSession = Depends(get_db),
):
    """混合模态配诗检索"""
    # 解析图片
    try:
        image_bytes = await image.read()
        pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"无法解析图片: {e}")

    # 解析筛选条件
    try:
        filter_data = json.loads(filters) if isinstance(filters, str) else filters
        search_filters = SearchFilters(**filter_data)
    except Exception:
        search_filters = SearchFilters()

    search_service = _get_search_service()
    return await search_service.search_by_mixed(
        text=text,
        image=pil_image,
        filters=search_filters,
        top_k=min(top_k, 50),
        db=db,
    )


# ─── 关键字搜索 ──────────────────────────────────────────────────────

@router.post("/api/search/keyword", response_model=KeywordSearchResponse)
async def search_by_keyword(
    request: KeywordSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    """关键字搜索 - 基于 FTS5 倒排索引"""
    keyword_service = _get_keyword_service()
    if not keyword_service.available:
        raise HTTPException(status_code=503, detail="关键字搜索索引未就绪，请运行 build_fts_index.py")
    return await keyword_service.search(request, db)


# ─── 维度浏览 ──────────────────────────────────────────────────────

@router.get("/api/browse/poems", response_model=BrowseResponse)
async def browse_poems(
    country: str = Query(default="", description="国家"),
    dynasty: str = Query(default="", description="朝代"),
    author: str = Query(default="", description="作者"),
    form: str = Query(default="", description="诗歌形式"),
    language: str = Query(default="", description="语言"),
    show_traditional: bool = Query(default=False, description="是否包含繁体"),
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=20, ge=1, le=100, description="每页数量"),
    db: AsyncSession = Depends(get_db),
):
    """按维度浏览诗词（分页）"""
    browse_service = _get_browse_service()
    return await browse_service.browse_poems(
        db=db,
        country=country, dynasty=dynasty, author=author,
        form=form, language=language, show_traditional=show_traditional,
        page=page, page_size=page_size,
    )


@router.get("/api/browse/authors", response_model=AuthorListResponse)
async def browse_authors(
    country: str = Query(default="", description="国家"),
    dynasty: str = Query(default="", description="朝代"),
    keyword: str = Query(default="", description="作者名关键字"),
    show_traditional: bool = Query(default=False, description="是否包含繁体"),
    page: int = Query(default=1, ge=1, description="页码"),
    page_size: int = Query(default=50, ge=1, le=200, description="每页数量"),
    db: AsyncSession = Depends(get_db),
):
    """浏览作者列表（带诗词数量统计）"""
    browse_service = _get_browse_service()
    return await browse_service.list_authors(
        db=db,
        country=country, dynasty=dynasty, keyword=keyword,
        show_traditional=show_traditional,
        page=page, page_size=page_size,
    )


@router.get("/api/browse/stats", response_model=DimensionStatsResponse)
async def get_dimension_stats(
    db: AsyncSession = Depends(get_db),
):
    """获取各维度统计信息（国家、朝代、语言、形式的数量分布）"""
    browse_service = _get_browse_service()
    return await browse_service.get_dimension_stats(db)


# ─── 诗词详情 ──────────────────────────────────────────────────────

@router.get("/api/poems/{poem_id}", response_model=PoemDetail)
async def get_poem_detail(
    poem_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取单条诗词完整详情"""
    result = await db.execute(select(PoemORM).where(PoemORM.id == poem_id))
    poem = result.scalar_one_or_none()

    if not poem:
        raise HTTPException(status_code=404, detail="诗词未找到")

    return PoemDetail(
        id=poem.id,
        title=poem.title,
        author=poem.author,
        content=poem.content,
        dynasty_or_era=poem.dynasty_or_era,
        country=poem.country,
        language=poem.language,
        form=poem.form,
        tags=poem.tags or [],
        translation_zh=poem.translation_zh,
        source=poem.source,
        source_url=poem.source_url,
        is_traditional=bool(poem.is_traditional),
        title_traditional=poem.title_traditional,
        content_traditional=poem.content_traditional,
    )
