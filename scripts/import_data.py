#!/usr/bin/env python3
"""导入诗词数据到数据库和向量库"""

import asyncio
import json
import logging
import sys
from pathlib import Path

# 添加 backend 到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def import_poems(data_path: str):
    """导入诗词数据"""
    from app.core.database import init_db, async_session_factory
    from app.models.poem import PoemORM
    from app.vector_stores.factory import create_vector_store
    from app.services.model_service import Qwen3VLEmbedder
    from app.core.config import settings
    import numpy as np

    # 1. 初始化数据库
    logger.info("Initializing database...")
    await init_db()

    # 2. 初始化向量库
    logger.info("Initializing vector store...")
    vector_store = create_vector_store()
    await vector_store.initialize()

    # 3. 加载数据
    logger.info(f"Loading poems from {data_path}...")
    poems = []
    with open(data_path, encoding="utf-8") as f:
        for line in f:
            poems.append(json.loads(line.strip()))
    logger.info(f"Loaded {len(poems)} poems")

    # 4. 导入到数据库
    logger.info("Importing to database...")
    async with async_session_factory() as session:
        for poem_data in poems:
            poem = PoemORM(
                id=poem_data["id"],
                title=poem_data["title"],
                author=poem_data["author"],
                content=poem_data["content"],
                dynasty_or_era=poem_data["dynasty_or_era"],
                country=poem_data["country"],
                language=poem_data["language"],
                form=poem_data["form"],
                tags=poem_data.get("tags", []),
                translation_zh=poem_data.get("translation_zh"),
                source=poem_data["source"],
                source_url=poem_data.get("source_url"),
            )
            session.add(poem)
        await session.commit()
    logger.info("Database import complete")

    # 5. 生成向量并导入向量库 (使用 mock embedding)
    logger.info("Generating embeddings and importing to vector store...")
    
    # 尝试加载真实模型，失败则使用 mock
    try:
        embedder = Qwen3VLEmbedder(
            model_path=settings.embedding_model_path,
            device=settings.device,
            dim=settings.embedding_dim,
        )
        await embedder.initialize()
        logger.info("Using real embedding model")
    except Exception as e:
        logger.warning(f"Failed to load embedding model: {e}")
        logger.warning("Using mock embeddings (random vectors)")
        embedder = None

    embeddings = []
    for poem in poems:
        if embedder:
            # 使用真实模型
            embedding = await embedder.encode_text(poem["content"])
        else:
            # 使用 mock 随机向量
            embedding = np.random.randn(settings.embedding_dim).astype(np.float32)
            embedding = embedding / np.linalg.norm(embedding)
        embeddings.append((poem["id"], embedding))

    # 添加到向量库
    ids = [e[0] for e in embeddings]
    vectors = np.array([e[1] for e in embeddings], dtype=np.float32)
    await vector_store.add_vectors(ids, vectors)
    await vector_store.close()
    
    logger.info(f"Vector store import complete: {len(embeddings)} vectors")
    logger.info("All data imported successfully!")


if __name__ == "__main__":
    data_file = sys.argv[1] if len(sys.argv) > 1 else "data/processed_poems.jsonl"
    asyncio.run(import_poems(data_file))
