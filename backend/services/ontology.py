"""Neo4j のナレッジグラフと、オントロジーの定義書を参照する。

グラフの構造は data/ontology/bleague_ontology.yaml、作り方は data/graphdb/build_graphdb.py を参照してください。
エージェント（services/agent.py）からは、次のツールとして使います。
- resolve    : 呼び名（略称・旧名・愛称・表記揺れ）から、クラブ・選手・出身校などを特定する
- definition : 指標やルールの定義と、SQL / Cypher のひな形を返す
- run_cypher : Neo4j に読み取り専用の Cypher を実行する
"""

import os
from collections import defaultdict

from dotenv import load_dotenv
from neo4j import READ_ACCESS, GraphDatabase

from data.ontology.knowledge import CLASSES, CONCEPTS, DEFAULTS, RELATIONS, normalize
from services.rdb import MAX_ROWS, SqlResult

load_dotenv()
driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI", "bolt://localhost:7687"),
    auth=(os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "password")),
)

def run(cypher: str, **params) -> list[dict]:
    """Cypher（Neo4j のクエリ言語）を実行して結果を辞書のリストで返す（グラフの作成にも使う）"""
    records, _, _ = driver.execute_query(cypher, params)
    return [r.data() for r in records]

def to_plain(value):
    """Neo4j のノードやリレーションを、JSON にできる値に変換する"""
    if isinstance(value, list):
        return [to_plain(v) for v in value]
    if hasattr(value, "items"):  # ノード・リレーション・辞書
        return {k: to_plain(v) for k, v in dict(value.items()).items()}
    return value

def run_cypher(cypher: str) -> SqlResult:
    """エージェントが書いた Cypher を読み取り専用のトランザクションで実行する（書き込みはエラーになる）"""
    def read(tx):
        result = tx.run(cypher)
        return result.keys(), [list(r.values()) for r in result.fetch(MAX_ROWS + 1)]

    with driver.session(default_access_mode=READ_ACCESS) as session:
        columns, rows = session.execute_read(read)
    return {"columns": list(columns), "rows": [to_plain(r) for r in rows[:MAX_ROWS]], "truncated": len(rows) > MAX_ROWS}

# ---- resolve: 呼び名からものを特定する ----

RESOLVE_COLUMNS = ["type", "id", "name", "matched", "names", "note"]

def find_names(key: str) -> list[dict]:
    """正規化した呼び名に一致する Name ノードと、その呼び名を持つものを探す（完全一致 → 部分一致の順）"""
    query = """
        MATCH (e)-[k:KNOWN_AS]->(n:Name) WHERE {condition}
        RETURN DISTINCT elementId(e) AS element_id, n.text AS matched, size(n.key) AS size
        ORDER BY abs(size(n.key) - size($key)) LIMIT 20
    """
    rows = run(query.format(condition="n.key = $key"), key=key)
    if not rows and len(key) >= 2:
        rows = run(query.format(condition="size(n.key) >= 2 AND (n.key CONTAINS $key OR $key CONTAINS n.key)"), key=key)
    return rows

def describe(element_id: str, matched: str) -> list:
    """見つかったものを1行で説明する（種類・ID・名前・一致した呼び名・呼び名の一覧・補足）"""
    row = run("""
        MATCH (e) WHERE elementId(e) = $id
        OPTIONAL MATCH (e)-[k:KNOWN_AS]->(n:Name)
        WITH e, k, n ORDER BY k.season, k.kind
        WITH e, collect({text: n.text, season: k.season}) AS names
        OPTIONAL MATCH (e)-[f:PLAYED_FOR]->(c:Club)
        WITH e, names, collect(f.season + ' ' + c.name + '（' + f.status + '）') AS teams
        OPTIONAL MATCH (e)<-[:GRADUATED_FROM]-(alumni:Player)
        RETURN labels(e)[0] AS type, properties(e) AS props, names, teams, count(alumni) AS alumni
    """, id=element_id)[0]
    props, kind = row["props"], row["type"]
    # 呼び名をシーズンごとにまとめる（例: 2025-26: サンロッカーズ渋谷 / SR渋谷、共通: サンロッカーズ）
    grouped = defaultdict(list)
    for n in row["names"]:
        if n["text"] not in grouped[n["season"] or "共通"]:
            grouped[n["season"] or "共通"].append(n["text"])
    names = "、".join(f"{season}: {' / '.join(texts)}" for season, texts in grouped.items())
    entity_id = props.get("team_id") or props.get("player_id") or props.get("name")
    note = {
        "Club": f"team_id = {props.get('team_id')}。シーズンごとの名称は club_seasons にある",
        "Player": "所属: " + "、".join(sorted(row["teams"])),
        "School": f"出身選手 {row['alumni']} 人。players.school では呼び名の一覧のすべての表記を対象にする",
        "Season": "最新シーズン" if props.get("is_latest") else "",
        "Metric": "definition ツールで定義とひな形を確認する",
        "Rule": "definition ツールで定義とひな形を確認する",
    }.get(kind, "")
    return [kind, entity_id, props.get("name"), matched, names, note]

def resolve(text: str) -> SqlResult:
    """呼び名（略称・旧名・愛称・表記揺れを含む）から、クラブ・選手・出身校・シーズンなどを特定する"""
    found = {}  # 同じものが複数の呼び名で見つかったら、最初の1件だけにする
    for r in find_names(normalize(text)):
        found.setdefault(r["element_id"], r["matched"])
    rows = [describe(element_id, matched) for element_id, matched in found.items()]
    return {"columns": RESOLVE_COLUMNS, "rows": rows, "truncated": False}

# ---- definition: 指標やルールの定義を返す ----

