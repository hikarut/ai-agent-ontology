"""B.LEAGUE の質問に答える AI エージェント（LangChain + Anthropic）

同じ LLM・同じ仕組み（ツールを呼びながら答える）で、渡す知識だけを変えた3種類を用意しています。
- rdb      : テーブル定義（data/rdb/schema.sql）だけを渡し、エージェント自身が SQL を書いて答える（Text-to-SQL）
- rdb_docs : rdb に、オントロジーの定義書（指標・ルール・呼び名）を文章にしてプロンプトに足したもの（比較用）
- ontology : 呼び名の解決（resolve）・定義の参照（definition）・ナレッジグラフ（run_cypher）をツールとして使う
"""

import json
import os
import time
from datetime import date
from typing import Literal, TypedDict

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from data.ontology.knowledge import CONCEPTS, DEFAULTS, VOCABULARY
from services import ontology, rdb

load_dotenv()
llm = ChatAnthropic(model=os.environ["ANTHROPIC_MODEL"], max_tokens=16000)

AgentType = Literal["rdb", "rdb_docs", "ontology"]
AGENT_TYPES: list[AgentType] = ["rdb", "rdb_docs", "ontology"]

MAX_TOOL_ROUNDS = 15  # ツールを呼べる最大の回数（無限ループ防止）
PREVIEW_ROWS = 20     # 画面に返すツールの結果の行数

COMMON_PROMPT = """あなたは B.LEAGUE（日本の男子プロバスケットボールリーグ）のデータアナリストです。
ユーザーの質問に、データベースのデータだけをもとに日本語で答えてください。

# 進め方
{steps}
- データベースにない情報（ニュース、ヘッドコーチ、契約など）は推測せず、データにないと答えてください。
- 回答には根拠になった数字を添えてください。質問を解釈して集計条件を決めた場合（対象シーズン、リーグ戦だけか、など）は、その解釈も書いてください。
- 今日は {today} です。

# 収録データ
{seasons}
{knowledge}
# テーブル定義（SQLite）
{schema}"""

RDB_STEPS = "- run_sql ツールで SELECT 文を実行し、結果を確かめてから答えてください。1回で足りなければ何度実行しても構いません。"

ONTOLOGY_STEPS = """- 質問に出てくるクラブ・選手・出身校・シーズン・リーグ区分などの呼び名は、まず resolve ツールで特定してください（略称・旧名・愛称・表記揺れ・「昨シーズン」なども解決できます）。
- 指標やルール（勝率・出場試合数・ダブルダブル・延長戦・移籍など）は、definition ツールで定義を確認し、その定義とひな形に従って集計してください。回答には、どの定義に従ったかも書いてください。
- 数値の集計は run_sql（SQLite）、クラブ・選手・出身校などの関係をたどるときは run_cypher（Neo4j）を使ってください。
- 1回の応答で複数のツールを同時に呼んで構いません（例: 複数の呼び名の resolve と definition をまとめて呼ぶ）。"""

def tool(name: str, description: str, arg: str, arg_description: str) -> dict:
    """引数が1つのツールの定義（実行は chat() の中で行い、結果を画面にも返す）"""
    return {
        "name": name,
        "description": description,
        "input_schema": {"type": "object", "properties": {arg: {"type": "string", "description": arg_description}}, "required": [arg]},
    }

RUN_SQL = tool("run_sql", f"SQLite に SELECT 文を1つ実行し、結果（columns と rows）を JSON で返す。最大{rdb.MAX_ROWS}行。", "sql", "実行する SELECT 文")
RESOLVE = tool("resolve", "クラブ・選手・出身校・シーズン・リーグ区分・国・指標などの呼び名（略称・旧名・愛称・表記揺れを含む）から、該当するものと ID・呼び名の一覧を返す。",
               "name", "調べたい呼び名（例: ブレックス、サンロッカーズ渋谷、アリゾナ大学、昨シーズン）")
DEFINITION = tool("definition", "指標やルール（勝率・出場試合数・ダブルダブル・移籍など）の定義と、SQL / Cypher のひな形を返す。", "term", "調べたい言葉（例: 平均得点、延長戦）")
RUN_CYPHER = tool("run_cypher", f"Neo4j に読み取り専用の Cypher を1つ実行し、結果を JSON で返す。最大{rdb.MAX_ROWS}行。", "cypher", "実行する Cypher")

TOOLS: dict[AgentType, list[dict]] = {"rdb": [RUN_SQL], "rdb_docs": [RUN_SQL], "ontology": [RUN_SQL, RESOLVE, DEFINITION, RUN_CYPHER]}

class Step(TypedDict):
    """エージェントが呼んだツールと、その結果（画面表示用）"""
    tool: str              # run_sql / resolve / definition / run_cypher
    input: str             # SQL・Cypher・呼び名など
    columns: list[str]
    rows: list[list]       # 先頭 PREVIEW_ROWS 行
    row_count: int
    error: str | None

class Usage(TypedDict):
    """1回の回答にかかったコスト"""
    llm_calls: int         # Claude を呼んだ回数（= ツールを呼んだ往復の回数 + 1）
    input_tokens: int
    output_tokens: int
    seconds: float         # 回答までの時間

