#!/usr/bin/env python3
"""使用 Qwen3-VL-Embedding-2B 从数据库重建 FAISS 向量索引"""

import asyncio
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np

# 添加 backend 到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# ---------- Embedding 模型加载 ----------

def _patch_transformers_compat():
    """修补 transformers>=5.x 移除的符号，确保官方脚本可正常导入"""
    import importlib
    mod = importlib.import_module("transformers.utils.generic")
    if not hasattr(mod, "check_model_inputs"):
        mod.check_model_inputs = None  # 官方脚本中已注释掉，只需存在即可


def load_embedder(device: str = "mps", max_length: int = 512):
    """加载官方 Qwen3VLEmbedder，支持 MPS 设备

    Args:
        device: 推理设备
        max_length: token 最大长度（古诗很短，512 足够，远小于默认 8192）
    """
    import torch
    _patch_transformers_compat()

    # 将官方脚本加入 sys.path
    model_scripts_dir = str(PROJECT_ROOT / "models" / "Qwen3-VL-Embedding-2B" / "scripts")
    if model_scripts_dir not in sys.path:
        sys.path.insert(0, model_scripts_dir)

    from qwen3_vl_embedding import Qwen3VLEmbedder as OfficialEmbedder

    model_path = str(PROJECT_ROOT / "models" / "Qwen3-VL-Embedding-2B")
    logger.info(f"Loading Qwen3-VL-Embedding from {model_path} ...")

    embedder = OfficialEmbedder(
        model_name_or_path=model_path,
        torch_dtype=torch.float16,
        max_length=max_length,                # 古诗短文本，大幅缩减 padding
        attn_implementation="sdpa",           # Scaled Dot-Product Attention 加速
    )

    # 将模型移到目标设备
    if device == "mps" and torch.backends.mps.is_available():
        embedder.model = embedder.model.to("mps")
        logger.info("Moved embedding model to MPS device")
    elif device == "cuda" and torch.cuda.is_available():
        embedder.model = embedder.model.to("cuda")
        logger.info("Moved embedding model to CUDA device")
    else:
        logger.info("Using CPU device")

    return embedder


def batch_encode(embedder, texts: list[str], batch_size: int = 64, instruction: str = "") -> np.ndarray:
    """批量编码文本，返回 numpy 向量矩阵"""
    import torch
    from tqdm import tqdm

    all_embeddings = []
    total = len(texts)

    for i in tqdm(range(0, total, batch_size), desc="Encoding", total=(total + batch_size - 1) // batch_size):
        batch_texts = texts[i : i + batch_size]
        inputs = []
        for t in batch_texts:
            item = {"text": t}
            if instruction:
                item["instruction"] = instruction
            inputs.append(item)

        with torch.no_grad():
            embeddings = embedder.process(inputs)  # 返回归一化后的 tensor

        if isinstance(embeddings, torch.Tensor):
            batch_vecs = embeddings.cpu().float().numpy()
        else:
            batch_vecs = np.array(embeddings, dtype=np.float32)

        all_embeddings.append(batch_vecs)

    return np.vstack(all_embeddings)


# ---------- 主流程 ----------

async def rebuild():
    from app.core.config import settings
    from app.core.database import async_session_factory, init_db
    from app.models.poem import PoemORM
    from sqlalchemy import select

    t0 = time.time()

    # 1. 读取所有诗词
    logger.info("Reading poems from database ...")
    await init_db()
    async with async_session_factory() as db:
        result = await db.execute(select(PoemORM.id, PoemORM.content, PoemORM.title, PoemORM.author))
        rows = result.all()
    logger.info(f"Loaded {len(rows)} poems from DB")

    poem_ids = [r[0] for r in rows]
    # 组合 title + author + content 作为嵌入文本，提高匹配质量
    texts = []
    for r in rows:
        title = r[2] or ""
        author = r[3] or ""
        content = r[1] or ""
        texts.append(f"{title}\n{author}\n{content}")

    # 2. 加载 Embedding 模型（必须在 import faiss 之前，否则 segfault）
    device = settings.device
    embedder = load_embedder(device=device)

    # 3. 批量生成向量
    logger.info("Generating embeddings ...")
    doc_instruction = "Represent this poem for retrieval."
    all_embeddings = batch_encode(
        embedder, texts, batch_size=64, instruction=doc_instruction
    )
    logger.info(f"Generated {all_embeddings.shape[0]} embeddings, dim={all_embeddings.shape[1]}")

    # 释放模型显存
    del embedder
    import gc; gc.collect()

    # 4. 截断到目标维度（MRL 降维）
    target_dim = settings.embedding_dim
    if all_embeddings.shape[1] > target_dim:
        logger.info(f"Truncating from {all_embeddings.shape[1]} to {target_dim} dims (MRL)")
        all_embeddings = all_embeddings[:, :target_dim]
        # 重新归一化
        norms = np.linalg.norm(all_embeddings, axis=1, keepdims=True)
        all_embeddings = all_embeddings / (norms + 1e-12)

    all_embeddings = all_embeddings.astype(np.float32)

    # 5. 构建 FAISS 索引（延迟导入 faiss 避免与 transformers 冲突）
    logger.info("Building FAISS index ...")
    import faiss
    dim = all_embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)
    faiss.normalize_L2(all_embeddings)
    index.add(all_embeddings)
    logger.info(f"FAISS index ntotal={index.ntotal}, dim={dim}")

    # 6. 构建 mapping
    idx_to_id = {i: pid for i, pid in enumerate(poem_ids)}
    id_to_idx = {pid: i for i, pid in enumerate(poem_ids)}

    # 7. 删除旧索引，写入新索引
    faiss_path = Path(settings.faiss_index_path)
    mapping_path = faiss_path.with_suffix(".mapping.json")
    faiss_path.parent.mkdir(parents=True, exist_ok=True)

    if faiss_path.exists():
        faiss_path.unlink()
    if mapping_path.exists():
        mapping_path.unlink()

    faiss.write_index(index, str(faiss_path))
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

    elapsed = time.time() - t0
    logger.info(f"FAISS index saved to {faiss_path}")
    logger.info(f"Mapping saved to {mapping_path}")
    logger.info(f"Done! Rebuilt {index.ntotal} vectors in {elapsed:.1f}s")


if __name__ == "__main__":
    asyncio.run(rebuild())
