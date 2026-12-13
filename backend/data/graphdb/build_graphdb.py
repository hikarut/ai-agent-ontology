"""SQLite のデータとオントロジーの定義書から、Neo4j にナレッジグラフを作るスクリプト。

実行: python -m data.graphdb.build_graphdb   （backend/ ディレクトリで実行。先に create_sqlite を実行しておく）

グラフの構造は data/ontology/bleague_ontology.yaml を参照してください。
数値の集計（得点・勝敗など）は SQLite に任せ、グラフには「呼び名」「つながり」「定義」を登録します。
"""

import re
from collections import defaultdict

from data.ontology.knowledge import CONCEPTS, VOCABULARY, normalize
from services import rdb
from services.ontology import driver, run

PREFECTURE = re.compile(r"^(北海道|東京都|京都府|大阪府|.{2,3}県)")

# ノードのラベル → 一意になるプロパティ
KEYS = {"Season": "name", "Division": "name", "Competition": "convention_key", "Club": "team_id", "Player": "player_id",
        "School": "key", "Prefecture": "name", "Country": "name", "Metric": "name", "Rule": "name", "Name": "key"}

def create_nodes(label: str, rows: list[dict]):
    run(f"UNWIND $rows AS r CREATE (n:{label}) SET n = r", rows=rows)

def create_relations(rel: str, start: str, end: str, rows: list[dict]):
    """rows は {"start": 始点のキー, "end": 終点のキー, "props": リレーションのプロパティ} のリスト"""
    run(f"""
        UNWIND $rows AS r
        MATCH (a:{start} {{{KEYS[start]}: r.start}}), (b:{end} {{{KEYS[end]}: r.end}})
        CREATE (a)-[x:{rel}]->(b) SET x = r.props
    """, rows=[{"props": {}, **r} for r in rows])

class Names:
    """呼び名（Name ノードと KNOWN_AS）をまとめて登録する"""

    def __init__(self):
        self.rows = defaultdict(dict)  # ラベル → {(id, key, kind, season): 行}

    def add(self, label: str, entity_id, text, kind: str, season: str | None = None):
        if text:
            key = normalize(text)
            self.rows[label][(entity_id, key, kind, season)] = {"id": entity_id, "key": key, "text": str(text), "kind": kind, "season": season}

    def save(self):
        for label, rows in self.rows.items():
            run(f"""
                UNWIND $rows AS r
                MATCH (e:{label} {{{KEYS[label]}: r.id}})
                MERGE (n:Name {{key: r.key}}) ON CREATE SET n.text = r.text
                CREATE (e)-[k:KNOWN_AS {{kind: r.kind}}]->(n) SET k.season = r.season
            """, rows=list(rows.values()))

def country_map() -> dict[str, str]:
    """国の表記（正規化）→ 正式な表記"""
    mapping = {}
    for c in VOCABULARY["countries"]:
        for alias in [c["name"], *c["aliases"]]:
            mapping[normalize(alias)] = c["name"]
    return mapping

def school_map() -> dict[str, str]:
    """出身校の表記（正規化）→ 正式な表記"""
    mapping = {}
    for s in VOCABULARY["schools"]:
        for alias in [s["name"], *s["aliases"]]:
            mapping[normalize(alias)] = s["name"]
    return mapping

