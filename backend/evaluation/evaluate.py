"""エージェントの精度とコストを比べるスクリプト。

evaluation/questions.yaml の質問を各エージェントに答えさせ、answer_sql で求めた正解と比べます。
あわせて、Claude を呼んだ回数・トークン数・回答までの時間も集計します。

実行（backend/ で実行）:
  python -m evaluation.evaluate                          # 全問 × 3種類のエージェント
  python -m evaluation.evaluate --agents rdb ontology    # エージェントを指定
  python -m evaluation.evaluate --ids A1 B4              # 質問を指定
  python -m evaluation.evaluate --runs 3                 # 同じ質問を3回ずつ聞き、答えが毎回そろうか（再現性）も見る
  python -m evaluation.evaluate --show                   # エージェントの回答文も表示
結果の詳細は evaluation/results/ に JSON で保存します（git 管理外）。
"""

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import yaml

from services import agent, rdb

QUESTIONS_PATH = Path(__file__).parent / "questions.yaml"
RESULTS_DIR = Path(__file__).parent / "results"
TYPE_LABELS = {"A": "指標の定義", "B": "名前の揺れ・変化", "C": "複数の関係をたどる", "D": "ルールの推論"}
AGENT_LABELS = {"rdb": "RDB版", "rdb_docs": "RDB版+定義書", "ontology": "オントロジー版"}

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

def ask(task: tuple[str, dict, int]) -> dict:
    """1つのエージェントに1つの質問をする"""
    agent_type, question, run = task
    base = {"agent": agent_type, "id": question["id"], "type": question["type"], "run": run}
    try:
        result = agent.chat([{"role": "user", "content": question["question"]}], agent_type)
    except Exception as e:  # API エラーなどは不正解として記録して続ける
        return {**base, "reply": f"エラー: {e}", "steps": [], "usage": None, "correct": False}
    return {**base, **result, "correct": judge(result["reply"], question["expected"])}

def average(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--agents", nargs="*", default=agent.AGENT_TYPES, choices=agent.AGENT_TYPES, help="比べるエージェント")
    parser.add_argument("--ids", nargs="*", help="評価する質問の id（省略時は全問）")
    parser.add_argument("--runs", type=int, default=1, help="同じ質問を聞く回数（2以上で再現性も見る）")
    parser.add_argument("--show", action="store_true", help="エージェントの回答文も表示する")
    args = parser.parse_args()

    questions = yaml.safe_load(QUESTIONS_PATH.read_text(encoding="utf-8"))["questions"]
    if args.ids:
        questions = [q for q in questions if q["id"] in args.ids]
    for q in questions:
        q["expected"] = expected_values(q["answer_sql"])
    tasks = [(a, q, run) for a in args.agents for q in questions for run in range(1, args.runs + 1)]
    print(f"{len(questions)} 問 × {len(args.agents)} エージェント × {args.runs} 回 = {len(tasks)} 回答を評価します...\n")

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(ask, tasks))

    # 質問ごとの結果
    by_question = defaultdict(list)
    for r in results:
        by_question[(r["id"], r["agent"])].append(r)
    for q in questions:
        print(f"{q['id']} {q['question']}")
        print(f"   正解: {' / '.join('|'.join(c) for c in q['expected'])}")
        for a in args.agents:
            rs = by_question[(q["id"], a)]
            marks = "".join("○" if r["correct"] else "×" for r in rs)
            calls = "・".join(str(r["usage"]["llm_calls"]) if r["usage"] else "-" for r in rs)
            print(f"   {AGENT_LABELS[a]:<10} {marks}（Claude {calls} 回）")
            if args.show:
                for r in rs:
                    print("      " + r["reply"].replace("\n", "\n      "))
        print()

    # エージェントごとの集計
    rows = []
    for a in args.agents:
        rs = [r for r in results if r["agent"] == a]
        usages = [r["usage"] for r in rs if r["usage"]]
        row = {"エージェント": AGENT_LABELS[a]}
        for t, label in TYPE_LABELS.items():
            typed = [r["correct"] for r in rs if r["type"] == t]
            if typed:
                row[f"{t}: {label}"] = f"{sum(typed)}/{len(typed)}"
        row["正解率"] = f"{average([r['correct'] for r in rs]):.0%}"
        if args.runs > 1:
            consistent = [len({r["correct"] for r in by_question[(q["id"], a)]}) == 1 for q in questions]
            row["再現性"] = f"{average(consistent):.0%}"
        row["Claude 呼び出し"] = f"{average([u['llm_calls'] for u in usages]):.1f} 回"
        row["入力トークン"] = f"{average([u['input_tokens'] for u in usages]):,.0f}"
        row["出力トークン"] = f"{average([u['output_tokens'] for u in usages]):,.0f}"
        row["回答時間"] = f"{average([u['seconds'] for u in usages]):.1f} 秒"
        rows.append(row)

    print("■ エージェントごとの結果（トークン・時間・呼び出し回数は1回答あたりの平均）")
    for key in rows[0]:
        print(f"{key:<16}" + "".join(f"{row.get(key, ''):>16}" for row in rows))
    if args.runs > 1:
        print("※ 再現性: 同じ質問を繰り返したとき、正解・不正解が毎回同じだった質問の割合")

    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(json.dumps({"questions": questions, "results": results, "summary": rows}, ensure_ascii=False, indent=2, default=str))
    print(f"\n詳細: {path}")

if __name__ == "__main__":
    main()
