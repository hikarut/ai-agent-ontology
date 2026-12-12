"""SQLite（RDB）からデータを取得する関数

テーブルの正式な定義は data/rdb/schema.sql を参照してください。
下の TypedDict は、各関数が返す1行分のデータの形（カラム名と型）を表しています。
"""

import re
import sqlite3
from pathlib import Path
from typing import TypedDict

# SQLite のファイルは data/rdb/create_sqlite.py で作成される
DB_PATH = Path(__file__).parent.parent / "data" / "rdb" / "bleague.db"
SCHEMA_PATH = Path(__file__).parent.parent / "data" / "rdb" / "schema.sql"

# エージェントが実行した SQL の結果として返す最大行数
MAX_ROWS = 200

class Column(TypedDict):
    name: str
    type: str
    comment: str           # schema.sql に書いたカラムの説明

class Table(TypedDict):
    name: str
    comment: str           # schema.sql に書いたテーブルの説明
    columns: list[Column]
    row_count: int

class SqlResult(TypedDict):
    columns: list[str]
    rows: list[list]
    truncated: bool        # MAX_ROWS で打ち切ったか

class Season(TypedDict):
    season: str            # 例: 2025-26
    division: str          # B1 / B.PREMIER
    clubs: int             # クラブ数
    games: int             # 試合数（リーグ戦 + チャンピオンシップ）
    first_date: str        # 最初の試合日
    last_date: str         # 最後の試合日

class Standing(TypedDict):
    """リーグ戦の順位表の1行"""
    rank: int
    team_id: int
    name_ja: str           # そのシーズンの正式名称
    short_name_ja: str     # そのシーズンの略称
    games: int
    wins: int
    losses: int
    win_pct: float         # 勝率（0〜1）
    points_for: int        # 総得点
    points_against: int    # 総失点

def connect(readonly: bool = False) -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"{DB_PATH} がありません。先に python -m data.rdb.create_sqlite を実行してください")
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro" if readonly else DB_PATH, uri=readonly)
    conn.row_factory = sqlite3.Row
    return conn

def query(sql: str, params: tuple = ()) -> list[dict]:
    """SQL を実行して、結果を辞書のリストで返す"""
    conn = connect()
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return rows

def run_readonly(sql: str) -> SqlResult:
    """エージェントが書いた SQL を読み取り専用で実行する（SELECT / WITH のみ）"""
    if not re.match(r"^\s*(SELECT|WITH)\b", sql, re.IGNORECASE):
        raise ValueError("SELECT 文（または WITH から始まる文）だけを実行できます")
    conn = connect(readonly=True)
    try:
        cursor = conn.execute(sql)
        rows = cursor.fetchmany(MAX_ROWS + 1)
        return {
            "columns": [d[0] for d in cursor.description],
            "rows": [list(r) for r in rows[:MAX_ROWS]],
            "truncated": len(rows) > MAX_ROWS,
        }
    finally:
        conn.close()

def schema_text() -> str:
    """schema.sql から CREATE TABLE の部分（コメント付き）だけを取り出す"""
    text = SCHEMA_PATH.read_text(encoding="utf-8")
    return text[text.index("-- クラブ"):].strip()

def list_tables() -> list[Table]:
    """schema.sql を読み、テーブルごとの説明・カラム・行数を返す"""
    tables, comment = [], ""
    for line in SCHEMA_PATH.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"^-- (.+)", line):
            comment = m.group(1)
        elif m := re.match(r"^CREATE TABLE (\w+)", line):
            tables.append({"name": m.group(1), "comment": comment, "columns": [], "row_count": 0})
        elif tables and (m := re.match(r"^\s+(\w+)\s+(INTEGER|TEXT|REAL)\b.*?(?:--\s*(.*))?$", line)):
            tables[-1]["columns"].append({"name": m.group(1), "type": m.group(2), "comment": m.group(3) or ""})
    for t in tables:
        t["row_count"] = query(f"SELECT COUNT(*) AS n FROM {t['name']}")[0]["n"]
    return tables

def get_rows(table: str, limit: int = 50, offset: int = 0) -> SqlResult:
    """テーブルの中身を先頭から取得する（テーブル名は schema.sql にあるものだけ受け付ける）"""
    if table not in {t["name"] for t in list_tables()}:
        raise ValueError(f"テーブル {table} はありません")
    conn = connect(readonly=True)
    cursor = conn.execute(f"SELECT * FROM {table} LIMIT ? OFFSET ?", (limit, offset))
    result = {"columns": [d[0] for d in cursor.description], "rows": [list(r) for r in cursor.fetchall()], "truncated": False}
    conn.close()
    return result

def list_seasons() -> list[Season]:
    return query("""
        SELECT g.season, g.division,
               (SELECT COUNT(*) FROM club_seasons cs WHERE cs.season = g.season) AS clubs,
               COUNT(*) AS games, MIN(g.game_date) AS first_date, MAX(g.game_date) AS last_date
        FROM games g GROUP BY g.season, g.division ORDER BY g.season DESC
    """)

def get_standings(season: str) -> list[Standing]:
    """リーグ戦（チャンピオンシップを除く）の順位表。勝率 → 得失点差の順に並べる"""
    rows = query("""
        WITH results AS (
            SELECT home_team_id AS team_id, home_score AS pf, away_score AS pa FROM games
            WHERE season = ? AND convention_name LIKE '%リーグ戦%'
            UNION ALL
            SELECT away_team_id, away_score, home_score FROM games
            WHERE season = ? AND convention_name LIKE '%リーグ戦%'
        )
        SELECT r.team_id, cs.name_ja, cs.short_name_ja, COUNT(*) AS games,
               SUM(r.pf > r.pa) AS wins, SUM(r.pf < r.pa) AS losses,
               ROUND(1.0 * SUM(r.pf > r.pa) / COUNT(*), 3) AS win_pct,
               SUM(r.pf) AS points_for, SUM(r.pa) AS points_against
        FROM results r JOIN club_seasons cs ON cs.team_id = r.team_id AND cs.season = ?
        GROUP BY r.team_id ORDER BY win_pct DESC, points_for - points_against DESC
    """, (season, season, season))
    return [{"rank": i, **row} for i, row in enumerate(rows, 1)]
