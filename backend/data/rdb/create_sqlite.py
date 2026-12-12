"""B.LEAGUE 公式サイトから取得した CSV を SQLite に登録するスクリプト。

実行: python -m data.rdb.create_sqlite   （backend/ ディレクトリで実行）→ backend/data/rdb/bleague.db が作られます
CSV は先に python -m data.bleague.scrape_bleague で data/bleague/raw/ に作っておきます。
"""

import csv
import sqlite3
from pathlib import Path

from services.rdb import DB_PATH

SCHEMA_PATH = Path(__file__).parent / "schema.sql"  # テーブル定義
RAW_DIR = Path(__file__).parent.parent / "bleague" / "raw"  # スクレイピングした CSV の置き場所

# テーブル名 → CSV ファイル名（親テーブルから順に登録する）
TABLES = {
    "clubs": "clubs.csv",
    "club_seasons": "club_seasons.csv",
    "players": "players.csv",
    "rosters": "rosters.csv",
    "games": "games.csv",
    "box_scores": "box_scores.csv",
}

def to_seconds(play_time: str) -> int:
    """出場時間「MM:SS」を秒にする。出場しなかった選手（DNP）は 0 秒"""
    if play_time == "DNP":
        return 0
    minutes, seconds = play_time.split(":")
    return int(minutes) * 60 + int(seconds)

def load_rows(file_name: str) -> list[dict]:
    """CSV を読み込む。空文字は NULL として登録する"""
    with open(RAW_DIR / file_name, encoding="utf-8") as f:
        return [{k: (v if v != "" else None) for k, v in row.items()} for row in csv.DictReader(f)]

def main():
    missing = [name for name in TABLES.values() if not (RAW_DIR / name).exists()]
    if missing:
        raise SystemExit(f"{RAW_DIR} に {', '.join(missing)} がありません。先に python -m data.bleague.scrape_bleague を実行してください")

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))  # テーブルを作り直す
    for table, file_name in TABLES.items():
        rows = load_rows(file_name)
        if table == "box_scores":
            for row in rows:
                row["play_seconds"] = to_seconds(row["play_time"])
        columns = list(rows[0])
        conn.executemany(
            f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(':' + c for c in columns)})", rows
        )
        print(f"  {table}: {len(rows):,} 行")
    conn.commit()
    conn.close()
    print(f"{DB_PATH.name} を作成しました")

if __name__ == "__main__":
    main()
