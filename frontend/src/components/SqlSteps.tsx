// エージェントが回答までに実行した SQL と、その結果を折りたたみで表示する
import { CaretRight, Database } from '@phosphor-icons/react'
import type { Step } from '../api'
import ResultTable from './ResultTable'

export default function SqlSteps({ steps }: { steps: Step[] }) {
  if (steps.length === 0) return null
  return (
    <details className="group mt-2 rounded-md border border-neutral-200 bg-white">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 px-3 py-2 text-xs text-neutral-600 select-none hover:text-neutral-950">
        <CaretRight size={12} className="transition-transform duration-150 group-open:rotate-90" />
        <Database size={14} />
        実行した SQL（{steps.length} 回）
      </summary>
      <div className="divide-y divide-neutral-200 border-t border-neutral-200">
        {steps.map((step, i) => (
          <div key={i}>
            <pre className="overflow-x-auto bg-neutral-50 px-3 py-2 font-mono text-[11px] leading-relaxed whitespace-pre-wrap text-neutral-800">
              {step.sql}
            </pre>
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
