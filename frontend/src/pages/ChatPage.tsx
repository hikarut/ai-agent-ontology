// エージェントに質問ページ：B.LEAGUE のデータについて質問し、回答と実行した SQL を表示する
import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { ArrowCounterClockwise, Basketball, PaperPlaneRight } from '@phosphor-icons/react'
import { sendChat } from '../api'
import type { ChatItem } from '../api'
import SqlSteps from '../components/SqlSteps'

// 質問の例（クリックするとそのまま送信する）
const EXAMPLES = [
  '2025-26シーズンのB1リーグ戦で最も勝率が高かったクラブは？',
  '2026-27シーズンの得点ランキング上位5人を教えて',
  'サンロッカーズ渋谷の2025-26シーズンの成績は？',
  '2026-27シーズンに延長戦になった試合は何試合？',
]

export default function ChatPage() {
  const [items, setItems] = useState<ChatItem[]>([])
  const [loading, setLoading] = useState(false)
  const [input, setInput] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  // 新しい発言が増えたら一番下までスクロールする
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [items, loading])

  async function send(text: string) {
    if (!text.trim() || loading) return
    const history: ChatItem[] = [...items, { role: 'user', content: text }]
    setItems(history)
    setInput('')
    setLoading(true)
    // バックエンドには会話の文章だけを送る（SQL の記録は画面表示用）
    const { reply, steps } = await sendChat(history.map(({ role, content }) => ({ role, content })))
    setItems([...history, { role: 'assistant', content: reply, steps }])
    setLoading(false)
  }

  return (
    <section className="flex h-[calc(100vh-9.5rem)] min-h-[480px] flex-col rounded-lg border border-neutral-200 bg-white">
      <div className="flex-1 space-y-5 overflow-y-auto p-6">
        {/* まだ会話がないとき：質問の例 */}
        {items.length === 0 && (
          <div className="flex h-full flex-col items-center justify-center gap-6">
            <div className="flex flex-col items-center gap-2 text-neutral-400">
              <Basketball size={32} />
              <p className="text-sm">B.LEAGUE のクラブ・選手・試合について質問してみましょう</p>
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

        {items.map((m, i) =>
          m.role === 'user' ? (
            <div key={i} className="flex justify-end">
              <p className="max-w-[75%] rounded-lg bg-neutral-950 px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap text-white">
                {m.content}
              </p>
            </div>
          ) : (
            <div key={i} className="max-w-[90%]">
              <div className="markdown rounded-lg border border-neutral-200 bg-neutral-50 px-4 py-3 text-sm leading-relaxed text-neutral-900">
                <Markdown remarkPlugins={[remarkGfm]}>{m.content}</Markdown>
              </div>
              <SqlSteps steps={m.steps ?? []} />
            </div>
          ),
        )}

        {/* 返答待ちのアニメーション */}
        {loading && (
          <div className="flex w-fit items-center gap-2 rounded-lg border border-neutral-200 px-4 py-3 text-xs text-neutral-500">
            <span className="flex gap-1">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-neutral-400" />
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-neutral-400 [animation-delay:150ms]" />
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-neutral-400 [animation-delay:300ms]" />
            </span>
            データを調べています
          </div>
        )}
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
            onClick={() => setItems([])}
            disabled={loading || items.length === 0}
          >
            <ArrowCounterClockwise size={18} />
          </button>
        </div>
      </div>
    </section>
  )
}
