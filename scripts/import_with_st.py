#!/usr/bin/env python3
"""使用 sentence-transformers 导入诗词数据"""

import asyncio
import json
import logging
import sys
from pathlib import Path
import numpy as np

# 添加 backend 到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def import_poems(data_path: str):
    """导入诗词数据"""
    from app.core.database import init_db, async_session_factory
    from app.models.poem import PoemORM
    from app.vector_stores.factory import create_vector_store
    from app.core.config import settings
    from app.services.model_service import SentenceTransformerEmbedder

    # 1. 初始化数据库
    logger.info("Initializing database...")
    from app.core.database import engine
    from app.models.poem import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables recreated")

    # 2. 初始化向量库（先删除旧索引，确保与数据库同步）
    logger.info("Initializing vector store...")
    faiss_index_path = Path(settings.faiss_index_path)
    mapping_path = faiss_index_path.with_suffix(".mapping.json")
    for p in [faiss_index_path, mapping_path]:
        if p.exists():
            p.unlink()
            logger.info(f"Deleted old index file: {p}")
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

    # 5. 生成向量并导入向量库（使用 sentence-transformers 生成语义向量）
    logger.info("Loading embedding model...")
    embedder = SentenceTransformerEmbedder()
    await embedder.initialize()
    if embedder.model is None:
        logger.error("sentence-transformers 加载失败，请先安装: pip install sentence-transformers")
        return

    logger.info("Generating embeddings...")
    embeddings = []
    for i, poem in enumerate(poems):
        content = poem["content"]
        embedding = await embedder.encode_text(content)
        embeddings.append((poem["id"], embedding))
        if (i + 1) % 100 == 0:
            logger.info(f"  {i + 1}/{len(poems)} embeddings generated")
    logger.info(f"Generated {len(embeddings)} embeddings using sentence-transformers")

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
