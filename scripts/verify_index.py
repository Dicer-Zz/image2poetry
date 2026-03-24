#!/usr/bin/env python3
import sys
import json
from pathlib import Path

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root / "backend"))

from app.core.config import settings

faiss_index_path = Path(settings.faiss_index_path)
mapping_path = faiss_index_path.with_suffix(".mapping.json")

print(f"FAISS index path: {faiss_index_path}")
print(f"Index exists: {faiss_index_path.exists()}")
print(f"Mapping exists: {mapping_path.exists()}")

if faiss_index_path.exists():
    import faiss
    idx = faiss.read_index(str(faiss_index_path))
    print(f"FAISS ntotal: {idx.ntotal}")
    print(f"FAISS dimension: {idx.d}")

if mapping_path.exists():
    m = json.loads(mapping_path.read_text())
    print(f"Mapping count: {len(m)}")

# Check DB
import asyncio
import aiosqlite

db_path = Path(settings.sqlite_db_path)
print(f"\nDB path: {db_path}")
print(f"DB exists: {db_path.exists()}")

async def check_db():
    async with aiosqlite.connect(str(db_path)) as db:
        async with db.execute("SELECT COUNT(*) FROM poems") as cur:
            row = await cur.fetchone()
            print(f"DB poem count: {row[0]}")
        async with db.execute("SELECT dynasty, COUNT(*) as cnt FROM poems GROUP BY dynasty ORDER BY cnt DESC LIMIT 10") as cur:
            rows = await cur.fetchall()
            print("\nTop dynasties:")
            for r in rows:
                print(f"  {r[0]}: {r[1]}")
        async with db.execute("SELECT language, COUNT(*) as cnt FROM poems GROUP BY language") as cur:
            rows = await cur.fetchall()
            print("\nBy language:")
            for r in rows:
                print(f"  {r[0]}: {r[1]}")

asyncio.run(check_db())
print("\nVerification complete!")
