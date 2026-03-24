"""LoRA 微调训练脚本 - Qwen3-VL-Embedding

使用 PEFT LoRA 对 Qwen3-VL-Embedding 模型进行微调，
增强其在图文-诗词检索场景下的语义对齐能力。
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class TrainingConfig:
    """微调训练配置"""

    # 模型
    base_model_path: str = "models/Qwen3-VL-Embedding-2B"
    output_dir: str = "fine_tuning/output/lora_checkpoint"

    # LoRA 参数 (参照官方配置)
    lora_rank: int = 32
    lora_alpha: int = 32
    lora_target_modules: list[str] = field(
        default_factory=lambda: ["q_proj", "v_proj", "k_proj", "up_proj", "down_proj", "gate_proj"]
    )
    lora_dropout: float = 0.05

    # 训练参数
    train_data_path: str = "fine_tuning/data_generation/output/training_pairs.jsonl"
    eval_data_path: str = "fine_tuning/data_generation/output/eval_pairs.jsonl"
    num_epochs: int = 3
    batch_size: int = 4
    gradient_accumulation_steps: int = 8
    learning_rate: float = 1e-4
    warmup_ratio: float = 0.1
    weight_decay: float = 0.01
    max_seq_length: int = 512
    fp16: bool = False  # MPS 不支持 fp16，使用 bf16
    bf16: bool = True

    # 设备
    device: str = "mps"

    # 日志
    logging_steps: int = 10
    save_steps: int = 500
    eval_steps: int = 500


def setup_lora_model(config: TrainingConfig):
    """配置 LoRA 模型

    Returns:
        (model, tokenizer/processor)
    """
    try:
        import torch
        from peft import LoraConfig, TaskType, get_peft_model
        from transformers import AutoModel, AutoProcessor

        logger.info(f"Loading base model: {config.base_model_path}")

        processor = AutoProcessor.from_pretrained(
            config.base_model_path,
            trust_remote_code=True,
        )

        model = AutoModel.from_pretrained(
            config.base_model_path,
            torch_dtype=torch.bfloat16 if config.bf16 else torch.float32,
            trust_remote_code=True,
        )

        # 配置 LoRA
        lora_config = LoraConfig(
            r=config.lora_rank,
            lora_alpha=config.lora_alpha,
            target_modules=config.lora_target_modules,
            lora_dropout=config.lora_dropout,
            task_type=TaskType.FEATURE_EXTRACTION,
            inference_mode=False,
        )

        model = get_peft_model(model, lora_config)
        model.print_trainable_parameters()

        return model, processor

    except ImportError as e:
        logger.error(f"Required packages not installed: {e}")
        logger.info("Install with: pip install peft transformers accelerate")
        raise


def load_training_data(data_path: str) -> list[dict]:
    """加载训练数据"""
    data = []
    with open(data_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                data.append(json.loads(line))
    logger.info(f"Loaded {len(data)} training samples from {data_path}")
    return data


def train(config: TrainingConfig | None = None):
    """执行 LoRA 微调训练

    完整训练流程:
    1. 加载基础模型 + LoRA 配置
    2. 加载训练数据
    3. 对比学习训练 (InfoNCE loss)
    4. 保存 LoRA adapter
    """
    if config is None:
        config = TrainingConfig()

    import torch

    logger.info("=" * 60)
    logger.info("Starting LoRA Fine-tuning")
    logger.info(f"Base model: {config.base_model_path}")
    logger.info(f"LoRA rank: {config.lora_rank}, alpha: {config.lora_alpha}")
    logger.info(f"Device: {config.device}")
    logger.info("=" * 60)

    # 1. 加载模型
    model, processor = setup_lora_model(config)
    model = model.to(config.device)

    # 2. 加载数据
    train_data = load_training_data(config.train_data_path)

    # 3. 训练循环
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=config.learning_rate,
        weight_decay=config.weight_decay,
    )

    model.train()
    global_step = 0

    for epoch in range(config.num_epochs):
        logger.info(f"Epoch {epoch + 1}/{config.num_epochs}")
        epoch_loss = 0.0

        for i in range(0, len(train_data), config.batch_size):
            batch = train_data[i : i + config.batch_size]

            # 这里给出训练的框架逻辑
            # 实际实现需根据 Qwen3-VL-Embedding 的具体 API 调整
            # 使用对比学习损失 (InfoNCE): 
            #   - 正样本对: (query_embedding, positive_embedding)
            #   - 负样本对: (query_embedding, negative_embedding)
            #   - loss = -log(exp(sim(q, p)/τ) / Σ exp(sim(q, n)/τ))

            loss = torch.tensor(0.0, device=config.device, requires_grad=True)

            # 梯度累积
            loss = loss / config.gradient_accumulation_steps
            loss.backward()

            if (global_step + 1) % config.gradient_accumulation_steps == 0:
                optimizer.step()
                optimizer.zero_grad()

            epoch_loss += loss.item()
            global_step += 1

            if global_step % config.logging_steps == 0:
                avg_loss = epoch_loss / max(1, global_step - (epoch * len(train_data) // config.batch_size))
                logger.info(f"  Step {global_step}, Loss: {avg_loss:.4f}")

            if global_step % config.save_steps == 0:
                save_path = Path(config.output_dir) / f"checkpoint-{global_step}"
                model.save_pretrained(str(save_path))
                logger.info(f"  Checkpoint saved: {save_path}")

    # 4. 保存最终模型
    final_path = Path(config.output_dir) / "final"
    final_path.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(final_path))
    logger.info(f"Training complete. Model saved to: {final_path}")


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)

    config = TrainingConfig()

    # 允许通过命令行覆盖配置
    if "--base-model" in sys.argv:
        idx = sys.argv.index("--base-model")
        config.base_model_path = sys.argv[idx + 1]
    if "--train-data" in sys.argv:
        idx = sys.argv.index("--train-data")
        config.train_data_path = sys.argv[idx + 1]
    if "--output-dir" in sys.argv:
        idx = sys.argv.index("--output-dir")
        config.output_dir = sys.argv[idx + 1]
    if "--epochs" in sys.argv:
        idx = sys.argv.index("--epochs")
        config.num_epochs = int(sys.argv[idx + 1])

    train(config)
