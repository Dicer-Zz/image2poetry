"""应用配置模块"""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings

# 项目根目录（config.py 向上 4 级：core → app → backend → image2poetry）
_PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """应用全局配置"""

    # 基础配置
    app_name: str = "Image2Poetry"
    app_version: str = "0.1.0"
    debug: bool = False

    # 服务配置
    host: str = "0.0.0.0"
    port: int = 8000

    # 路径配置（使用绝对路径，避免因工作目录不同导致的路径错误）
    base_dir: Path = _PROJECT_ROOT
    data_dir: Path = _PROJECT_ROOT / "data"
    models_dir: Path = _PROJECT_ROOT / "models"
    vector_data_dir: Path = _PROJECT_ROOT / "vector_data"

    # 数据库配置
    sqlite_db_path: str = str(_PROJECT_ROOT / "data" / "poems.db")

    # 模型配置
    embedding_model_path: str = str(_PROJECT_ROOT / "models" / "Qwen3-VL-Embedding-2B")
    reranker_model_path: str = str(_PROJECT_ROOT / "models" / "Qwen3-VL-Reranker-2B")
    embedding_dim: int = 1024  # MRL 降维后
    device: str = "mps"  # Apple Silicon GPU
    torch_dtype: str = "bfloat16"

    # 向量数据库配置
    vector_db_type: Literal["faiss", "qdrant", "milvus", "chroma"] = "faiss"
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    chroma_persist_dir: str = str(_PROJECT_ROOT / "vector_data" / "chroma")
    milvus_db_path: str = str(_PROJECT_ROOT / "vector_data" / "milvus.db")
    faiss_index_path: str = str(_PROJECT_ROOT / "vector_data" / "faiss_index")

    # 检索配置
    search_top_k_coarse: int = 100  # 粗排 top-K
    search_top_k_fine: int = 10  # 精排 top-N (默认返回数量)
    reranker_enabled: bool = True

    # CORS
    cors_origins: list[str] = ["http://localhost:3000"]

    model_config = {"env_prefix": "I2P_", "env_file": ".env", "extra": "ignore"}


settings = Settings()
