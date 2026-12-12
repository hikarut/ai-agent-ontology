import { useEffect, useState } from 'react'
import { fetchSeasons } from './api'
import type { Season } from './api'
import Sidebar, { MENU } from './components/Sidebar'
import type { Page } from './components/Sidebar'
import ChatPage from './pages/ChatPage'
import DataPage from './pages/DataPage'
import StandingsPage from './pages/StandingsPage'

export default function App() {
  const [page, setPage] = useState<Page>('chat')
  const [seasons, setSeasons] = useState<Season[]>([])
  const current = MENU.find((m) => m.page === page)!

  // 起動時に収録シーズンを取得
  useEffect(() => {
    fetchSeasons().then(setSeasons)
  }, [])

  return (
    <div className="flex h-screen bg-neutral-50 font-sans text-neutral-950 antialiased">
      {/* 左: サイドメニュー */}
      <Sidebar page={page} onPageChange={setPage} seasons={seasons} />

      {/* 右: メイン画面 */}
      <main className="flex min-w-0 flex-1 flex-col overflow-y-auto">
        <header className="sticky top-0 z-10 border-b border-neutral-200 bg-white/90 px-8 py-4 backdrop-blur">
          <h1 className="text-base font-semibold tracking-tight">{current.label}</h1>
          <p className="text-xs text-neutral-500">{current.description}</p>
        </header>

        {/* ページを切り替えても会話が消えないよう、全ページを置いて表示だけを切り替える */}
        <div className="flex-1 p-8">
          <div className={page === 'chat' ? 'h-full' : 'hidden'}>
            <ChatPage />
          </div>
          <div className={page === 'standings' ? '' : 'hidden'}>
            <StandingsPage seasons={seasons} />
          </div>
          <div className={page === 'data' ? '' : 'hidden'}>
            <DataPage />
          </div>
        </div>
      </main>
    </div>
  )
}
