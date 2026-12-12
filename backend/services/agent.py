"""B.LEAGUE の質問に答える AI エージェント（LangChain + Anthropic）

RDB 版: テーブル定義（data/rdb/schema.sql）をプロンプトに渡し、エージェント自身が SQL を書いて
SQLite を検索しながら答える（Text-to-SQL）。
"""

import json
import os
from datetime import date
from typing import TypedDict

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from services import rdb

load_dotenv()
llm = ChatAnthropic(model=os.environ["ANTHROPIC_MODEL"], max_tokens=16000)

MAX_TOOL_ROUNDS = 15  # SQL を実行できる最大の回数（無限ループ防止）
PREVIEW_ROWS = 20     # 画面に返す SQL の結果の行数

SYSTEM_PROMPT = """あなたは B.LEAGUE（日本の男子プロバスケットボールリーグ）のデータアナリストです。
ユーザーの質問に、SQLite データベースのデータだけをもとに日本語で答えてください。

# 進め方
- run_sql ツールで SELECT 文を実行し、結果を確かめてから答えてください。1回で足りなければ何度実行しても構いません。
- データベースにない情報（ニュース、ヘッドコーチ、契約など）は推測せず、データにないと答えてください。
- 回答には根拠になった数字を添えてください。質問を解釈して集計条件を決めた場合（対象シーズン、リーグ戦だけか、など）は、その解釈も書いてください。
- 今日は {today} です。

# 収録データ
{seasons}

# テーブル定義（SQLite）
{schema}"""

class Step(TypedDict):
    """エージェントが実行した SQL と、その結果（画面表示用）"""
    sql: str
    columns: list[str]
    rows: list[list]       # 先頭 PREVIEW_ROWS 行
    row_count: int         # 取得した行数（rdb.MAX_ROWS が上限）
    error: str | None

# エージェントが使えるツールの定義（実行は chat() の中で行い、結果を画面にも返す）
RUN_SQL_TOOL = {
    "name": "run_sql",
    "description": f"SQLite に SELECT 文を1つ実行し、結果（columns と rows）を JSON で返す。最大{rdb.MAX_ROWS}行。",
    "input_schema": {
        "type": "object",
        "properties": {"sql": {"type": "string", "description": "実行する SELECT 文"}},
        "required": ["sql"],
    },
}

def system_prompt() -> str:
    seasons = "\n".join(
        f"- {s['season']} シーズン {s['division']}: {s['clubs']} クラブ、{s['games']} 試合（{s['first_date']}〜{s['last_date']}）"
        for s in rdb.list_seasons()
    )
    return SYSTEM_PROMPT.format(today=date.today().isoformat(), seasons=seasons, schema=rdb.schema_text())

def execute(sql: str) -> tuple[str, Step]:
    """SQL を実行し、LLM に返す文字列と、画面に返す実行記録を作る"""
    try:
        result = rdb.run_readonly(sql)
    except Exception as e:
        return f"エラー: {e}", {"sql": sql, "columns": [], "rows": [], "row_count": 0, "error": str(e)}
    content = json.dumps(result, ensure_ascii=False, default=str)
    step = {
        "sql": sql,
        "columns": result["columns"],
        "rows": result["rows"][:PREVIEW_ROWS],
        "row_count": len(result["rows"]),
        "error": None,
    }
    return content, step

def chat(messages: list[dict]) -> dict:
    """会話履歴 messages（[{"role": "user"|"assistant", "content": "..."}]）に続けて返答する。

    返り値: {"reply": 返答の文章, "steps": 実行した SQL と結果のリスト}
    """
    history = [SystemMessage(system_prompt())]
    history += [HumanMessage(m["content"]) if m["role"] == "user" else AIMessage(m["content"]) for m in messages]
    agent = llm.bind_tools([RUN_SQL_TOOL])
    steps: list[Step] = []

    for _ in range(MAX_TOOL_ROUNDS):
        response = agent.invoke(history)
        history.append(response)
        if not response.tool_calls:
            return {"reply": response.text, "steps": steps}
        for call in response.tool_calls:
            content, step = execute(call["args"].get("sql", ""))
            steps.append(step)
            history.append(ToolMessage(content, tool_call_id=call["id"]))

    return {"reply": f"SQL の実行が {MAX_TOOL_ROUNDS} 回を超えたため、回答を打ち切りました。", "steps": steps}
