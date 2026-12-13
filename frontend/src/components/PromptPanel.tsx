// エージェントに渡しているシステムプロンプトと、その作り方の説明
import { useEffect, useState } from 'react'
import { FileText, Info } from '@phosphor-icons/react'
import { fetchAgentPrompt } from '../api'
import type { AgentType } from '../api'
import Card from './Card'

type Props = { agentType: AgentType; title: string; notes: string[] }

export default function PromptPanel({ agentType, title, notes }: Props) {
  const [prompt, setPrompt] = useState('')

  useEffect(() => {
    fetchAgentPrompt(agentType).then(setPrompt)
  }, [agentType])

  return (
    <div className="space-y-6">
      {/* プロンプトの作り方（質問やテーブルの選択によらず共通であること） */}
      <div className="flex gap-3 rounded-lg border border-neutral-200 bg-white px-4 py-3">
        <Info size={18} className="mt-0.5 shrink-0 text-neutral-500" />
        <ul className="space-y-1 text-sm text-neutral-700">
          {notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </div>
      <Card
        icon={<FileText size={18} />}
        title={title}
        description="システムプロンプト（どの質問でも同じものを渡す）"
        right={<span className="font-mono text-xs text-neutral-400">{prompt.length.toLocaleString()} 文字</span>}
      >
        <pre className="max-h-[640px] overflow-auto p-4 font-mono text-xs leading-relaxed whitespace-pre-wrap text-neutral-700">{prompt}</pre>
      </Card>
    </div>
  )
}
