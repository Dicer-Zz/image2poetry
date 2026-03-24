"""诗词语料采集器 - 中国古诗词 (chinese-poetry GitHub)"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

# chinese-poetry 仓库中的实际目录结构
# 全唐诗/ → poet.tang.*.json, poet.song.*.json
# 宋词/    → ci.song.*.json
# 诗经/    → shijing.json
# 楚辞/    → chuci.json
QUANTANGSHI_DIR = "全唐诗"
SONG_CI_DIR = "宋词"
SHIJING_DIR = "诗经"
CHUCI_DIR = "楚辞"

# 朝代 -> 诗歌形式映射
DYNASTY_FORM_MAP = {
    "tang_shi": ("唐", "诗"),
    "song_shi": ("宋", "诗"),
    "song_ci": ("宋", "词"),
    "shijing": ("先秦", "诗"),
    "chuci": ("先秦", "赋"),
}


def collect_chinese_poetry(repo_path: str, output_path: str, max_per_category: int = 5000) -> list[dict]:
    """从 chinese-poetry 仓库采集诗词

    Args:
        repo_path: chinese-poetry 仓库本地路径
        output_path: 输出 JSONL 文件路径
        max_per_category: 每类最多采集数量（防止数据量过大）

    Returns:
        标准格式的诗词列表
    """
    repo = Path(repo_path)
    if not repo.exists():
        logger.error(f"Repository not found: {repo_path}")
        logger.info("Please clone: git clone https://github.com/chinese-poetry/chinese-poetry.git")
        return []

    all_poems = []

    # 1. 唐诗
    logger.info("Collecting Tang poetry...")
    tang_poems = _collect_tang_song_poems(repo, "tang", "唐", "诗", max_per_category)
    all_poems.extend(tang_poems)
    logger.info(f"  Collected {len(tang_poems)} Tang poems")

    # 2. 宋诗
    logger.info("Collecting Song poetry...")
    song_poems = _collect_tang_song_poems(repo, "song", "宋", "诗", max_per_category)
    all_poems.extend(song_poems)
    logger.info(f"  Collected {len(song_poems)} Song poems")

    # 3. 宋词
    logger.info("Collecting Song ci...")
    song_ci = _collect_song_ci(repo, max_per_category)
    all_poems.extend(song_ci)
    logger.info(f"  Collected {len(song_ci)} Song ci")

    # 4. 诗经
    logger.info("Collecting Shijing...")
    shijing = _collect_shijing(repo)
    all_poems.extend(shijing)
    logger.info(f"  Collected {len(shijing)} Shijing poems")

    # 5. 楚辞
    logger.info("Collecting Chuci...")
    chuci = _collect_chuci(repo)
    all_poems.extend(chuci)
    logger.info(f"  Collected {len(chuci)} Chuci poems")

    # 保存为 JSONL
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        for poem in all_poems:
            f.write(json.dumps(poem, ensure_ascii=False) + "\n")

    logger.info(f"Total: {len(all_poems)} poems saved to {output_path}")
    return all_poems


def _collect_tang_song_poems(repo: Path, dynasty_key: str, dynasty: str, form: str, max_count: int = 5000) -> list[dict]:
    """采集唐诗/宋诗（全唐诗/目录下）"""
    poems = []
    json_dir = repo / QUANTANGSHI_DIR
    if not json_dir.exists():
        logger.warning(f"Directory not found: {json_dir}")
        return []

    pattern = f"poet.{dynasty_key}."
    for json_file in sorted(json_dir.glob(f"{pattern}*.json")):
        if len(poems) >= max_count:
            break
        try:
            with open(json_file, encoding="utf-8") as f:
                data = json.load(f)
            for item in data:
                if len(poems) >= max_count:
                    break
                title = item.get("title", "").strip()
                author = item.get("author", "").strip()
                paragraphs = item.get("paragraphs", [])
                content = "\n".join(paragraphs)

                if not title or not content:
                    continue

                sub_form = _classify_poem_form(content)

                poems.append(_make_standard_poem(
                    title=title,
                    author=author,
                    content=content,
                    dynasty_or_era=dynasty,
                    country="中国",
                    language="zh",
                    form=sub_form or form,
                    source="chinese-poetry",
                    source_url="https://github.com/chinese-poetry/chinese-poetry",
                ))
        except Exception as e:
            logger.warning(f"Error parsing {json_file}: {e}")

    return poems


def _collect_song_ci(repo: Path, max_count: int = 5000) -> list[dict]:
    """采集宋词（宋词/目录下）"""
    poems = []
    ci_dir = repo / SONG_CI_DIR
    if not ci_dir.exists():
        logger.warning(f"Directory not found: {ci_dir}")
        return []

    for json_file in sorted(ci_dir.glob("ci.song.*.json")):
        if len(poems) >= max_count:
            break
        try:
            with open(json_file, encoding="utf-8") as f:
                data = json.load(f)
            for item in data:
                if len(poems) >= max_count:
                    break
                title = item.get("rhythmic", "").strip()
                author = item.get("author", "").strip()
                paragraphs = item.get("paragraphs", [])
                content = "\n".join(paragraphs)

                if not title or not content:
                    continue

                poems.append(_make_standard_poem(
                    title=title,
                    author=author,
                    content=content,
                    dynasty_or_era="宋",
                    country="中国",
                    language="zh",
                    form="词",
                    source="chinese-poetry",
                    source_url="https://github.com/chinese-poetry/chinese-poetry",
                ))
        except Exception as e:
            logger.warning(f"Error parsing {json_file}: {e}")

    return poems


def _collect_shijing(repo: Path) -> list[dict]:
    """采集诗经（诗经/shijing.json）"""
    poems = []
    shijing_file = repo / SHIJING_DIR / "shijing.json"

    if not shijing_file.exists():
        logger.warning(f"Shijing file not found: {shijing_file}")
        return []

    try:
        with open(shijing_file, encoding="utf-8") as f:
            data = json.load(f)
        for item in data:
            title = item.get("title", "").strip()
            section = item.get("section", "")
            chapter = item.get("chapter", "")
            content_list = item.get("content", [])
            content = "\n".join(content_list)

            if not title or not content:
                continue

            poems.append(_make_standard_poem(
                title=f"{section}·{chapter}·{title}" if section else title,
                author="佚名",
                content=content,
                dynasty_or_era="先秦",
                country="中国",
                language="zh",
                form="诗",
                source="chinese-poetry",
                source_url="https://github.com/chinese-poetry/chinese-poetry",
            ))
    except Exception as e:
        logger.warning(f"Error parsing Shijing: {e}")

    return poems


def _collect_chuci(repo: Path) -> list[dict]:
    """采集楚辞（楚辞/chuci.json）"""
    poems = []
    chuci_file = repo / CHUCI_DIR / "chuci.json"

    if not chuci_file.exists():
        logger.warning(f"Chuci file not found: {chuci_file}")
        return []

    try:
        with open(chuci_file, encoding="utf-8") as f:
            data = json.load(f)
        for item in data:
            title = item.get("title", "").strip()
            author = item.get("author", "").strip() or "屈原"
            section = item.get("section", "")
            content_list = item.get("content", [])
            content = "\n".join(content_list)

            if not title or not content:
                continue

            poems.append(_make_standard_poem(
                title=f"{section}·{title}" if section else title,
                author=author,
                content=content,
                dynasty_or_era="先秦",
                country="中国",
                language="zh",
                form="赋",
                source="chinese-poetry",
                source_url="https://github.com/chinese-poetry/chinese-poetry",
            ))
    except Exception as e:
        logger.warning(f"Error parsing Chuci: {e}")

    return poems


def _classify_poem_form(content: str) -> str | None:
    """根据内容分析诗歌细分形式"""
    lines = [l.strip() for l in content.split("\n") if l.strip()]
    if not lines:
        return None

    # 统计每行字数 (去除标点)
    import re
    clean_lines = [re.sub(r"[，。！？、；：""''（）《》]", "", l) for l in lines]
    char_counts = [len(l) for l in clean_lines if l]

    if not char_counts:
        return None

    avg_chars = sum(char_counts) / len(char_counts)
    num_lines = len(lines)

    if num_lines == 4:
        if avg_chars <= 5.5:
            return "五言绝句"
        elif avg_chars <= 7.5:
            return "七言绝句"
    elif num_lines == 8:
        if avg_chars <= 5.5:
            return "五言律诗"
        elif avg_chars <= 7.5:
            return "七言律诗"
    elif num_lines > 8:
        return "古体诗"

    return None


def _make_standard_poem(**kwargs) -> dict:
    """构造标准格式诗词记录"""
    return {
        "id": str(uuid.uuid4()),
        "title": kwargs["title"],
        "author": kwargs["author"],
        "content": kwargs["content"],
        "dynasty_or_era": kwargs["dynasty_or_era"],
        "country": kwargs["country"],
        "language": kwargs["language"],
        "form": kwargs["form"],
        "tags": kwargs.get("tags", []),
        "translation_zh": kwargs.get("translation_zh"),
        "source": kwargs["source"],
        "source_url": kwargs.get("source_url"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)

    if len(sys.argv) < 2:
        print("Usage: python -m data_pipeline.collectors.chinese_poetry <repo_path> [output_path]")
        print("  repo_path: Path to cloned chinese-poetry repository")
        print("  output_path: Output JSONL file (default: data_pipeline/output/chinese_poetry.jsonl)")
        sys.exit(1)

    repo_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "data_pipeline/output/chinese_poetry.jsonl"
    collect_chinese_poetry(repo_path, output_path)
