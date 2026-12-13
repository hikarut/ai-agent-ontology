"""FastAPI のエントリーポイント。

起動: uvicorn main:app --reload
API ドキュメント: http://localhost:8000/docs
"""

from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from services import agent, ontology, rdb

app = FastAPI(title="B.LEAGUE Agent API")

@app.get("/api/seasons")
def list_seasons():
    """収録しているシーズンと試合数"""
    return rdb.list_seasons()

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

@app.get("/api/agent-prompt/{agent_type}")
def get_agent_prompt(agent_type: agent.AgentType):
    """エージェントに渡しているシステムプロンプト"""
    return {"prompt": agent.system_prompt(agent_type)}

@app.get("/api/ontology")
def get_ontology():
    """オントロジーの定義書の中身と、Neo4j のナレッジグラフの件数"""
    return {**ontology.definitions(), "graph": ontology.graph_stats()}

@app.get("/api/ontology/search")
def search_graph(name: str):
    """呼び名で探し、候補・resolve ツールの結果・最初の候補を中心にしたグラフを返す"""
    return ontology.search_graph(name)

@app.get("/api/ontology/neighborhood")
def neighborhood(element_id: str):
    """ノードと、そのノードに直接つながるノード・関係（グラフ表示用）"""
    return ontology.neighborhood(element_id)

class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str

class ChatRequest(BaseModel):
    agent_type: agent.AgentType = "rdb"  # rdb / rdb_docs / ontology
    messages: list[Message]              # これまでの会話履歴（最後がユーザーの発言）

@app.post("/api/chat")
def chat(req: ChatRequest):
    """エージェントに質問する。返答と、呼んだツールの記録、かかった回数・トークン・時間を返す"""
    return agent.chat([m.model_dump() for m in req.messages], req.agent_type)
