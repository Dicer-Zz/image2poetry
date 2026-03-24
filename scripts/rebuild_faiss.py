#!/usr/bin/env python3
"""从数据库重建 FAISS 向量索引（不重新导入数据库）"""

import asyncio
import logging
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


async def rebuild_faiss():
    from app.core.config import settings
    from app.core.database import async_session_factory, init_db
    from app.models.poem import PoemORM
    from app.services.model_service import SentenceTransformerEmbedder
    from sqlalchemy import select
    import faiss

    # 1. 读取所有诗词
    logger.info("Reading poems from database...")
    await init_db()
    async with async_session_factory() as db:
        result = await db.execute(select(PoemORM.id, PoemORM.content))
        rows = result.all()
    logger.info(f"Loaded {len(rows)} poems from DB")

    # 2. 加载 embedder
    logger.info("Loading SentenceTransformer...")
    embedder = SentenceTransformerEmbedder()
    await embedder.initialize()
    if embedder.model is None:
        logger.error("Failed to load sentence-transformers model")
        return
    logger.info("Embedder loaded successfully")

    # 3. 批量生成向量
    BATCH_SIZE = 64
    poem_ids = [r[0] for r in rows]
    contents = [r[1] for r in rows]

    logger.info(f"Generating embeddings in batches of {BATCH_SIZE}...")
    all_embeddings = []
    total = len(contents)

    for i in range(0, total, BATCH_SIZE):
        batch = contents[i:i + BATCH_SIZE]
        # 批量编码
        vecs = embedder.model.encode(
            batch,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        all_embeddings.append(vecs.astype(np.float32))
        if (i + BATCH_SIZE) % 500 == 0 or i + BATCH_SIZE >= total:
            logger.info(f"  {min(i + BATCH_SIZE, total)}/{total} embeddings done")

    all_embeddings = np.vstack(all_embeddings)
    logger.info(f"Generated {len(all_embeddings)} embeddings, shape={all_embeddings.shape}")

    # 4. 构建 FAISS 索引
    logger.info("Building FAISS index...")
    dim = all_embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)
    faiss.normalize_L2(all_embeddings)
    index.add(all_embeddings)
    logger.info(f"FAISS index ntotal={index.ntotal}")

    # 5. 构建 mapping
    idx_to_id = {i: pid for i, pid in enumerate(poem_ids)}
    id_to_idx = {pid: i for i, pid in enumerate(poem_ids)}

    # 6. 删除旧索引，写入新索引
    faiss_path = Path(settings.faiss_index_path)
    mapping_path = faiss_path.with_suffix(".mapping.json")
    faiss_path.parent.mkdir(parents=True, exist_ok=True)

    if faiss_path.exists():
        faiss_path.unlink()
    if mapping_path.exists():
        mapping_path.unlink()

    faiss.write_index(index, str(faiss_path))
    import json
    with open(mapping_path, "w") as f:
        json.dump(
            {
                "idx_to_id": {str(k): v for k, v in idx_to_id.items()},
                "id_to_idx": id_to_idx,
                "next_idx": len(poem_ids),
                "metadata": {},
            },
            f,
            ensure_ascii=False,
        )

    logger.info(f"FAISS index saved to {faiss_path}")
    logger.info(f"Mapping saved to {mapping_path}")
    logger.info("Done! Rebuild complete.")


if __name__ == "__main__":
    asyncio.run(rebuild_faiss())
