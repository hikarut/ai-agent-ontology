// バックエンド(FastAPI)との通信と、データの型定義

// 収録しているシーズン
export type Season = {
  season: string // 例: 2025-26
  division: string // B1 / B.PREMIER
  clubs: number
  games: number
  first_date: string
  last_date: string
}

// リーグ戦の順位表の1行
export type Standing = {
  rank: number
  team_id: number
  name_ja: string
  short_name_ja: string
  games: number
  wins: number
  losses: number
  win_pct: number // 0〜1
  points_for: number
  points_against: number
}

// テーブルの定義（schema.sql のコメント付き）
export type Column = { name: string; type: string; comment: string }
export type Table = { name: string; comment: string; columns: Column[]; row_count: number }

// SQL の実行結果
export type SqlResult = { columns: string[]; rows: unknown[][]; truncated: boolean }

// エージェントが実行した SQL と、その結果（先頭20行）
export type Step = { sql: string; columns: string[]; rows: unknown[][]; row_count: number; error: string | null }

export type Message = { role: 'user' | 'assistant'; content: string }
// 画面に表示する会話（エージェントの返答には実行した SQL を付ける）
export type ChatItem = Message & { steps?: Step[] }

async function getJson<T>(url: string): Promise<T> {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${url}: ${res.status}`)
  return res.json()
}

export const fetchSeasons = () => getJson<Season[]>('/api/seasons')
export const fetchStandings = (season: string) => getJson<Standing[]>(`/api/standings/${season}`)
export const fetchTables = () => getJson<Table[]>('/api/tables')
export const fetchRows = (table: string, limit = 50) => getJson<SqlResult>(`/api/tables/${table}?limit=${limit}`)
export const fetchAgentPrompt = () => getJson<{ prompt: string }>('/api/agent-prompt').then((r) => r.prompt)

// エージェントに質問する。失敗したら返答の代わりにエラーメッセージを返す
export async function sendChat(messages: Message[]): Promise<{ reply: string; steps: Step[] }> {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages }),
  })
  if (!res.ok) return { reply: '（エラーが発生しました。API キーとバックエンドのログを確認してください）', steps: [] }
  return res.json()
}
