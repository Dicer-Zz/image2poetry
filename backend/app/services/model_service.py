"""模型服务层 - Qwen3-VL-Embedding & Reranker 封装"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


class BaseEmbeddingModel(ABC):
    """Embedding 模型抽象接口"""

    @abstractmethod
    async def initialize(self) -> None:
        """加载模型"""
        ...

    @abstractmethod
    async def encode_text(self, text: str, instruction: str = "") -> np.ndarray:
        """文本编码为向量"""
        ...

    @abstractmethod
    async def encode_image(self, image: Image.Image, instruction: str = "") -> np.ndarray:
        """图片编码为向量"""
        ...

    @abstractmethod
    async def encode_mixed(
        self, text: str, image: Image.Image, instruction: str = ""
    ) -> np.ndarray:
        """混合模态编码为向量"""
        ...


class BaseRerankerModel(ABC):
    """Reranker 模型抽象接口"""

    @abstractmethod
    async def initialize(self) -> None:
        """加载模型"""
        ...

    @abstractmethod
    async def rerank(
        self,
        query: dict,
        documents: list[dict],
        instruction: str = "",
    ) -> list[float]:
        """对候选文档进行重排序

        Args:
            query: 查询输入 {"text": ..., "image": ...}
            documents: 候选文档列表 [{"text": ...}, ...]
            instruction: 任务指令

        Returns:
            每个文档的相关性分数列表
        """
        ...


def _patch_transformers_compat():
    """修补 transformers>=5.x 移除的符号，确保官方脚本可正常导入"""
    import importlib
    mod = importlib.import_module("transformers.utils.generic")
    if not hasattr(mod, "check_model_inputs"):
        mod.check_model_inputs = None


class Qwen3VLEmbedder(BaseEmbeddingModel):
    """Qwen3-VL-Embedding 模型封装

    使用模型仓库中的官方 scripts/qwen3_vl_embedding.py 加载和推理。
    """

    def __init__(self, model_path: str, device: str = "mps", dim: int = 1024):
        self.model_path = model_path
        self.device = device
        self.dim = dim
        self.model = None
        self._official_embedder = None

    async def initialize(self) -> None:
        try:
            import torch
            import sys as _sys

            _patch_transformers_compat()

            # 将官方脚本目录加入 sys.path
            scripts_dir = str(Path(self.model_path) / "scripts")
            if scripts_dir not in _sys.path:
                _sys.path.insert(0, scripts_dir)

            from qwen3_vl_embedding import Qwen3VLEmbedder as _OfficialEmbedder

            logger.info(f"Loading Qwen3-VL-Embedding from {self.model_path}")
            self._official_embedder = _OfficialEmbedder(
                model_name_or_path=self.model_path,
                torch_dtype=torch.float16,
                max_length=512,                   # 古诗/查询很短，远小于默认 8192
                attn_implementation="sdpa",        # SDPA 加速 attention
            )

            # 将模型移到目标设备（官方脚本默认 cuda/cpu）
            if self.device == "mps" and torch.backends.mps.is_available():
                self._official_embedder.model = self._official_embedder.model.to("mps")
                logger.info("Moved embedding model to MPS")
            elif self.device == "cuda" and torch.cuda.is_available():
                self._official_embedder.model = self._official_embedder.model.to("cuda")

            self.model = self._official_embedder.model  # 标记模型已加载
            logger.info("Qwen3-VL-Embedding loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Qwen3-VL-Embedding: {e}")
            logger.warning("Falling back to mock embedding model")
            self.model = None
            self._official_embedder = None

    def _embed(self, inputs: list[dict]) -> np.ndarray:
        """调用官方 embedder.process 并做 MRL 截断"""
        import torch

        embeddings = self._official_embedder.process(inputs)  # 已归一化
        if isinstance(embeddings, torch.Tensor):
            embeddings = embeddings.cpu().float().numpy()
        # MRL: 截取至目标维度
        if embeddings.shape[-1] > self.dim:
            embeddings = embeddings[..., : self.dim]
            norm = np.linalg.norm(embeddings, axis=-1, keepdims=True)
            embeddings = embeddings / (norm + 1e-12)
        return embeddings

    async def encode_text(self, text: str, instruction: str = "") -> np.ndarray:
        if self.model is None:
            return self._mock_embedding(text)
        import asyncio
        inputs = [{"text": text}]
        if instruction:
            inputs[0]["instruction"] = instruction
        embeddings = await asyncio.to_thread(self._embed, inputs)
        return embeddings[0] if embeddings.ndim > 1 else embeddings

    async def encode_image(self, image: Image.Image, instruction: str = "") -> np.ndarray:
        if self.model is None:
            return self._mock_embedding("image_input")
        import asyncio
        inputs = [{"image": image}]
        if instruction:
            inputs[0]["instruction"] = instruction
        embeddings = await asyncio.to_thread(self._embed, inputs)
        return embeddings[0] if embeddings.ndim > 1 else embeddings

    async def encode_mixed(
        self, text: str, image: Image.Image, instruction: str = ""
    ) -> np.ndarray:
        if self.model is None:
            return self._mock_embedding(f"mixed_{text}")
        import asyncio
        inputs = [{"text": text, "image": image}]
        if instruction:
            inputs[0]["instruction"] = instruction
        embeddings = await asyncio.to_thread(self._embed, inputs)
        return embeddings[0] if embeddings.ndim > 1 else embeddings

    def _mock_embedding(self, text: str = "") -> np.ndarray:
        """生成 mock embedding（模型未加载时使用）"""
        seed = hash(text) % (2**31) if text else 42
        rng = np.random.default_rng(seed)
        vec = rng.standard_normal(self.dim).astype(np.float32)
        vec /= np.linalg.norm(vec)
        return vec


class SentenceTransformerEmbedder(BaseEmbeddingModel):
    """sentence-transformers 实现的嵌入模型

    不需要大模型，支持中英文多语言，可直接通过 pip 安装。
    在没有 Qwen3-VL 模型时作为有语义的替代方案。
    默认使用 gte-large-zh（1024维中文优先多语言模型）。
    """

    # gte-large-zh: 1024-dim, 支持中英文，原生 1024 维无需填充
    DEFAULT_MODEL = "thenlper/gte-large-zh"
    NATIVE_DIM = 1024

    def __init__(self, model_name: str = DEFAULT_MODEL, dim: int = 1024, device: str = "mps"):
        self.model_name = model_name
        self.dim = dim
        self.device = device
        self.model = None

    async def initialize(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer
            import torch

            # 优先使用 MPS（Apple Silicon），回落到 CPU
            if self.device == "mps" and not torch.backends.mps.is_available():
                self.device = "cpu"
            logger.info(f"Loading SentenceTransformer: {self.model_name} on {self.device}")
            try:
                self.model = SentenceTransformer(self.model_name, device=self.device, local_files_only=True)
            except Exception:
                logger.info(f"{self.model_name} not in local cache, downloading...")
                self.model = SentenceTransformer(self.model_name, device=self.device)
            logger.info(f"SentenceTransformer loaded successfully, dim={self.NATIVE_DIM}, device={self.device}")
        except Exception as e:
            logger.error(f"Failed to load SentenceTransformer: {e}")
            self.model = None

    def _encode(self, text: str) -> np.ndarray:
        """Encode text to vector and pad/truncate to target dim"""
        embedding = self.model.encode(
            text,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        embedding = embedding.astype(np.float32)
        if len(embedding) < self.dim:
            # 用零卡垫到目标维度，再归一化
            padded = np.zeros(self.dim, dtype=np.float32)
            padded[: len(embedding)] = embedding
            norm = np.linalg.norm(padded)
            return padded / (norm + 1e-12)
        return embedding[: self.dim]

    async def encode_text(self, text: str, instruction: str = "") -> np.ndarray:
        if self.model is None:
            return self._mock_embedding(text)
        full_text = f"{instruction}\n{text}" if instruction else text
        # 在线程池中执行阻塞的 encode，避免阻塞 asyncio 事件循环
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._encode, full_text)

    async def encode_image(self, image: Image.Image, instruction: str = "") -> np.ndarray:
        # sentence-transformers 无法直接处理图片，回落到 mock
        logger.warning("SentenceTransformerEmbedder does not support image input, using mock")
        return self._mock_embedding("image_placeholder")

    async def encode_mixed(
        self, text: str, image: Image.Image, instruction: str = ""
    ) -> np.ndarray:
        # 混合模态只用文本部分
        logger.warning("SentenceTransformerEmbedder: mixed mode falls back to text-only")
        return await self.encode_text(text, instruction)

    def _mock_embedding(self, text: str = "") -> np.ndarray:
        seed = hash(text) % (2**31) if text else 42
        rng = np.random.default_rng(seed)
        vec = rng.standard_normal(self.dim).astype(np.float32)
        vec /= np.linalg.norm(vec)
        return vec


class Qwen3VLReranker(BaseRerankerModel):
    """Qwen3-VL-Reranker 模型封装

    使用模型仓库中的官方 scripts/qwen3_vl_reranker.py 加载和推理。
    """

    def __init__(self, model_path: str, device: str = "mps"):
        self.model_path = model_path
        self.device = device
        self.model = None
        self._official_reranker = None

    async def initialize(self) -> None:
        try:
            import torch
            import sys as _sys

            # 将官方脚本目录加入 sys.path
            scripts_dir = str(Path(self.model_path) / "scripts")
            if scripts_dir not in _sys.path:
                _sys.path.insert(0, scripts_dir)

            from qwen3_vl_reranker import Qwen3VLReranker as _OfficialReranker

            logger.info(f"Loading Qwen3-VL-Reranker from {self.model_path}")
            self._official_reranker = _OfficialReranker(
                model_name_or_path=self.model_path,
                torch_dtype=torch.float16,
                max_length=512,                   # 短文本，减少 padding 开销
                attn_implementation="sdpa",        # SDPA 加速
            )

            # 将模型移到目标设备
            if self.device == "mps" and torch.backends.mps.is_available():
                self._official_reranker.model = self._official_reranker.model.to("mps")
                self._official_reranker.score_linear = self._official_reranker.score_linear.to("mps")
                logger.info("Moved reranker model to MPS")
            elif self.device == "cuda" and torch.cuda.is_available():
                self._official_reranker.model = self._official_reranker.model.to("cuda")
                self._official_reranker.score_linear = self._official_reranker.score_linear.to("cuda")

            self.model = self._official_reranker.model
            logger.info("Qwen3-VL-Reranker loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Qwen3-VL-Reranker: {e}")
            logger.warning("Falling back to mock reranker")
            self.model = None
            self._official_reranker = None

    def _rerank_sync(self, inputs: dict) -> list[float]:
        """Reranker 同步推理"""
        return self._official_reranker.process(inputs)

    async def rerank(
        self,
        query: dict,
        documents: list[dict],
        instruction: str = "",
    ) -> list[float]:
        if self.model is None:
            return self._mock_rerank(len(documents))

        import asyncio

        try:
            inputs = {
                "instruction": instruction or "为用户的输入检索最匹配的诗句。",
                "query": query,
                "documents": documents,
            }
            scores = await asyncio.to_thread(self._rerank_sync, inputs)
            return scores
        except Exception as e:
            logger.error(f"Reranker inference failed: {e}")
            return self._mock_rerank(len(documents))

    def _mock_rerank(self, n: int) -> list[float]:
        """生成 mock 重排序分数"""
        rng = np.random.default_rng(42)
        scores = rng.uniform(0.1, 0.9, size=n).tolist()
        return sorted(scores, reverse=True)
