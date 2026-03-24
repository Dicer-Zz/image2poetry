"""FastAPI 主应用入口"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import init_db
from app.services.browse_service import BrowseService, KeywordSearchService
from app.services.model_service import Qwen3VLEmbedder, Qwen3VLReranker, SentenceTransformerEmbedder
from app.services.search_service import SearchService
from app.vector_stores.factory import create_vector_store

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理 - 启动时加载模型和数据库"""
    logger.info("=" * 60)
    logger.info(f"Starting {settings.app_name} v{settings.app_version}")
    logger.info("=" * 60)

    # 1. 初始化数据库
    logger.info("Initializing database...")
    await init_db()

    # 2. 初始化向量数据库
    logger.info(f"Initializing vector store: {settings.vector_db_type}")
    vector_store = create_vector_store()
    await vector_store.initialize()
    app.state.vector_store = vector_store

    # 3. 加载 Embedding 模型
    # 优先尝试加载 Qwen3-VL-Embedding，失败则回落到 sentence-transformers
    logger.info("Loading embedding model...")
    qwen_embedder = Qwen3VLEmbedder(
        model_path=settings.embedding_model_path,
        device=settings.device,
        dim=settings.embedding_dim,
    )
    await qwen_embedder.initialize()

    if qwen_embedder.model is not None:
        embedding_model = qwen_embedder
        logger.info("Using Qwen3-VL-Embedding model")
    else:
        logger.info("Qwen3-VL-Embedding not available, trying sentence-transformers...")
        st_embedder = SentenceTransformerEmbedder(dim=settings.embedding_dim)
        await st_embedder.initialize()
        if st_embedder.model is not None:
            embedding_model = st_embedder
            logger.info("Using SentenceTransformer embedding model")
        else:
            logger.warning("No real embedding model available, using mock embeddings")
            embedding_model = qwen_embedder  # 使用 mock备用

    app.state.embedding_model = embedding_model

    # 4. 加载 Reranker 模型 (可选)
    reranker_model = None
    if settings.reranker_enabled:
        logger.info("Loading reranker model...")
        reranker_model = Qwen3VLReranker(
            model_path=settings.reranker_model_path,
            device=settings.device,
        )
        await reranker_model.initialize()
    app.state.reranker_model = reranker_model

    # 5. 初始化检索服务
    search_service = SearchService(
        embedding_model=embedding_model,
        reranker_model=reranker_model,
        vector_store=vector_store,
    )
    app.state.search_service = search_service

    # 6. 初始化关键字搜索服务
    logger.info("Initializing keyword search service (FTS5)...")
    keyword_service = KeywordSearchService(db_path=settings.sqlite_db_path)
    await keyword_service.initialize()
    app.state.keyword_service = keyword_service

    # 7. 初始化维度浏览服务
    browse_service = BrowseService()
    app.state.browse_service = browse_service

    logger.info("All services initialized successfully!")

    yield

    # 清理
    logger.info("Shutting down...")
    await vector_store.close()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="图文配诗检索系统 - 基于 Qwen3-VL-Embedding 的多模态诗词检索",
    lifespan=lifespan,
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
from app.api.routes import router  # noqa: E402

app.include_router(router)
