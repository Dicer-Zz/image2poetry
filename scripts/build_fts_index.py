"""构建 FTS5 全文搜索索引

使用 jieba 分词对诗词标题和内容进行中文分词，
然后存入 SQLite FTS5 虚拟表，支持关键词精确搜索。

用法: python scripts/build_fts_index.py
"""

from __future__ import annotations

import re
import sqlite3
import sys
import time
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "poems.db"


def get_jieba():
    """延迟导入 jieba"""
    try:
        import jieba
        import jieba.analyse
    except ImportError:
        print("ERROR: jieba 未安装，请执行: pip install jieba")
        sys.exit(1)
    # 加载默认词典
    jieba.initialize()
    return jieba


def clean_text(text: str) -> str:
    """清理文本，去除标点和无意义字符"""
    if not text:
        return ""
    # 保留中文、英文、数字
    text = re.sub(r'[^\u4e00-\u9fff\u3400-\u4dbfa-zA-Z0-9\s]', ' ', text)
    # 合并多余空格
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def tokenize_text(jieba_mod, text: str) -> str:
    """用 jieba 分词，返回空格分隔的词语"""
    cleaned = clean_text(text)
    if not cleaned:
        return ""
    # 使用精确模式分词
    words = jieba_mod.cut(cleaned, cut_all=False)
    # 过滤单字符（可选保留，单字在诗词中有意义）和纯空格
    tokens = [w.strip() for w in words if w.strip()]
    return " ".join(tokens)


def build_fts_index():
    """构建 FTS5 全文搜索索引"""
    print(f"数据库路径: {DB_PATH}")
    if not DB_PATH.exists():
        print("ERROR: 数据库文件不存在")
        sys.exit(1)

    jieba_mod = get_jieba()
    print("jieba 分词器已加载")

    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    # 删除旧的 FTS 表
    cursor.execute("DROP TABLE IF EXISTS poems_fts")

    # 创建 FTS5 虚拟表
    # poem_id: 不索引，仅存储，用于关联回主表
    # title_tok: 分词后的标题
    # content_tok: 分词后的内容
    # author: 作者名（同时支持按作者搜索）
    cursor.execute("""
        CREATE VIRTUAL TABLE poems_fts USING fts5(
            poem_id UNINDEXED,
            title_tok,
            content_tok,
            author,
            tokenize='unicode61'
        )
    """)
    print("FTS5 虚拟表已创建")

    # 读取所有诗词
    cursor.execute("SELECT id, title, content, author FROM poems")
    rows = cursor.fetchall()
    total = len(rows)
    print(f"共 {total} 首诗词待索引")

    # 批量插入
    batch_size = 500
    start_time = time.time()
    inserted = 0

    for i in range(0, total, batch_size):
        batch = rows[i:i + batch_size]
        insert_data = []
        for poem_id, title, content, author in batch:
            title_tok = tokenize_text(jieba_mod, title or "")
            content_tok = tokenize_text(jieba_mod, content or "")
            author_clean = clean_text(author or "")
            insert_data.append((poem_id, title_tok, content_tok, author_clean))

        cursor.executemany(
            "INSERT INTO poems_fts (poem_id, title_tok, content_tok, author) VALUES (?, ?, ?, ?)",
            insert_data,
        )
        inserted += len(batch)
        elapsed = time.time() - start_time
        print(f"  已索引 {inserted}/{total} ({inserted * 100 // total}%) - {elapsed:.1f}s")

    conn.commit()

    # 优化索引
    print("优化 FTS5 索引...")
    cursor.execute("INSERT INTO poems_fts(poems_fts) VALUES('optimize')")
    conn.commit()

    # 验证
    cursor.execute("SELECT COUNT(*) FROM poems_fts")
    count = cursor.fetchone()[0]
    print(f"FTS5 索引构建完成: {count} 条记录")

    # 测试搜索
    print("\n--- 测试搜索 ---")
    test_queries = ["月亮", "春风", "love", "李白"]
    for q in test_queries:
        q_tok = tokenize_text(jieba_mod, q)
        cursor.execute(
            """
            SELECT poem_id, rank
            FROM poems_fts
            WHERE poems_fts MATCH ?
            ORDER BY rank
            LIMIT 3
            """,
            (q_tok,),
        )
        results = cursor.fetchall()
        print(f"  搜索 '{q}' (分词: '{q_tok}'): {len(results)} 条结果")
        for pid, rank in results:
            cursor.execute("SELECT title, author FROM poems WHERE id = ?", (pid,))
            row = cursor.fetchone()
            if row:
                print(f"    [{rank:.4f}] {row[0]} - {row[1]}")

    conn.close()
    total_time = time.time() - start_time
    print(f"\n总耗时: {total_time:.1f}s")


if __name__ == "__main__":
    build_fts_index()
