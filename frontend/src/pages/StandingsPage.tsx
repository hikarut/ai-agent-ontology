// 順位表ページ：シーズンを選んで、リーグ戦の順位を表示する
import { useEffect, useState } from 'react'
import { Trophy } from '@phosphor-icons/react'
import { fetchStandings } from '../api'
import type { Season, Standing } from '../api'
import Card from '../components/Card'

export default function StandingsPage({ seasons }: { seasons: Season[] }) {
  const [season, setSeason] = useState('')
  const [standings, setStandings] = useState<Standing[]>([])
  const selected = season || seasons[0]?.season // 未選択なら最新シーズン
  const info = seasons.find((s) => s.season === selected)

  useEffect(() => {
    if (selected) fetchStandings(selected).then(setStandings)
  }, [selected])

  return (
    <Card
      icon={<Trophy size={18} />}
      title={info ? `${info.season} ${info.division} リーグ戦` : '順位表'}
      description={info ? `${info.first_date}〜${info.last_date}・勝率 → 得失点差の順` : undefined}
      right={
        <div className="flex rounded-md border border-neutral-200 p-0.5">
          {seasons.map((s) => (
            <button
              key={s.season}
              onClick={() => setSeason(s.season)}
              className={`rounded px-3 py-1 text-xs transition-colors duration-150 ${
                s.season === selected ? 'bg-neutral-950 text-white' : 'text-neutral-600 hover:text-neutral-950'
              }`}
            >
              {s.season}
            </button>
          ))}
        </div>
      }
    >
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-neutral-200 text-right text-[11px] font-medium tracking-wider text-neutral-500 uppercase">
              <th className="px-4 py-2 text-left">#</th>
              <th className="px-4 py-2 text-left">クラブ</th>
              <th className="px-4 py-2">試合</th>
              <th className="px-4 py-2">勝</th>
              <th className="px-4 py-2">敗</th>
              <th className="px-4 py-2">勝率</th>
              <th className="px-4 py-2">得点</th>
              <th className="px-4 py-2">失点</th>
              <th className="px-4 py-2">得失点差</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 text-right font-mono tabular-nums">
            {standings.map((s) => {
              const diff = s.points_for - s.points_against
              return (
                <tr key={s.team_id} className="transition-colors duration-150 hover:bg-neutral-50">
                  <td className="px-4 py-2 text-left text-neutral-400">{s.rank}</td>
                  <td className="px-4 py-2 text-left font-sans">
                    <span className="text-neutral-950">{s.name_ja}</span>
                    <span className="ml-2 text-xs text-neutral-400">{s.short_name_ja}</span>
                  </td>
                  <td className="px-4 py-2 text-neutral-500">{s.games}</td>
                  <td className="px-4 py-2 font-semibold">{s.wins}</td>
                  <td className="px-4 py-2">{s.losses}</td>
                  <td className="px-4 py-2">{s.win_pct.toFixed(3)}</td>
                  <td className="px-4 py-2 text-neutral-500">{s.points_for}</td>
                  <td className="px-4 py-2 text-neutral-500">{s.points_against}</td>
                  <td className="px-4 py-2">{diff > 0 ? `+${diff}` : diff}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
