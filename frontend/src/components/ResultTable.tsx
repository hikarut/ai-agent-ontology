// SQL の結果（カラム名と行）を表で表示する
type Props = { columns: string[]; rows: unknown[][] }

// 小数は長くなりすぎないよう3桁に丸める
function format(value: unknown): string {
  if (value === null || value === undefined) return 'NULL'
  if (typeof value === 'number' && !Number.isInteger(value)) return String(Math.round(value * 1000) / 1000)
  return String(value)
}

export default function ResultTable({ columns, rows }: Props) {
  return (
    <div className="overflow-x-auto">
      <table className="text-xs">
        <thead>
          <tr className="border-b border-neutral-200 text-left">
            {columns.map((c) => (
              <th key={c} className="px-3 py-2 font-mono font-medium whitespace-nowrap text-neutral-500">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-neutral-100">
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((v, j) => (
                <td
                  key={j}
                  className={`px-3 py-1.5 whitespace-nowrap ${typeof v === 'number' ? 'text-right font-mono tabular-nums' : ''} ${
                    v === null ? 'text-neutral-300' : 'text-neutral-800'
                  }`}
                >
                  {format(v)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
