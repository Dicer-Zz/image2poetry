"""数据处理 Pipeline - 清洗、去重、标准化、校验"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

REQUIRED_FIELDS = ["id", "title", "author", "content", "dynasty_or_era", "country", "language", "form", "source"]


def run_pipeline(input_paths: list[str], output_path: str) -> dict:
    """执行完整数据处理 Pipeline

    Args:
        input_paths: 输入 JSONL 文件路径列表
        output_path: 输出清洗后的 JSONL 文件路径

    Returns:
        处理统计信息
    """
    stats = {
        "total_input": 0,
        "after_parse": 0,
        "after_clean": 0,
        "after_dedup": 0,
        "after_validate": 0,
        "errors": [],
    }

    # Step 1: 加载所有数据
    all_poems = []
    for path in input_paths:
        poems = _load_jsonl(path)
        stats["total_input"] += len(poems)
        all_poems.extend(poems)
        logger.info(f"Loaded {len(poems)} records from {path}")

    stats["after_parse"] = len(all_poems)

    # Step 2: 清洗
    all_poems = [p for p in all_poems if _clean_poem(p)]
    stats["after_clean"] = len(all_poems)
    logger.info(f"After cleaning: {len(all_poems)}")

    # Step 3: 去重
    all_poems = _deduplicate(all_poems)
    stats["after_dedup"] = len(all_poems)
    logger.info(f"After deduplication: {len(all_poems)}")

    # Step 4: 校验必填字段
    valid_poems = []
    for poem in all_poems:
        ok, err = _validate_poem(poem)
        if ok:
            valid_poems.append(poem)
        else:
            stats["errors"].append({"id": poem.get("id", "?"), "error": err})

    stats["after_validate"] = len(valid_poems)
    logger.info(f"After validation: {len(valid_poems)}")

    # Step 5: 保存
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        for poem in valid_poems:
            f.write(json.dumps(poem, ensure_ascii=False) + "\n")

    logger.info(f"Pipeline complete. Output: {output_path}")
    logger.info(f"Stats: {json.dumps({k: v for k, v in stats.items() if k != 'errors'})}")

    return stats


def _load_jsonl(path: str) -> list[dict]:
    """加载 JSONL 文件"""
    poems = []
    with open(path, encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                poems.append(json.loads(line))
            except json.JSONDecodeError as e:
                logger.warning(f"JSON parse error at {path}:{line_num}: {e}")
    return poems


def _clean_poem(poem: dict) -> bool:
    """清洗单条诗词记录

    Returns:
        True if poem is valid and should be kept
    """
    # 去除空白
    for key in ["title", "author", "content"]:
        if key in poem and isinstance(poem[key], str):
            poem[key] = poem[key].strip()

    content = poem.get("content", "")

    # 过滤空内容
    if not content or len(content) < 4:
        return False

    # 过滤乱码 (包含大量非预期字符)
    non_printable = sum(1 for c in content if ord(c) < 32 and c not in "\n\r\t")
    if non_printable > len(content) * 0.1:
        return False

    # 清理多余空行
    lines = content.split("\n")
    clean_lines = [l.strip() for l in lines if l.strip()]
    poem["content"] = "\n".join(clean_lines)

    # 标题清理
    title = poem.get("title", "")
    title = re.sub(r"\s+", " ", title).strip()
    poem["title"] = title

    return True


def _deduplicate(poems: list[dict]) -> list[dict]:
    """基于 (title + author + content) 哈希去重"""
    seen = set()
    unique = []

    for poem in poems:
        key = f"{poem.get('title', '')}|{poem.get('author', '')}|{poem.get('content', '')}"
        hash_val = hashlib.sha256(key.encode("utf-8")).hexdigest()

        if hash_val not in seen:
            seen.add(hash_val)
            poem["content_hash"] = hash_val
            unique.append(poem)

    removed = len(poems) - len(unique)
    if removed > 0:
        logger.info(f"Removed {removed} duplicates")

    return unique


def _validate_poem(poem: dict) -> tuple[bool, str]:
    """校验必填字段"""
    for field in REQUIRED_FIELDS:
        value = poem.get(field)
        if not value or (isinstance(value, str) and not value.strip()):
            return False, f"Missing or empty required field: {field}"

    # 校验语言代码
    valid_languages = {"zh", "en", "fr", "ja", "de", "es", "it", "ru", "ko"}
    if poem.get("language") not in valid_languages:
        return False, f"Invalid language code: {poem.get('language')}"

    return True, ""


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) < 3:
        print("Usage: python -m data_pipeline.processors.pipeline <output_path> <input1.jsonl> [input2.jsonl ...]")
        sys.exit(1)

    output_path = sys.argv[1]
    input_paths = sys.argv[2:]
    run_pipeline(input_paths, output_path)
