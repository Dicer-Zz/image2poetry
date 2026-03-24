"""微调数据集生产 SOP - 训练数据生成脚本

生成流程:
1. 从语料库筛选候选诗句
2. 使用 LLM 为每首诗生成语义描述
3. 基于描述从图库检索/生成匹配图片
4. 构建正样本对 + 难负样本
5. 数据格式化为训练格式
"""

from __future__ import annotations

import json
import logging
import random
from pathlib import Path

logger = logging.getLogger(__name__)


# ─── Step 1: 候选诗句筛选 ──────────────────────────────────────────

def select_candidates(
    corpus_path: str,
    output_path: str,
    max_poems: int = 10000,
    min_content_len: int = 10,
    seed: int = 42,
) -> list[dict]:
    """从语料库中筛选适合作为训练数据的候选诗句

    筛选策略:
    - 内容长度适中 (不太短也不太长)
    - 覆盖各类别 (国家、朝代、形式)
    - 优先选择经典、意境丰富的作品

    Args:
        corpus_path: 清洗后的语料库 JSONL 路径
        output_path: 输出候选诗句 JSONL 路径
        max_poems: 最大候选数量
        min_content_len: 最小内容长度
    """
    random.seed(seed)

    # 加载语料库
    poems = []
    with open(corpus_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                poems.append(json.loads(line))

    logger.info(f"Loaded {len(poems)} poems from corpus")

    # 过滤
    filtered = [
        p for p in poems
        if len(p.get("content", "")) >= min_content_len
        and len(p.get("content", "")) <= 2000  # 不要太长的作品
    ]
    logger.info(f"After length filter: {len(filtered)}")

    # 按 (country, form) 分层采样，确保类别覆盖
    by_category: dict[str, list[dict]] = {}
    for p in filtered:
        key = f"{p.get('country', '')}|{p.get('form', '')}"
        by_category.setdefault(key, []).append(p)

    # 均匀采样
    candidates = []
    per_category = max(1, max_poems // len(by_category)) if by_category else max_poems

    for category, cat_poems in by_category.items():
        sample_size = min(per_category, len(cat_poems))
        sampled = random.sample(cat_poems, sample_size)
        candidates.extend(sampled)

    # 如果不够，从剩余中补充
    if len(candidates) < max_poems:
        remaining = [p for p in filtered if p not in candidates]
        extra = random.sample(remaining, min(max_poems - len(candidates), len(remaining)))
        candidates.extend(extra)

    candidates = candidates[:max_poems]
    random.shuffle(candidates)

    # 保存
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        for poem in candidates:
            f.write(json.dumps(poem, ensure_ascii=False) + "\n")

    logger.info(f"Selected {len(candidates)} candidates -> {output_path}")
    return candidates


# ─── Step 2: 语义描述生成 ──────────────────────────────────────────

DESCRIPTION_PROMPT_TEMPLATE = """你是一位精通诗词鉴赏的文学评论家。请为以下诗词生成 {num_descriptions} 条自然语言描述。

诗词信息:
- 标题: {title}
- 作者: {author}
- 朝代/时代: {dynasty_or_era}
- 原文:
{content}

要求:
1. 每条描述从不同角度切入: 意境/场景/情感/季节/自然景物/人物活动
2. 使用通俗易懂的现代中文描述
3. 描述应该像用户可能输入的搜索文字
4. 每条描述 20-50 字
5. 返回 JSON 数组格式: ["描述1", "描述2", ...]

请直接返回 JSON 数组:"""


def generate_description_prompts(
    candidates_path: str,
    output_path: str,
    num_descriptions: int = 5,
) -> None:
    """为候选诗句生成 LLM 描述生成的 prompt

    生成的 prompt 文件可以用任意 LLM API 批量处理。
    每行格式: {"poem_id": ..., "prompt": ..., "poem": ...}
    """
    prompts = []
    with open(candidates_path, encoding="utf-8") as f:
        for line in f:
            poem = json.loads(line.strip())
            prompt = DESCRIPTION_PROMPT_TEMPLATE.format(
                num_descriptions=num_descriptions,
                title=poem["title"],
                author=poem["author"],
                dynasty_or_era=poem.get("dynasty_or_era", ""),
                content=poem["content"],
            )
            prompts.append({
                "poem_id": poem["id"],
                "prompt": prompt,
                "poem": poem,
            })

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        for item in prompts:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    logger.info(f"Generated {len(prompts)} description prompts -> {output_path}")


# ─── Step 3: 图片检索 Prompt ─────────────────────────────────────

IMAGE_SEARCH_PROMPT_TEMPLATE = """根据以下诗词描述，生成一个适合在 Unsplash 上搜索图片的英文关键词查询。

描述: {description}

要求:
- 返回 2-5 个英文关键词，用空格分隔
- 关键词应描述具体的视觉场景
- 不要包含抽象概念

英文搜索关键词:"""


def generate_image_search_prompts(
    descriptions_path: str,
    output_path: str,
) -> None:
    """基于诗句描述生成图片搜索关键词的 prompt"""
    prompts = []
    with open(descriptions_path, encoding="utf-8") as f:
        for line in f:
            item = json.loads(line.strip())
            descriptions = item.get("descriptions", [])
            for i, desc in enumerate(descriptions):
                prompt = IMAGE_SEARCH_PROMPT_TEMPLATE.format(description=desc)
                prompts.append({
                    "poem_id": item["poem_id"],
                    "description_idx": i,
                    "description": desc,
                    "prompt": prompt,
                })

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        for item in prompts:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    logger.info(f"Generated {len(prompts)} image search prompts -> {output_path}")


# ─── Step 4: 训练数据构建 ──────────────────────────────────────────

def build_training_pairs(
    candidates_path: str,
    descriptions_path: str,
    images_mapping_path: str | None,
    output_path: str,
    num_negatives: int = 3,
    seed: int = 42,
) -> dict:
    """构建训练正样本对 + 难负样本

    Args:
        candidates_path: 候选诗句 JSONL
        descriptions_path: 诗句描述 JSONL (含 descriptions 字段)
        images_mapping_path: 图片映射 JSONL (poem_id -> image_paths)，可选
        output_path: 输出训练数据 JSONL
        num_negatives: 每条正样本对应的负样本数

    Returns:
        统计信息
    """
    random.seed(seed)

    # 加载数据
    poems = {}
    with open(candidates_path, encoding="utf-8") as f:
        for line in f:
            poem = json.loads(line.strip())
            poems[poem["id"]] = poem

    descriptions = {}
    if Path(descriptions_path).exists():
        with open(descriptions_path, encoding="utf-8") as f:
            for line in f:
                item = json.loads(line.strip())
                descriptions[item["poem_id"]] = item.get("descriptions", [])

    images = {}
    if images_mapping_path and Path(images_mapping_path).exists():
        with open(images_mapping_path, encoding="utf-8") as f:
            for line in f:
                item = json.loads(line.strip())
                images[item["poem_id"]] = item.get("image_paths", [])

    # 构建训练数据
    all_poem_ids = list(poems.keys())
    training_pairs = []
    stats = {"text_positive": 0, "image_positive": 0, "negatives": 0}

    for poem_id, poem in poems.items():
        poem_content = poem["content"]

        # 文本-诗句正样本对
        descs = descriptions.get(poem_id, [])
        for desc in descs:
            training_pairs.append({
                "type": "text-poem",
                "query": {"text": desc},
                "positive": {"text": poem_content},
                "poem_id": poem_id,
                "label": 1,
            })
            stats["text_positive"] += 1

            # 难负样本: 随机选择其他诗句
            neg_ids = random.sample(
                [pid for pid in all_poem_ids if pid != poem_id],
                min(num_negatives, len(all_poem_ids) - 1),
            )
            for neg_id in neg_ids:
                training_pairs.append({
                    "type": "text-poem",
                    "query": {"text": desc},
                    "negative": {"text": poems[neg_id]["content"]},
                    "poem_id": poem_id,
                    "neg_poem_id": neg_id,
                    "label": 0,
                })
                stats["negatives"] += 1

        # 图片-诗句正样本对
        img_paths = images.get(poem_id, [])
        for img_path in img_paths:
            training_pairs.append({
                "type": "image-poem",
                "query": {"image": img_path},
                "positive": {"text": poem_content},
                "poem_id": poem_id,
                "label": 1,
            })
            stats["image_positive"] += 1

    # 保存
    random.shuffle(training_pairs)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        for pair in training_pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")

    logger.info(f"Built {len(training_pairs)} training pairs -> {output_path}")
    logger.info(f"Stats: {stats}")
    return stats


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) < 2:
        print("Usage:")
        print("  python -m fine_tuning.data_generation.generate_data select <corpus> <output> [max_poems]")
        print("  python -m fine_tuning.data_generation.generate_data prompts <candidates> <output>")
        print("  python -m fine_tuning.data_generation.generate_data build <candidates> <descriptions> <output>")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "select":
        select_candidates(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 10000)
    elif cmd == "prompts":
        generate_description_prompts(sys.argv[2], sys.argv[3])
    elif cmd == "build":
        build_training_pairs(sys.argv[2], sys.argv[3], None, sys.argv[4])
