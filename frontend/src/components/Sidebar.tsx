// 左側のサイドメニュー：ページを切り替え、収録データの範囲を表示する
import type { ReactNode } from 'react'
import { Basketball, ChatCircleDots, Table, Trophy } from '@phosphor-icons/react'
import type { Season } from '../api'

export type Page = 'chat' | 'standings' | 'data'

// メニューのリンク
export const MENU: { page: Page; label: string; description: string; icon: ReactNode }[] = [
  { page: 'chat', label: 'エージェントに質問', description: 'B.LEAGUE のデータについて、AI エージェントが SQL で調べて答えます', icon: <ChatCircleDots size={18} /> },
  { page: 'standings', label: '順位表', description: 'リーグ戦（チャンピオンシップを除く）の順位。エージェントの回答の答え合わせに使えます', icon: <Trophy size={18} /> },
  { page: 'data', label: 'データ確認', description: 'SQLite のテーブルの中身と、エージェントに渡しているプロンプト', icon: <Table size={18} /> },
]

type Props = { page: Page; onPageChange: (page: Page) => void; seasons: Season[] }

export default function Sidebar({ page, onPageChange, seasons }: Props) {
  return (
    <aside className="flex h-screen w-64 shrink-0 flex-col border-r border-neutral-200 bg-white">
      {/* ロゴ */}
      <div className="flex items-center gap-3 p-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-md bg-neutral-950 text-white">
          <Basketball size={20} weight="bold" />
        </div>
        <div>
          <p className="text-sm font-semibold tracking-tight text-neutral-950">B.LEAGUE Agent</p>
          <p className="text-xs text-neutral-500">データ分析エージェント</p>
        </div>
      </div>

      {/* メニュー */}
      <p className="px-5 pb-2 text-[11px] font-medium tracking-wider text-neutral-400 uppercase">Menu</p>
      <nav className="space-y-0.5 px-3 pb-4">
        {MENU.map((m) => (
          <button
            key={m.page}
            onClick={() => onPageChange(m.page)}
            className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors duration-150 ${
              page === m.page ? 'bg-neutral-950 text-white' : 'text-neutral-600 hover:bg-neutral-100 hover:text-neutral-950'
            }`}
          >
            {m.icon}
            {m.label}
          </button>
        ))}
      </nav>

      {/* 収録データの範囲 */}
      <div className="mt-auto border-t border-neutral-200 p-5">
        <p className="pb-3 text-[11px] font-medium tracking-wider text-neutral-400 uppercase">Data</p>
        <ul className="space-y-3">
          {seasons.map((s) => (
            <li key={s.season}>
              <p className="flex items-baseline justify-between text-sm text-neutral-950">
                {s.season}
                <span className="text-xs text-neutral-500">{s.division}</span>
              </p>
              <p className="font-mono text-[11px] text-neutral-500">
                {s.games} 試合・〜{s.last_date}
              </p>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-[11px] leading-relaxed text-neutral-400">出典: B.LEAGUE 公式サイト</p>
      </div>
    </aside>
  )
}
