"""オントロジーの定義書（YAML）を読み込み、書き間違いをチェックする。

定義の本体は、同じディレクトリにある次の YAML ファイルです。内容を変えるときは YAML を編集してください。
- bleague_ontology.yaml : 概念（クラス）と関係（リレーション）、SQLite との対応
- vocabulary.yaml       : 呼び名の辞書（クラブの愛称・リーグ区分・出身校や国の表記揺れ・ユースチーム）
- metrics.yaml          : 指標とルールの定義、指定がないときの解釈

使う場所:
- data/graphdb/build_graphdb.py : Neo4j にナレッジグラフを作る
- services/ontology.py          : エージェントが定義を参照する
- services/agent.py             : 定義書を文章にして渡すエージェント（rdb_docs）
"""

import re
import unicodedata
from pathlib import Path

import yaml

def load_yaml(file_name: str) -> dict:
    return yaml.safe_load((Path(__file__).parent / file_name).read_text(encoding="utf-8"))

ONTOLOGY = load_yaml("bleague_ontology.yaml")
VOCABULARY = load_yaml("vocabulary.yaml")
METRICS = load_yaml("metrics.yaml")

CLASSES = {c["name"]: c for c in ONTOLOGY["classes"]}
RELATIONS = {r["name"]: r for r in ONTOLOGY["relations"]}
DEFAULTS: list[str] = METRICS["defaults"]
# 指標とルール（種類 Metric / Rule を付けて1つのリストにする）
CONCEPTS: list[dict] = [{**m, "type": "Metric"} for m in METRICS["metrics"]] + [{**r, "type": "Rule"} for r in METRICS["rules"]]

def normalize(text: str) -> str:
    """呼び名を比べるための正規化（全角・半角、大文字・小文字、空白や「・」「-」の違いを無視する）"""
    text = unicodedata.normalize("NFKC", str(text)).lower()
    text = text.replace("―", "ー").replace("‐", "ー")  # 長音記号の代わりに使われがちな文字
    return re.sub(r"[\s・･\-.．/／]", "", text)

def validate():
    """YAML の書き間違い（存在しない概念の参照・呼び名の重複など）があればエラーにする"""
    for r in ONTOLOGY["relations"]:
        for end in ("from", "to"):
            for name in r[end] if isinstance(r[end], list) else [r[end]]:
                if name not in CLASSES:
                    raise ValueError(f"bleague_ontology.yaml: 関係 {r['name']} の {end} にある {name} が classes にありません")
    seen = {}
    for c in CONCEPTS:
        for missing in {"name", "description"} - set(c):
            raise ValueError(f"metrics.yaml: {c.get('name')} に {missing} がありません")
        for alias in [c["name"], *c.get("aliases", [])]:
            key = normalize(alias)
            if key in seen and seen[key] != c["name"]:
                raise ValueError(f"metrics.yaml: 呼び名「{alias}」が {seen[key]} と {c['name']} で重複しています")
            seen[key] = c["name"]
    divisions = {d["name"] for d in VOCABULARY["divisions"]}
    for d in VOCABULARY["divisions"]:
        if d.get("succeeded_by") and d["succeeded_by"] not in divisions:
            raise ValueError(f"vocabulary.yaml: {d['name']} の succeeded_by「{d['succeeded_by']}」が divisions にありません")

validate()
