// 見出し付きのカード
import type { ReactNode } from 'react'

type Props = {
  icon: ReactNode
  title: string
  description?: string
  right?: ReactNode // 見出しの右側に置く要素（ボタンや件数など）
  children: ReactNode
}

export default function Card({ icon, title, description, right, children }: Props) {
  return (
    <section className="rounded-lg border border-neutral-200 bg-white">
      <div className="flex items-center gap-3 border-b border-neutral-200 px-4 py-3">
        <div className="flex h-8 w-8 items-center justify-center rounded-md border border-neutral-200 text-neutral-700">{icon}</div>
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold text-neutral-950">{title}</h3>
          {description && <p className="text-xs text-neutral-500">{description}</p>}
        </div>
        {right}
      </div>
      {children}
    </section>
  )
}
