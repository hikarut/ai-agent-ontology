// エージェントが回答までに呼んだツール（SQL・Cypher・名前の解決・定義の参照）と結果を折りたたみで表示する
import { CaretRight, Wrench } from '@phosphor-icons/react'
import type { Step } from '../api'
import ResultTable from './ResultTable'

// ツール名 → 画面に出す名前
const TOOL_LABELS: Record<Step['tool'], string> = {
  run_sql: 'SQL',
  run_cypher: 'Cypher',
  resolve: '名前の解決',
  definition: '定義の参照',
}

export default function ToolSteps({ steps }: { steps: Step[] }) {
  if (steps.length === 0) return null
  return (
    <details className="group mt-2 rounded-md border border-neutral-200 bg-white">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 px-3 py-2 text-xs text-neutral-600 select-none hover:text-neutral-950">
        <CaretRight size={12} className="transition-transform duration-150 group-open:rotate-90" />
        <Wrench size={14} />
        呼んだツール（{steps.length} 回）
        <span className="ml-1 truncate text-neutral-400">{steps.map((s) => TOOL_LABELS[s.tool]).join(' → ')}</span>
      </summary>
      <div className="divide-y divide-neutral-200 border-t border-neutral-200">
        {steps.map((step, i) => (
          <div key={i}>
            <div className="flex items-start gap-2 bg-neutral-50 px-3 py-2">
              <span className="shrink-0 rounded border border-neutral-300 bg-white px-1.5 py-0.5 text-[10px] font-medium text-neutral-700">
                {TOOL_LABELS[step.tool]}
              </span>
              <pre className="min-w-0 flex-1 overflow-x-auto font-mono text-[11px] leading-relaxed whitespace-pre-wrap text-neutral-800">
                {step.input}
              </pre>
            </div>
            {step.error ? (
              <p className="px-3 py-2 font-mono text-[11px] text-neutral-950">エラー: {step.error}</p>
            ) : (
              <>
                <div className="max-h-56 overflow-y-auto">
                  <ResultTable columns={step.columns} rows={step.rows} />
                </div>
                <p className="px-3 py-1.5 text-[11px] text-neutral-400">
                  {step.row_count} 行{step.row_count > step.rows.length && `（先頭 ${step.rows.length} 行を表示）`}
                </p>
              </>
            )}
          </div>
        ))}
      </div>
    </details>
  )
}
