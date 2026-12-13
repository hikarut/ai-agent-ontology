// エージェントに質問ページ：同じ質問を RDB版とオントロジー版に送り、回答・呼んだツール・コストを見比べる
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { ArrowCounterClockwise, Basketball, Database, PaperPlaneRight, ShareNetwork } from '@phosphor-icons/react'
import { sendChat } from '../api'
import type { AgentType, Answer, Message, Usage } from '../api'
import ToolSteps from '../components/ToolSteps'

// 画面で比べるエージェント
const AGENTS: { type: AgentType; label: string; description: string; icon: ReactNode }[] = [
  { type: 'rdb', label: 'RDB版', description: 'テーブル定義だけを見て SQL を書く', icon: <Database size={16} /> },
  { type: 'ontology', label: 'オントロジー版', description: '呼び名の解決・定義・ナレッジグラフを使う', icon: <ShareNetwork size={16} /> },
]

// 質問の例（クリックするとそのまま送信する）
const EXAMPLES = [
  'ブレックスの今シーズンの勝敗は？',
  'サンロッカーズ渋谷の2025-26シーズンの成績は？',
  'アリゾナ大学出身の選手は何人いる？',
  '昨シーズンのB1リーグ戦でダブルダブルを最も多く記録した選手は？',
]

// 1回の質問と、各エージェントの回答（回答待ちのあいだは undefined）
type Turn = { question: string; answers: Partial<Record<AgentType, Answer>> }

// 回答にかかった時間・Claude を呼んだ回数・トークン数
function UsageLine({ usage }: { usage: Usage | null }) {
  if (!usage) return null
  return (
    <p className="mt-1.5 font-mono text-[11px] text-neutral-500">
      {usage.seconds.toFixed(1)} 秒・Claude {usage.llm_calls} 回・入力 {usage.input_tokens.toLocaleString()} / 出力{' '}
      {usage.output_tokens.toLocaleString()} トークン
    </p>
  )
}

function Loading() {
  return (
    <div className="flex w-fit items-center gap-2 rounded-lg border border-neutral-200 px-4 py-3 text-xs text-neutral-500">
      <span className="flex gap-1">
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-neutral-400" />
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-neutral-400 [animation-delay:150ms]" />
        <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-neutral-400 [animation-delay:300ms]" />
      </span>
      データを調べています
    </div>
  )
}

export default function ChatPage() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)
  const loading = turns.some((t) => AGENTS.some((a) => !t.answers[a.type]))

  // 新しい質問や回答が増えたら一番下までスクロールする
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [turns])

  // エージェントごとの会話履歴（これまでの質問と、そのエージェントの回答）
  function history(agentType: AgentType, question: string): Message[] {
    const past = turns.flatMap((t): Message[] => [
      { role: 'user', content: t.question },
      { role: 'assistant', content: t.answers[agentType]?.reply ?? '' },
    ])
    return [...past, { role: 'user', content: question }]
  }

  // 同じ質問を全エージェントに同時に送り、届いた順に表示する
  function send(text: string) {
    if (!text.trim() || loading) return
    const index = turns.length
    setTurns([...turns, { question: text, answers: {} }])
    setInput('')
    for (const a of AGENTS) {
      sendChat(a.type, history(a.type, text)).then((answer) =>
        setTurns((prev) => prev.map((t, i) => (i === index ? { ...t, answers: { ...t.answers, [a.type]: answer } } : t))),
      )
    }
  }

  return (
    <section className="flex h-[calc(100vh-9.5rem)] min-h-[480px] flex-col rounded-lg border border-neutral-200 bg-white">
      {/* エージェントの見出し */}
      <div className="grid grid-cols-2 divide-x divide-neutral-200 border-b border-neutral-200">
        {AGENTS.map((a) => (
          <div key={a.type} className="flex items-center gap-2 px-4 py-2.5">
            <span className="text-neutral-700">{a.icon}</span>
            <span className="text-sm font-semibold">{a.label}</span>
            <span className="truncate text-xs text-neutral-500">{a.description}</span>
          </div>
        ))}
      </div>

      <div className="flex-1 space-y-6 overflow-y-auto p-6">
        {/* まだ会話がないとき：質問の例 */}
        {turns.length === 0 && (
          <div className="flex h-full flex-col items-center justify-center gap-6">
            <div className="flex flex-col items-center gap-2 text-neutral-400">
              <Basketball size={32} />
              <p className="text-sm">同じ質問を2つのエージェントに送り、回答と、かかった時間・トークンを比べます</p>
            </div>
            <div className="grid w-full max-w-2xl grid-cols-1 gap-2 md:grid-cols-2">
              {EXAMPLES.map((q) => (
                <button
                  key={q}
                  onClick={() => send(q)}
                  className="rounded-md border border-neutral-200 px-4 py-3 text-left text-sm text-neutral-700 transition-colors duration-150 hover:border-neutral-950 hover:text-neutral-950"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {turns.map((t, i) => (
          <div key={i} className="space-y-3">
            <div className="flex justify-end">
              <p className="max-w-[75%] rounded-lg bg-neutral-950 px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap text-white">
                {t.question}
              </p>
            </div>
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              {AGENTS.map((a) => {
                const answer = t.answers[a.type]
                return (
                  <div key={a.type} className="min-w-0">
                    <p className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-neutral-500">
                      {a.icon}
                      {a.label}
                    </p>
                    {answer ? (
                      <>
                        <div className="markdown rounded-lg border border-neutral-200 bg-neutral-50 px-4 py-3 text-sm leading-relaxed text-neutral-900">
                          <Markdown remarkPlugins={[remarkGfm]}>{answer.reply}</Markdown>
                        </div>
                        <UsageLine usage={answer.usage} />
                        <ToolSteps steps={answer.steps} />
                      </>
                    ) : (
                      <Loading />
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* 入力欄 */}
      <div className="border-t border-neutral-200 p-4">
        <div className="flex items-center gap-2">
          <div className="flex flex-1 items-center gap-2 rounded-md border border-neutral-200 p-1.5 transition-colors duration-150 focus-within:border-neutral-950">
            <input
              className="flex-1 bg-transparent px-2 text-sm outline-none placeholder:text-neutral-400"
              placeholder="例: 宇都宮の今シーズンのホームゲームの平均入場者数は？"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !e.nativeEvent.isComposing && send(input)}
            />
            <button
              className="flex items-center gap-1.5 rounded bg-neutral-950 px-3 py-2 text-sm font-medium text-white transition-colors duration-150 hover:bg-neutral-700 disabled:opacity-40"
              onClick={() => send(input)}
              disabled={loading}
            >
              <PaperPlaneRight size={16} weight="fill" />
              送信
            </button>
          </div>
          <button
            title="新しい会話"
            className="flex h-11 w-11 items-center justify-center rounded-md border border-neutral-200 text-neutral-500 transition-colors duration-150 hover:border-neutral-950 hover:text-neutral-950 disabled:opacity-40"
            onClick={() => setTurns([])}
            disabled={loading || turns.length === 0}
          >
            <ArrowCounterClockwise size={18} />
          </button>
        </div>
      </div>
    </section>
  )
}
