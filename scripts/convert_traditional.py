#!/usr/bin/env python3
"""检测繁体中文诗词并转换为简体，保留原始繁体版本。

功能：
1. 用 OpenCC 检测数据库中所有中文诗词是否为繁体
2. 繁体诗词：content/title 转为简体，原文保存到 content_traditional/title_traditional
3. 标记 is_traditional = True
4. 简体诗词不做处理，is_traditional = False
"""

import sqlite3
import logging
import sys
from pathlib import Path

from opencc import OpenCC

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "poems.db"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# 繁→简 转换器
t2s = OpenCC("t2s")
# 简→繁 转换器（用于检测：如果简→繁后和原文不同，说明原文是简体；如果相同，可能是繁体）
s2t = OpenCC("s2t")


def is_traditional_chinese(text: str) -> bool:
    """检测文本是否包含繁体中文。

    原理：将文本繁→简转换，如果转换后与原文不同，说明含有繁体字。
    """
    if not text:
        return False
    simplified = t2s.convert(text)
    return simplified != text


def ensure_columns(conn: sqlite3.Connection) -> None:
    """确保数据库有所需的新字段。"""
    cursor = conn.cursor()
    # 获取现有字段名
    cursor.execute("PRAGMA table_info(poems)")
    existing_cols = {row[1] for row in cursor.fetchall()}

    new_columns = {
        "is_traditional": "BOOLEAN DEFAULT 0",
        "content_traditional": "TEXT",
        "title_traditional": "VARCHAR(512)",
    }

    for col_name, col_type in new_columns.items():
        if col_name not in existing_cols:
            cursor.execute(f"ALTER TABLE poems ADD COLUMN {col_name} {col_type}")
            logger.info(f"Added column: {col_name}")

    conn.commit()


def convert_traditional_poems():
    """主转换逻辑。"""
    logger.info(f"Opening database: {DB_PATH}")
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    # 1. 添加新字段
    ensure_columns(conn)

    # 2. 读取所有中文诗词
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, content FROM poems WHERE language = 'zh'")
    rows = cursor.fetchall()
    logger.info(f"Found {len(rows)} Chinese poems")

    # 3. 检测并转换
    traditional_count = 0
    simplified_count = 0
    batch_size = 500
    updates = []

    for row in rows:
        poem_id = row["id"]
        title = row["title"]
        content = row["content"]

        title_is_trad = is_traditional_chinese(title)
        content_is_trad = is_traditional_chinese(content)

        if title_is_trad or content_is_trad:
            traditional_count += 1
            title_simplified = t2s.convert(title) if title_is_trad else title
            content_simplified = t2s.convert(content) if content_is_trad else content

            updates.append((
                title_simplified,      # 新 title (简体)
                content_simplified,    # 新 content (简体)
                title if title_is_trad else None,    # title_traditional
                content if content_is_trad else None, # content_traditional
                True,                  # is_traditional
                poem_id,
            ))
        else:
            simplified_count += 1
            updates.append((
                title,    # title 不变
                content,  # content 不变
                None,     # title_traditional
                None,     # content_traditional
                False,    # is_traditional
                poem_id,
            ))

        if len(updates) >= batch_size:
            _batch_update(conn, updates)
            updates = []

    # 处理剩余
    if updates:
        _batch_update(conn, updates)

    conn.close()

    logger.info("=" * 50)
    logger.info(f"转换完成!")
    logger.info(f"  繁体诗词: {traditional_count} 首 (已转为简体，原文保留)")
    logger.info(f"  简体诗词: {simplified_count} 首 (无需转换)")
    logger.info(f"  总计: {traditional_count + simplified_count} 首")
    logger.info("=" * 50)


def _batch_update(conn: sqlite3.Connection, updates: list) -> None:
    """批量更新数据库。"""
    cursor = conn.cursor()
    cursor.executemany(
        """UPDATE poems
           SET title = ?,
               content = ?,
               title_traditional = ?,
               content_traditional = ?,
               is_traditional = ?
           WHERE id = ?""",
        updates,
    )
    conn.commit()
    logger.info(f"  Batch updated {len(updates)} rows")


if __name__ == "__main__":
    convert_traditional_poems()
