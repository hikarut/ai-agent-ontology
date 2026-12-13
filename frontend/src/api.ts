// バックエンド(FastAPI)との通信と、データの型定義

// エージェントの種類（rdb_docs は精度評価だけで使う比較用）
export type AgentType = 'rdb' | 'rdb_docs' | 'ontology'

// 収録しているシーズン
export type Season = {
  season: string // 例: 2025-26
  division: string // B1 / B.PREMIER
  clubs: number
  games: number
  first_date: string
  last_date: string
}

// テーブルの定義（schema.sql のコメント付き）
export type Column = { name: string; type: string; comment: string }
export type Table = { name: string; comment: string; columns: Column[]; row_count: number }

// SQL・Cypher・ツールの実行結果
export type SqlResult = { columns: string[]; rows: unknown[][]; truncated: boolean }

// エージェントが呼んだツールと、その結果（先頭20行）
export type Step = {
  tool: 'run_sql' | 'run_cypher' | 'resolve' | 'definition'
  input: string // SQL・Cypher・呼び名など
  columns: string[]
  rows: unknown[][]
  row_count: number
  error: string | null
}

// 1回の回答にかかったコスト
export type Usage = { llm_calls: number; input_tokens: number; output_tokens: number; seconds: number }

export type Message = { role: 'user' | 'assistant'; content: string }
export type Answer = { reply: string; steps: Step[]; usage: Usage | null }

// オントロジーの定義書（data/ontology/*.yaml）
export type OntologyClass = { name: string; label: string; description: string; sql?: string }
export type OntologyRelation = { name: string; label: string; pattern: string; source: string }
export type Concept = { name: string; type: 'Metric' | 'Rule'; aliases?: string[]; description: string; sql?: string; cypher?: string }
export type Ontology = {
  classes: OntologyClass[]
  relations: OntologyRelation[]
  concepts: Concept[]
  defaults: string[]
  graph: {
    nodes: { label: string; count: number }[]
    relationships: { type: string; count: number }[]
    schema: { source: string; type: string; target: string; count: number }[] // ラベルどうしのつながり
  }
}

// グラフ表示用（ノードと、そのノードに直接つながるノード・関係）
export type GraphData = {
  center: string
  nodes: { id: string; label: string; name: string }[]
  edges: { source: string; target: string; type: string; detail: string }[]
  total: number // 関係の総数（表示は先頭の一部だけ）
}
export type GraphSearch = {
  candidates: { id: string; label: string; name: string; matched: string }[]
  resolve: SqlResult // エージェントの resolve ツールが返す結果
  graph: GraphData | null
}

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${url}: ${res.status}`)
  return res.json()
}

export const fetchSeasons = () => getJson<Season[]>('/api/seasons')
export const fetchTables = () => getJson<Table[]>('/api/tables')
export const fetchRows = (table: string, limit = 50) => getJson<SqlResult>(`/api/tables/${table}?limit=${limit}`)
export const fetchAgentPrompt = (agentType: AgentType) =>
  getJson<{ prompt: string }>(`/api/agent-prompt/${agentType}`).then((r) => r.prompt)
export const fetchOntology = () => getJson<Ontology>('/api/ontology')
export const searchGraph = (name: string) => getJson<GraphSearch>(`/api/ontology/search?name=${encodeURIComponent(name)}`)
export const fetchNeighborhood = (elementId: string) =>
  getJson<GraphData>(`/api/ontology/neighborhood?element_id=${encodeURIComponent(elementId)}`)

// エージェントに質問する。失敗したら返答の代わりにエラーメッセージを返す
export async function sendChat(agentType: AgentType, messages: Message[]): Promise<Answer> {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ agent_type: agentType, messages }),
  })
  if (!res.ok) return { reply: '（エラーが発生しました。API キー・Neo4j・バックエンドのログを確認してください）', steps: [], usage: null }
  return res.json()
}
