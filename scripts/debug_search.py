#!/usr/bin/env python3
"""直接测试 FAISS 搜索是否正常"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

async def main():
    from app.core.config import settings
    from app.vector_stores.faiss_store import FAISSVectorStore
    from app.services.model_service import SentenceTransformerEmbedder

    # 1. 加载向量库
    print("Loading vector store...")
    vs = FAISSVectorStore()
    await vs.initialize()
    print(f"  FAISS ntotal: {vs.index.ntotal}")
    print(f"  idx_to_id size: {len(vs._idx_to_id)}")
    print(f"  id_to_idx size: {len(vs._id_to_idx)}")
    print(f"  next_idx: {vs._next_idx}")
    # 打印前3条映射
    for k, v in list(vs._idx_to_id.items())[:3]:
        print(f"    idx {k} -> {v}")

    # 2. 加载 embedder
    print("\nLoading embedder...")
    embedder = SentenceTransformerEmbedder()
    await embedder.initialize()
    print(f"  Model loaded: {embedder.model is not None}")

    # 3. 编码查询
    query = "月亮"
    print(f"\nEncoding query: {query}")
    vec = await embedder.encode_text(query)
    print(f"  Vector shape: {vec.shape}, norm: {float((vec**2).sum()**0.5):.4f}")

    # 4. 直接 FAISS 搜索
    import numpy as np
    import faiss
    q = vec.reshape(1, -1).astype(np.float32)
    faiss.normalize_L2(q)
    scores, indices = vs.index.search(q, 5)
    print(f"\nRaw FAISS results:")
    print(f"  scores: {scores[0]}")
    print(f"  indices: {indices[0]}")

    # 5. 通过 vector_store.search
    print("\nSearch via vector_store.search:")
    results = await vs.search(vec, top_k=5)
    print(f"  results count: {len(results)}")
    for r in results:
        print(f"  id={r.id}, score={r.score:.4f}, idx={r.vector_idx}")

    # 6. 查 DB
    if results:
        from app.core.database import async_session_factory, init_db
        await init_db()
        from app.models.poem import PoemORM
        from sqlalchemy import select
        async with async_session_factory() as db:
            ids = [r.id for r in results]
            q2 = select(PoemORM).where(PoemORM.id.in_(ids))
            rows = (await db.execute(q2)).scalars().all()
            print(f"\nDB results: {len(rows)}")
            for p in rows:
                print(f"  {p.title} - {p.author}")

asyncio.run(main())