def build():
    run("MATCH (n) DETACH DELETE n")  # 既存データを削除して作り直す
    for label, key in KEYS.items():
        run(f"CREATE INDEX {label.lower()}_{key} IF NOT EXISTS FOR (n:{label}) ON (n.{key})")
    names = Names()

    # 1. シーズン（「今シーズン」「昨シーズン」も呼び名として登録する）
    seasons = [r["season"] for r in rdb.query("SELECT DISTINCT season FROM club_seasons ORDER BY season")]
    create_nodes("Season", [{"name": s, "order": i, "is_latest": s == seasons[-1]} for i, s in enumerate(seasons)])
    for s in seasons:
        start = s[:4]
        for text in (s, f"{s}シーズン", s[2:], f"{start}年度", f"{start}-{int(start) + 1}"):
            names.add("Season", s, text, "表記")
    for text in ("今シーズン", "今季", "現在のシーズン", "最新シーズン"):
        names.add("Season", seasons[-1], text, "相対表現")
    if len(seasons) >= 2:
        for text in ("昨シーズン", "前シーズン", "昨季", "前季"):
            names.add("Season", seasons[-2], text, "相対表現")

    # 2. リーグ区分と大会
    divisions = rdb.query("SELECT DISTINCT season, division FROM club_seasons")
    create_nodes("Division", [{"name": n, "tier": 1} for n in {d["division"] for d in divisions}])
    create_relations("HELD_IN", "Division", "Season", [{"start": d["division"], "end": d["season"]} for d in divisions])
    for d in VOCABULARY["divisions"]:
        for alias in [d["name"], *d["aliases"]]:
            names.add("Division", d["name"], alias, "呼び名")
        if d.get("succeeded_by"):
            create_relations("SUCCEEDED_BY", "Division", "Division", [{"start": d["name"], "end": d["succeeded_by"]}])

    competitions = rdb.query("SELECT DISTINCT convention_key, convention_name, season FROM games")
    create_nodes("Competition", [
        {"convention_key": c["convention_key"], "name": c["convention_name"], "season": c["season"],
         "kind": "チャンピオンシップ" if "CHAMPIONSHIP" in c["convention_name"] else "リーグ戦"}
        for c in competitions
    ])
    create_relations("HELD_IN", "Competition", "Season", [{"start": c["convention_key"], "end": c["season"]} for c in competitions])

    # 3. 都道府県と国
    clubs = rdb.query("SELECT * FROM clubs")
    players = rdb.query("SELECT * FROM players")
    countries = country_map()
    prefectures = {m.group(1) for c in clubs if (m := PREFECTURE.match(c["address"] or ""))}
    prefectures |= {p["birthplace"] for p in players if p["birthplace"] and PREFECTURE.fullmatch(p["birthplace"])}
    country_names = {countries.get(normalize(v), v) for p in players for v in (p["registered_nationality"], p["birthplace"])
                     if v and v not in prefectures}
    create_nodes("Prefecture", [{"name": p} for p in sorted(prefectures)])
    create_nodes("Country", [{"name": c} for c in sorted(country_names)])
    for p in prefectures:
        names.add("Prefecture", p, p, "正式名称")
    for c in country_names:
        names.add("Country", c, c, "正式名称")
    for c in VOCABULARY["countries"]:
        if c["name"] in country_names:
            for alias in c["aliases"]:
                names.add("Country", c["name"], alias, "表記揺れ")

    # 4. クラブ（シーズンごとの名称・愛称・本拠地・所属リーグ区分）
    create_nodes("Club", [{"team_id": c["team_id"], "name": c["name_ja"], "short_name": c["short_name_ja"], "name_en": c["name_en"],
                           "arena": c["arena"], "address": c["address"], "official_site": c["official_site"]} for c in clubs])
    create_relations("BASED_IN", "Club", "Prefecture",
                     [{"start": c["team_id"], "end": m.group(1)} for c in clubs if (m := PREFECTURE.match(c["address"] or ""))])
    club_seasons = rdb.query("SELECT * FROM club_seasons")
    create_relations("COMPETED_IN", "Club", "Division",
                     [{"start": c["team_id"], "end": c["division"], "props": {"season": c["season"]}} for c in club_seasons])
    for c in club_seasons:
        for column, kind in (("name_ja", "正式名称"), ("short_name_ja", "略称"), ("name_en", "英語名称"), ("short_name_en", "英語略称")):
            names.add("Club", c["team_id"], c[column], kind, c["season"])
    club_names = {c["team_id"]: c["name_ja"] for c in clubs}
    for n in VOCABULARY["club_nicknames"]:
        if club_names.get(n["team_id"]) != n["name"]:
            raise ValueError(f"vocabulary.yaml: team_id {n['team_id']} は {club_names.get(n['team_id'])} です（{n['name']} と書かれています）")
        for nickname in n["nicknames"]:
            names.add("Club", n["team_id"], nickname, "愛称")

    # 5. 出身校（表記揺れをまとめる）とユースチーム
    schools = school_map()
    raw_schools = {p["school"] for p in players if p["school"]}
    canonical = {s: schools.get(normalize(s), s) for s in raw_schools}
    create_nodes("School", [{"key": normalize(name), "name": name} for name in sorted(set(canonical.values()))])
    for raw, name in canonical.items():
        names.add("School", normalize(name), name, "正式な表記")
        names.add("School", normalize(name), raw, "データ上の表記")
    youth = []
    for y in VOCABULARY["youth_teams"]:
        if y["school"] not in raw_schools and normalize(y["school"]) not in schools:
            raise ValueError(f"vocabulary.yaml: ユースチーム「{y['school']}」が players.school にありません")
        youth.append({"start": normalize(schools.get(normalize(y["school"]), y["school"])), "end": y["team_id"]})
    create_relations("YOUTH_TEAM_OF", "School", "Club", youth)

    # 6. 選手（氏名・出身校・国籍・出身地・所属）
    create_nodes("Player", [{"player_id": p["player_id"], "name": p["name_ja"], "name_en": p["name_en"], "birth_date": p["birth_date"],
                             "height_cm": p["height_cm"], "weight_kg": p["weight_kg"]} for p in players])
    for p in players:
        names.add("Player", p["player_id"], p["name_ja"], "氏名")
        names.add("Player", p["player_id"], p["name_en"], "英語表記")
    create_relations("GRADUATED_FROM", "Player", "School",
                     [{"start": p["player_id"], "end": normalize(canonical[p["school"]])} for p in players if p["school"]])
    create_relations("HAS_NATIONALITY", "Player", "Country", [
        {"start": p["player_id"], "end": countries.get(normalize(p["registered_nationality"]), p["registered_nationality"])}
        for p in players if p["registered_nationality"]
    ])
    born = [p for p in players if p["birthplace"]]
    create_relations("BORN_IN", "Player", "Prefecture", [{"start": p["player_id"], "end": p["birthplace"]} for p in born if p["birthplace"] in prefectures])
    create_relations("BORN_IN", "Player", "Country", [{"start": p["player_id"], "end": countries.get(normalize(p["birthplace"]), p["birthplace"])}
                                                      for p in born if p["birthplace"] not in prefectures])

    rosters = rdb.query("SELECT * FROM rosters")
    create_relations("PLAYED_FOR", "Player", "Club", [
        {"start": r["player_id"], "end": r["team_id"],
         "props": {"season": r["season"], "number": r["number"], "position": r["position"], "status": r["status"]}}
        for r in rosters
    ])
    # ロスターにないが、試合に出場した記録がある選手
    box_only = rdb.query("""
        SELECT DISTINCT g.season, b.team_id, b.player_id, b.number FROM box_scores b JOIN games g ON g.schedule_key = b.schedule_key
        WHERE NOT EXISTS (SELECT 1 FROM rosters r WHERE r.season = g.season AND r.player_id = b.player_id AND r.team_id = b.team_id)
    """)
    create_relations("PLAYED_FOR", "Player", "Club", [
        {"start": r["player_id"], "end": r["team_id"], "props": {"season": r["season"], "number": r["number"], "status": "出場記録のみ"}}
        for r in box_only
    ])

    # 7. ルール「移籍」を当てはめた結果（前のシーズンと別のクラブに所属している選手）
    by_season = {(r["season"], r["player_id"]): r["team_id"] for r in rosters}
    transfers = [
        {"start": r["player_id"], "end": r["team_id"], "props": {"season": r["season"], "from_team_id": by_season[(prev, r["player_id"])]}}
        for r in rosters
        for prev in [seasons[seasons.index(r["season"]) - 1]] if seasons.index(r["season"]) > 0
        if by_season.get((prev, r["player_id"]), r["team_id"]) != r["team_id"]
    ]
    create_relations("TRANSFERRED_TO", "Player", "Club", transfers)

    # 8. 指標とルール（定義書の中身をノードとして持たせる）
    for label in ("Metric", "Rule"):
        create_nodes(label, [{k: c.get(k) for k in ("name", "description", "sql", "cypher") if c.get(k)}
                             for c in CONCEPTS if c["type"] == label])
    for c in CONCEPTS:
        for alias in [c["name"], *c.get("aliases", [])]:
            names.add(c["type"], c["name"], alias, "呼び名")

    names.save()
    stats = run("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count ORDER BY count DESC")
    print("Neo4j にナレッジグラフを登録しました: " + "、".join(f"{s['label']} {s['count']}" for s in stats))
    print(f"  移籍（推論）: {len(transfers)} 件、出場記録のみの所属: {len(box_only)} 件")

if __name__ == "__main__":
    build()
    driver.close()
