// RDB ページ：SQLite のテーブル（定義と中身）と、RDB版エージェントへの入力を確認する
import { useEffect, useState } from 'react'
import { Database, FileText, Robot, Rows, Table as TableIcon } from '@phosphor-icons/react'
import { fetchRows, fetchTables } from '../api'
import type { SqlResult, Table } from '../api'
import Card from '../components/Card'
import PromptPanel from '../components/PromptPanel'
import ResultTable from '../components/ResultTable'
import Tabs from '../components/Tabs'

const SAMPLE_ROWS = 50 // 表示する行数

type Tab = 'tables' | 'prompt'

export default function RdbPage() {
  const [tab, setTab] = useState<Tab>('tables')
  const [tables, setTables] = useState<Table[]>([])
  const [selected, setSelected] = useState('clubs')
  const [rows, setRows] = useState<SqlResult | null>(null)
  const table = tables.find((t) => t.name === selected)

  useEffect(() => {
    fetchTables().then(setTables)
  }, [])

  // テーブルを切り替えたら中身を取得し直す
  useEffect(() => {
    fetchRows(selected, SAMPLE_ROWS).then(setRows)
  }, [selected])

  return (
    <div>
      <Tabs
        tabs={[
          { value: 'tables', label: 'テーブル', icon: <TableIcon size={16} /> },
          { value: 'prompt', label: 'RDB版エージェントへの入力', icon: <Robot size={16} /> },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === 'tables' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-[340px_1fr]">
            {/* テーブル一覧 */}
            <Card icon={<Database size={18} />} title="テーブル" description="SQLite（data/rdb/bleague.db）">
              <ul className="divide-y divide-neutral-100">
                {tables.map((t) => (
                  <li key={t.name}>
                    <button
                      onClick={() => setSelected(t.name)}
                      className={`w-full px-4 py-3 text-left transition-colors duration-150 ${
                        t.name === selected ? 'bg-neutral-950 text-white' : 'hover:bg-neutral-50'
                      }`}
                    >
                      <span className="flex items-baseline justify-between">
                        <span className="font-mono text-sm">{t.name}</span>
                        <span className={`font-mono text-xs ${t.name === selected ? 'text-neutral-300' : 'text-neutral-400'}`}>
                          {t.row_count.toLocaleString()} 行
                        </span>
                      </span>
                      <span className={`mt-0.5 block text-xs ${t.name === selected ? 'text-neutral-300' : 'text-neutral-500'}`}>
                        {t.comment}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </Card>

            {/* 選んだテーブルのカラム定義 */}
            <Card icon={<FileText size={18} />} title={`${selected} のカラム`} description={table?.comment}>
              <div className="max-h-[480px] overflow-y-auto">
                <table className="w-full text-sm">
                  <tbody className="divide-y divide-neutral-100">
                    {table?.columns.map((c) => (
                      <tr key={c.name}>
                        <td className="w-48 px-4 py-2 font-mono text-xs text-neutral-950">{c.name}</td>
                        <td className="w-20 px-4 py-2 font-mono text-[11px] text-neutral-400">{c.type}</td>
                        <td className="px-4 py-2 text-xs text-neutral-600">{c.comment}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>

          {/* 選んだテーブルの中身 */}
          <Card icon={<Rows size={18} />} title={`${selected} の中身`} description={`先頭 ${SAMPLE_ROWS} 行`}>
            <div className="max-h-[560px] overflow-y-auto">{rows && <ResultTable columns={rows.columns} rows={rows.rows} />}</div>
          </Card>
        </div>
      )}

      {tab === 'prompt' && (
        <PromptPanel
          agentType="rdb"
          title="RDB版エージェントへの入力"
          notes={[
            'RDB版エージェントには、全テーブルの定義（schema.sql のコメント付き）をまとめてプロンプトに埋め込みます。テーブルの選択や質問の内容によって変わりません。',
            'エージェントは、この定義だけを頼りに自分で SQL を書きます（run_sql ツール）。クラブの愛称・指標の定義・ルールなどの知識は渡していません。',
          ]}
        />
      )}
    </div>
  )
}
