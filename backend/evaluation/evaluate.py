"""エージェントの回答精度を評価するスクリプト。

evaluation/questions.yaml の質問をエージェントに答えさせ、answer_sql で求めた正解と比べます。
実行: python -m evaluation.evaluate             （backend/ で実行。全問を評価）
      python -m evaluation.evaluate --ids A1 B2  （指定した質問だけ評価）
      python -m evaluation.evaluate --show       （エージェントの回答文も表示）
"""

import argparse
import re
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from services import agent, rdb

QUESTIONS_PATH = Path(__file__).parent / "questions.yaml"
TYPE_LABELS = {"A": "指標の定義", "B": "名前の揺れ・変化", "C": "複数の関係をたどる", "D": "ルールの推論"}

def normalize(text: str) -> str:
    """全角・半角の違い、空白、桁区切りのカンマを取り除いて比べやすくする"""
    return re.sub(r"[\s,]", "", unicodedata.normalize("NFKC", str(text)))

def expected_values(answer_sql: str) -> list[list[str]]:
    """正解（列ごとに、どれか1つが含まれていればよい候補のリスト）"""
    row = list(rdb.query(answer_sql)[0].values())
    return [str(value).split("|") for value in row]

def judge(reply: str, expected: list[list[str]]) -> bool:
    """すべての列について、候補のどれかが回答に含まれていれば正解"""
    text = normalize(reply)
    return all(any(normalize(c) in text for c in candidates) for candidates in expected)

def ask(question: dict) -> dict:
    result = agent.chat([{"role": "user", "content": question["question"]}])
    expected = expected_values(question["answer_sql"])
    return {**question, **result, "expected": expected, "correct": judge(result["reply"], expected)}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ids", nargs="*", help="評価する質問の id（省略時は全問）")
    parser.add_argument("--show", action="store_true", help="エージェントの回答文も表示する")
    args = parser.parse_args()

    questions = yaml.safe_load(QUESTIONS_PATH.read_text(encoding="utf-8"))["questions"]
    if args.ids:
        questions = [q for q in questions if q["id"] in args.ids]
    print(f"{len(questions)} 問を評価します...\n")

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(ask, questions))

    by_type = defaultdict(list)
    for r in results:
        by_type[r["type"]].append(r["correct"])
        expected = " / ".join("|".join(c) for c in r["expected"])
        print(f"[{'○' if r['correct'] else '×'}] {r['id']} {r['question']}")
        print(f"     正解: {expected}（SQL {len(r['steps'])} 回）")
        if args.show:
            print("     回答: " + r["reply"].replace("\n", "\n           "))
        print()

    print(f"{'種類':<20}{'正解数':>8}")
    for t, label in TYPE_LABELS.items():
        if by_type[t]:
            print(f"{t}: {label:<16}{sum(by_type[t]):>4} / {len(by_type[t])}")
    total = [c for cs in by_type.values() for c in cs]
    print(f"{'合計':<19}{sum(total):>4} / {len(total)}")

if __name__ == "__main__":
    main()