def docs_text() -> str:
    """rdb_docs 用：オントロジーの定義書（指標・ルール・呼び名）を文章にする"""
    lines = ["\n# 用語と指標の定義書", "## 指定がないときの解釈", *[f"- {d}" for d in DEFAULTS], "\n## 指標とルール"]
    for c in CONCEPTS:
        lines.append(f"### {c['name']}（呼び名: {'、'.join(c.get('aliases', []))}）\n{c['description'].strip()}")
        if c.get("sql"):
            lines.append(f"SQL:\n{c['sql'].strip()}")
    lines.append("\n## クラブの愛称（team_id: 愛称）")
    lines += [f"- {n['team_id']}（{n['name']}）: {'、'.join(n['nicknames'])}" for n in VOCABULARY["club_nicknames"]]
    lines.append("\n## リーグ区分の呼び名")
    lines += [f"- {d['name']}: {'、'.join(d['aliases'])}" + (f"（{d['succeeded_by']} に再編）" if d.get("succeeded_by") else "")
              for d in VOCABULARY["divisions"]]
    lines.append("\n## 出身校の表記揺れ（players.school ではすべての表記を対象にする）")
    lines += [f"- {s['name']}: {'、'.join(s['aliases'])}" for s in VOCABULARY["schools"]]
    lines.append("\n## クラブのユースチーム（players.school の表記: team_id）")
    lines += [f"- {y['school']}: {y['team_id']}" for y in VOCABULARY["youth_teams"]]
    lines.append("\n## 国の表記揺れ")
    lines += [f"- {c['name']}: {'、'.join(c['aliases'])}" for c in VOCABULARY["countries"]]
    return "\n".join(lines) + "\n"

def system_prompt(agent_type: AgentType) -> str:
    seasons = "\n".join(
        f"- {s['season']} シーズン {s['division']}: {s['clubs']} クラブ、{s['games']} 試合（{s['first_date']}〜{s['last_date']}）"
        for s in rdb.list_seasons()
    )
    if agent_type == "ontology":
        knowledge = "\n# オントロジー（Neo4j のナレッジグラフと定義書）\n" + ontology.summary_text() + "\n"
    else:
        knowledge = docs_text() if agent_type == "rdb_docs" else ""
    steps = ONTOLOGY_STEPS if agent_type == "ontology" else RDB_STEPS
    return COMMON_PROMPT.format(steps=steps, today=date.today().isoformat(), seasons=seasons, knowledge=knowledge, schema=rdb.schema_text())

def execute(name: str, args: dict) -> tuple[str, Step]:
    """ツールを実行し、LLM に返す文字列と、画面に返す実行記録を作る"""
    runners = {
        "run_sql": ("sql", rdb.run_readonly),
        "run_cypher": ("cypher", ontology.run_cypher),
        "resolve": ("name", ontology.resolve),
        "definition": ("term", ontology.definition),
    }
    arg, runner = runners[name]
    value = args.get(arg, "")
    step: Step = {"tool": name, "input": value, "columns": [], "rows": [], "row_count": 0, "error": None}
    try:
        result = runner(value)
    except Exception as e:
        return f"エラー: {e}", {**step, "error": str(e)}
    content = json.dumps(result, ensure_ascii=False, default=str)
    return content, {**step, "columns": result["columns"], "rows": result["rows"][:PREVIEW_ROWS], "row_count": len(result["rows"])}

def chat(messages: list[dict], agent_type: AgentType = "rdb") -> dict:
    """会話履歴 messages（[{"role": "user"|"assistant", "content": "..."}]）に続けて返答する。

    返り値: {"reply": 返答の文章, "steps": 呼んだツールと結果のリスト, "usage": かかった回数・トークン・時間}
    """
    started = time.perf_counter()
    history = [SystemMessage(system_prompt(agent_type))]
    history += [HumanMessage(m["content"]) if m["role"] == "user" else AIMessage(m["content"]) for m in messages]
    agent = llm.bind_tools(TOOLS[agent_type])
    steps: list[Step] = []
    usage: Usage = {"llm_calls": 0, "input_tokens": 0, "output_tokens": 0, "seconds": 0.0}

    def result(reply: str) -> dict:
        usage["seconds"] = round(time.perf_counter() - started, 1)
        return {"reply": reply, "steps": steps, "usage": usage}

    for _ in range(MAX_TOOL_ROUNDS):
        response = agent.invoke(history)
        usage["llm_calls"] += 1
        usage["input_tokens"] += (response.usage_metadata or {}).get("input_tokens", 0)
        usage["output_tokens"] += (response.usage_metadata or {}).get("output_tokens", 0)
        history.append(response)
        if not response.tool_calls:
            return result(response.text)
        for call in response.tool_calls:
            content, step = execute(call["name"], call["args"])
            steps.append(step)
            history.append(ToolMessage(content, tool_call_id=call["id"]))

    return result(f"ツールの実行が {MAX_TOOL_ROUNDS} 回を超えたため、回答を打ち切りました。")
