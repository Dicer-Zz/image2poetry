"""诗词语料采集器 - 英语诗歌 (PoetryDB API)"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

POETRYDB_BASE_URL = "https://poetrydb.org"


async def collect_english_poetry(output_path: str, max_poems: int = 5000) -> list[dict]:
    """从 PoetryDB 采集英语诗歌

    Args:
        output_path: 输出 JSONL 文件路径
        max_poems: 最大采集数量

    Returns:
        标准格式诗词列表
    """
    all_poems = []

    async with httpx.AsyncClient(timeout=30.0) as client:
        # 获取所有作者
        logger.info("Fetching author list from PoetryDB...")
        resp = await client.get(f"{POETRYDB_BASE_URL}/author")
        if resp.status_code != 200:
            logger.error(f"Failed to fetch authors: {resp.status_code}")
            return []

        authors_data = resp.json()
        authors = authors_data.get("authors", [])
        logger.info(f"Found {len(authors)} authors")

        for author in authors:
            if len(all_poems) >= max_poems:
                break

            try:
                resp = await client.get(f"{POETRYDB_BASE_URL}/author/{author}")
                if resp.status_code != 200:
                    continue

                poems_data = resp.json()
                if isinstance(poems_data, dict) and "status" in poems_data:
                    continue

                for poem in poems_data:
                    if len(all_poems) >= max_poems:
                        break

                    title = poem.get("title", "").strip()
                    lines = poem.get("lines", [])
                    content = "\n".join(lines)
                    line_count = poem.get("linecount", "0")

                    if not title or not content:
                        continue

                    # 判断国家 (粗略)
                    country = _guess_country(author)
                    era = _guess_era(author)
                    form = _classify_english_form(lines, int(line_count) if line_count else 0)

                    all_poems.append({
                        "id": str(uuid.uuid4()),
                        "title": title,
                        "author": author,
                        "content": content,
                        "dynasty_or_era": era,
                        "country": country,
                        "language": "en",
                        "form": form,
                        "tags": [],
                        "translation_zh": None,
                        "source": "PoetryDB",
                        "source_url": f"https://poetrydb.org/author,title/{author};{title}",
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    })

                logger.info(f"  {author}: +{len(poems_data)} poems (total: {len(all_poems)})")
            except Exception as e:
                logger.warning(f"Error fetching poems by {author}: {e}")

    # 保存
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        for poem in all_poems:
            f.write(json.dumps(poem, ensure_ascii=False) + "\n")

    logger.info(f"Total: {len(all_poems)} English poems saved to {output_path}")
    return all_poems


# 知名诗人国家映射
_POET_COUNTRY_MAP = {
    "Shakespeare": "英国", "William Shakespeare": "英国",
    "John Keats": "英国", "Percy Bysshe Shelley": "英国",
    "William Wordsworth": "英国", "Lord Byron": "英国",
    "William Blake": "英国", "John Milton": "英国",
    "Alfred Lord Tennyson": "英国", "Robert Browning": "英国",
    "Emily Dickinson": "美国", "Walt Whitman": "美国",
    "Robert Frost": "美国", "Edgar Allan Poe": "美国",
    "Langston Hughes": "美国", "Sylvia Plath": "美国",
    "T. S. Eliot": "美国", "E. E. Cummings": "美国",
}

_POET_ERA_MAP = {
    "Shakespeare": "文艺复兴", "William Shakespeare": "文艺复兴",
    "John Milton": "文艺复兴",
    "William Blake": "浪漫主义", "William Wordsworth": "浪漫主义",
    "John Keats": "浪漫主义", "Percy Bysshe Shelley": "浪漫主义",
    "Lord Byron": "浪漫主义",
    "Alfred Lord Tennyson": "维多利亚", "Robert Browning": "维多利亚",
    "Emily Dickinson": "现代", "Walt Whitman": "现代",
    "Robert Frost": "现代", "T. S. Eliot": "现代",
    "Langston Hughes": "现代", "Sylvia Plath": "当代",
}


def _guess_country(author: str) -> str:
    return _POET_COUNTRY_MAP.get(author, "英国")  # 默认英国


def _guess_era(author: str) -> str:
    return _POET_ERA_MAP.get(author, "现代")


def _classify_english_form(lines: list[str], line_count: int) -> str:
    if line_count == 14:
        return "Sonnet"
    elif line_count == 3:
        return "Haiku"
    elif line_count <= 4:
        return "Epigram"
    else:
        return "Free Verse"


if __name__ == "__main__":
    import asyncio
    import sys

    logging.basicConfig(level=logging.INFO)
    output = sys.argv[1] if len(sys.argv) > 1 else "data_pipeline/output/english_poetry.jsonl"
    asyncio.run(collect_english_poetry(output))
