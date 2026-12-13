// ページ内のタブ（「データ」と「エージェントへの入力」などを切り替える）
import type { ReactNode } from 'react'

type Props<T extends string> = {
  tabs: { value: T; label: string; icon: ReactNode }[]
  value: T
  onChange: (value: T) => void
}

export default function Tabs<T extends string>({ tabs, value, onChange }: Props<T>) {
  return (
    <div className="mb-6 flex gap-1 border-b border-neutral-200">
      {tabs.map((t) => (
        <button
          key={t.value}
          onClick={() => onChange(t.value)}
          className={`-mb-px flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm transition-colors duration-150 ${
            t.value === value ? 'border-neutral-950 font-medium text-neutral-950' : 'border-transparent text-neutral-500 hover:text-neutral-950'
          }`}
        >
          {t.icon}
          {t.label}
        </button>
      ))}
    </div>
  )
}