def definition(term: str) -> SqlResult:
    """指標やルールの定義と、SQL / Cypher のひな形を返す（呼び名でも引ける）"""
    key = normalize(term)
    exact = [c for c in CONCEPTS if key in {normalize(a) for a in [c["name"], *c.get("aliases", [])]}]
    found = exact or [c for c in CONCEPTS if any(key in normalize(a) or normalize(a) in key
                                                 for a in [c["name"], *c.get("aliases", [])] if len(normalize(a)) >= 2)]
    rows = []
    for c in found:
        rows += [[c["name"], "種類", "指標" if c["type"] == "Metric" else "ルール"],
                 [c["name"], "呼び名", "、".join(c.get("aliases", []))],
                 [c["name"], "定義", c["description"].strip()]]
        rows += [[c["name"], field, c[field].strip()] for field in ("sql", "cypher") if c.get(field)]
    return {"columns": ["concept", "field", "value"], "rows": rows, "truncated": False}

# ---- プロンプト・画面用 ----

def relation_text(r: dict) -> str:
    def ends(v):
        return "|".join(v) if isinstance(v, list) else v
    props = ", ".join(r.get("properties", {}))
    return f"({ends(r['from'])})-[:{r['name']}{' {' + props + '}' if props else ''}]->({ends(r['to'])})"

def summary_text() -> str:
    """オントロジーの概要（概念・関係・定義済みの指標とルールの名前）をプロンプト用の文章にする"""
    lines = ["## 概念（Neo4j のノードのラベル）"]
    lines += [f"- {c['name']}（{c['label']}）: {c['description']} SQLite: {c.get('sql', 'なし')}" for c in CLASSES.values()]
    lines.append("\n## 関係（Neo4j のリレーション）")
    for r in RELATIONS.values():
        props = "".join(f" {k}: {v}。" for k, v in r.get("properties", {}).items())
        lines.append(f"- {relation_text(r)}: {r['label']}。{props}")
    lines.append("\n## 定義済みの指標とルール（詳しくは definition ツールで確認する）")
    lines += [f"- {'指標' if c['type'] == 'Metric' else 'ルール'}: {c['name']}（{'、'.join(c.get('aliases', []))}）" for c in CONCEPTS]
    lines.append("\n## 指定がないときの解釈")
    lines += [f"- {d}" for d in DEFAULTS]
    return "\n".join(lines)

def graph_stats() -> dict:
    """ノードのラベルごと・リレーションの種類ごとの件数と、ラベルどうしのつながり（スキーマ）"""
    return {
        "nodes": run("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count ORDER BY count DESC"),
        "relationships": run("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS count ORDER BY count DESC"),
        "schema": run("""
            MATCH (a)-[r]->(b)
            RETURN labels(a)[0] AS source, type(r) AS type, labels(b)[0] AS target, count(*) AS count
        """),
    }

# ---- 画面のグラフ表示用 ----

NEIGHBOR_LIMIT = 80  # 1つのノードのまわりに表示する関係の最大数

def node_name(props: dict) -> str:
    return str(props.get("name") or props.get("text") or props.get("key") or "")

def neighborhood(element_id: str) -> dict:
    """ノードと、そのノードに直接つながるノード・関係を返す（グラフ表示用）"""
    rows = run("""
        MATCH (c) WHERE elementId(c) = $id
        OPTIONAL MATCH (c)-[r]-(n)
        WITH c, r, n ORDER BY type(r), n.name LIMIT $limit
        RETURN properties(c) AS c_props, labels(c)[0] AS c_label,
               type(r) AS type, properties(r) AS r_props, elementId(startNode(r)) AS source, elementId(endNode(r)) AS target,
               properties(n) AS n_props, labels(n)[0] AS n_label, elementId(n) AS n_id
    """, id=element_id, limit=NEIGHBOR_LIMIT)
    if not rows:
        return {"center": element_id, "nodes": [], "edges": [], "total": 0}
    total = run("MATCH (c)-[r]-() WHERE elementId(c) = $id RETURN count(r) AS n", id=element_id)[0]["n"]
    nodes = {element_id: {"id": element_id, "label": rows[0]["c_label"], "name": node_name(rows[0]["c_props"])}}
    edges = []
    for r in rows:
        if r["type"] is None:  # 関係が1つもないノード
            continue
        nodes[r["n_id"]] = {"id": r["n_id"], "label": r["n_label"], "name": node_name(r["n_props"])}
        detail = " ".join(str(r["r_props"][k]) for k in ("season", "kind", "status") if r["r_props"].get(k))
        edges.append({"source": r["source"], "target": r["target"], "type": r["type"], "detail": detail})
    return {"center": element_id, "nodes": list(nodes.values()), "edges": edges, "total": total}

def search_graph(name: str) -> dict:
    """呼び名で探し、見つかった候補と、最初の候補を中心にしたグラフを返す"""
    found = {}
    for r in find_names(normalize(name)):
        found.setdefault(r["element_id"], r["matched"])
    candidates = []
    for element_id, matched in found.items():
        node = run("MATCH (e) WHERE elementId(e) = $id RETURN labels(e)[0] AS label, properties(e) AS props", id=element_id)[0]
        candidates.append({"id": element_id, "label": node["label"], "name": node_name(node["props"]), "matched": matched})
    graph = neighborhood(candidates[0]["id"]) if candidates else None
    return {"candidates": candidates, "resolve": resolve(name), "graph": graph}

def definitions() -> dict:
    """画面表示用：オントロジーの定義書の中身"""
    return {
        "classes": list(CLASSES.values()),
        "relations": [{**r, "pattern": relation_text(r)} for r in RELATIONS.values()],
        "concepts": CONCEPTS,
        "defaults": DEFAULTS,
    }
