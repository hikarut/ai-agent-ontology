"""FastAPI のエントリーポイント。

起動: uvicorn main:app --reload
API ドキュメント: http://localhost:8000/docs
"""

from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from services import agent, rdb

app = FastAPI(title="B.LEAGUE Agent API")

@app.get("/api/seasons")
def list_seasons():
    """収録しているシーズンと試合数"""
    return rdb.list_seasons()

@app.get("/api/standings/{season}")
def get_standings(season: str):
    """リーグ戦の順位表（例: /api/standings/2025-26）"""
    return rdb.get_standings(season)

@app.get("/api/tables")
def list_tables():
    """テーブルの一覧（説明・カラム・行数）"""
    return rdb.list_tables()

@app.get("/api/tables/{table}")
def get_rows(table: str, limit: int = 50, offset: int = 0):
    """テーブルの中身を先頭から取得する"""
    try:
        return rdb.get_rows(table, min(limit, 500), offset)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@app.get("/api/agent-prompt")
def get_agent_prompt():
    """エージェントに渡しているシステムプロンプト"""
    return {"prompt": agent.system_prompt()}

class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str

class ChatRequest(BaseModel):
    messages: list[Message]  # これまでの会話履歴（最後がユーザーの発言）

@app.post("/api/chat")
def chat(req: ChatRequest):
    """エージェントに質問する。返答と、実行した SQL の記録を返す"""
    return agent.chat([m.model_dump() for m in req.messages])
