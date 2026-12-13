// オントロジーページ：Neo4j のナレッジグラフ、定義書（概念・関係・指標・ルール）、オントロジー版エージェントへの入力を確認する
import { useEffect, useState } from 'react'
import { BookOpen, Graph, MagnifyingGlass, Robot, ShareNetwork, TreeStructure } from '@phosphor-icons/react'
import { fetchNeighborhood, fetchOntology, searchGraph } from '../api'
import type { GraphData, GraphSearch, Ontology } from '../api'
import Card from '../components/Card'
import GraphView from '../components/GraphView'
import PromptPanel from '../components/PromptPanel'
import ResultTable from '../components/ResultTable'
import Tabs from '../components/Tabs'

type Tab = 'graph' | 'definitions' | 'prompt'

// 探索の例（クリックするとそのノードを中心にグラフを描く）
const EXAMPLES = ['ブレックス', 'サンロッカーズ渋谷', 'アリゾナ大', 'レバンガ北海道U18', 'B1', 'ダブルダブル']

// スキーマ図での概念の位置（0〜1 の割合）。呼び名（Name）を中心に、関係が交差しにくい位置に置く
const SCHEMA_POSITIONS: Record<string, { x: number; y: number }> = {
  Name: { x: 0.45, y: 0.47 },
  Competition: { x: 0.17, y: 0.1 },
  Season: { x: 0.47, y: 0.1 },
  Division: { x: 0.76, y: 0.1 },
  Metric: { x: 0.1, y: 0.33 },
  Rule: { x: 0.1, y: 0.58 },
  Club: { x: 0.85, y: 0.48 },
  Country: { x: 0.14, y: 0.76 },
  Prefecture: { x: 0.36, y: 0.92 },
  Player: { x: 0.6, y: 0.9 },
  School: { x: 0.88, y: 0.86 },
}

// ラベル・リレーションごとの件数の一覧
function Counts({ items }: { items: { name: string; count: number }[] }) {
  return (
    <ul className="divide-y divide-neutral-100">
      {items.map((i) => (
        <li key={i.name} className="flex justify-between px-4 py-1.5">
          <span className="font-mono text-xs text-neutral-950">{i.name}</span>
          <span className="font-mono text-xs text-neutral-500 tabular-nums">{i.count.toLocaleString()}</span>
        </li>
      ))}
    </ul>
  )
}

// ナレッジグラフのタブ：スキーマ（概念どうしのつながり）と、名前で探したノードのまわり
function GraphTab({ ontology }: { ontology: Ontology }) {
  const [keyword, setKeyword] = useState('ブレックス')
  const [search, setSearch] = useState<GraphSearch | null>(null)
  const [graph, setGraph] = useState<GraphData | null>(null)

  async function handleSearch(name: string) {
    if (!name.trim()) return
    setKeyword(name)
    const result = await searchGraph(name)
    setSearch(result)
    setGraph(result.graph)
  }

  // 最初は例のノードを表示しておく
  useEffect(() => {
    handleSearch('ブレックス')
  }, [])

  const labels = Object.fromEntries(ontology.classes.map((c) => [c.name, c.label]))
  const schemaNodes = ontology.graph.nodes.map((n) => ({ id: n.label, label: `${n.count.toLocaleString()} 件`, name: `${n.label}（${labels[n.label] ?? ''}）` }))
  // 同じ2つの概念のあいだにある複数の関係は、1本の線にまとめる（例: PLAYED_FOR / TRANSFERRED_TO）
  const merged = new Map<string, { source: string; target: string; type: string; detail: string }>()
  for (const s of ontology.graph.schema) {
    const key = `${s.source}->${s.target}`
    const prev = merged.get(key)
    merged.set(key, prev
      ? { ...prev, type: `${prev.type} / ${s.type}`, detail: `${prev.detail} / ${s.count} 件` }
      : { source: s.source, target: s.target, type: s.type, detail: `${s.count} 件` })
  }
  const schemaEdges = [...merged.values()]
  const names = Object.fromEntries((graph?.nodes ?? []).map((n) => [n.id, n]))

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[280px_1fr]">
        {/* 件数 */}
        <Card icon={<Graph size={18} />} title="件数" description="Neo4j のノードとリレーション">
          <p className="px-4 pt-3 text-[11px] font-medium tracking-wider text-neutral-400 uppercase">Nodes</p>
          <Counts items={ontology.graph.nodes.map((n) => ({ name: n.label, count: n.count }))} />
          <p className="border-t border-neutral-200 px-4 pt-3 text-[11px] font-medium tracking-wider text-neutral-400 uppercase">Relationships</p>
          <Counts items={ontology.graph.relationships.map((r) => ({ name: r.type, count: r.count }))} />
        </Card>

        {/* スキーマ */}
        <Card icon={<ShareNetwork size={18} />} title="スキーマ" description="ノードのラベル（概念）どうしが、どのリレーションでつながっているか">
          <div className="p-2">
            <GraphView nodes={schemaNodes} edges={schemaEdges} positions={SCHEMA_POSITIONS} height={560} showEdgeLabels />
          </div>
        </Card>
      </div>

      {/* 名前で探して、まわりのつながりを見る */}
      <Card
        icon={<MagnifyingGlass size={18} />}
        title="ナレッジグラフを探索"
        description="呼び名で探したノードと、直接つながるノードを表示します。ノードをクリックすると、そのノードを中心に描き直します"
      >
        <div className="space-y-3 border-b border-neutral-200 p-4">
          <div className="flex gap-2">
            <input
              className="flex-1 rounded-md border border-neutral-200 px-3 py-2 text-sm outline-none placeholder:text-neutral-400 focus:border-neutral-950"
              placeholder="例: ブレックス / サンロッカーズ渋谷 / アリゾナ大 / 昨シーズン / CS"
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !e.nativeEvent.isComposing && handleSearch(keyword)}
            />
            <button
              className="rounded-md bg-neutral-950 px-4 text-sm font-medium text-white transition-colors duration-150 hover:bg-neutral-700"
              onClick={() => handleSearch(keyword)}
            >
              探す
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            <span className="text-neutral-400">例:</span>
            {EXAMPLES.map((e) => (
              <button key={e} onClick={() => handleSearch(e)} className="rounded border border-neutral-200 px-2 py-0.5 text-neutral-600 hover:border-neutral-950 hover:text-neutral-950">
                {e}
              </button>
            ))}
          </div>
          {/* 呼び名に当てはまる候補が複数あるときは選べるようにする */}
          {search && search.candidates.length > 1 && (
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <span className="text-neutral-400">候補:</span>
              {search.candidates.map((c) => (
                <button
                  key={c.id}
                  onClick={() => fetchNeighborhood(c.id).then(setGraph)}
                  className={`rounded border px-2 py-0.5 ${graph?.center === c.id ? 'border-neutral-950 bg-neutral-950 text-white' : 'border-neutral-200 text-neutral-600 hover:border-neutral-950'}`}
                >
                  {c.name}
                  <span className="ml-1 font-mono opacity-60">{c.label}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        {search && search.candidates.length === 0 && <p className="px-4 py-3 text-sm text-neutral-500">該当なし</p>}
        {graph && graph.nodes.length > 0 && (
          <>
            <div className="p-2">
              <GraphView nodes={graph.nodes} edges={graph.edges} center={graph.center} height={600} onNodeClick={(n) => fetchNeighborhood(n.id).then(setGraph)} />
            </div>
            <p className="border-t border-neutral-200 px-4 py-2 text-xs text-neutral-500">
              関係 {graph.total.toLocaleString()} 件{graph.total > graph.edges.length && `のうち ${graph.edges.length} 件を表示`}
              ・線にマウスを乗せるとリレーションの種類がわかります
            </p>
            <details className="border-t border-neutral-200">
              <summary className="cursor-pointer px-4 py-2 text-xs text-neutral-600 hover:text-neutral-950">関係の一覧（ノード -[関係]-&gt; ノード）</summary>
              <div className="max-h-[360px] overflow-y-auto">
                <table className="w-full text-xs">
                  <tbody className="divide-y divide-neutral-100">
                    {graph.edges.map((e, i) => (
                      <tr key={i}>
                        <td className="px-4 py-1.5">
                          {names[e.source]?.name}
                          <span className="ml-1.5 font-mono text-[10px] text-neutral-400">{names[e.source]?.label}</span>
                        </td>
                        <td className="px-4 py-1.5 font-mono text-neutral-950">{e.type}</td>
                        <td className="px-4 py-1.5 text-neutral-500">{e.detail}</td>
                        <td className="px-4 py-1.5">
                          {names[e.target]?.name}
                          <span className="ml-1.5 font-mono text-[10px] text-neutral-400">{names[e.target]?.label}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </>
        )}
        {search && search.resolve.rows.length > 0 && (
          <details className="border-t border-neutral-200">
            <summary className="cursor-pointer px-4 py-2 text-xs text-neutral-600 hover:text-neutral-950">
              エージェントの resolve ツールが「{keyword}」に返す結果
            </summary>
            <ResultTable columns={search.resolve.columns} rows={search.resolve.rows} />
          </details>
        )}
      </Card>
    </div>
  )
}

// 定義書のタブ：概念・関係・指標とルール
function DefinitionsTab({ ontology }: { ontology: Ontology }) {
  return (
    <div className="space-y-6">
      <Card icon={<ShareNetwork size={18} />} title="概念" description="bleague_ontology.yaml の classes（Neo4j のノードのラベル）">
        <table className="w-full text-sm">
          <tbody className="divide-y divide-neutral-100">
            {ontology.classes.map((c) => (
              <tr key={c.name}>
                <td className="w-36 px-4 py-2 align-top">
                  <p className="font-mono text-xs text-neutral-950">{c.name}</p>
                  <p className="text-xs text-neutral-500">{c.label}</p>
                </td>
                <td className="px-4 py-2 text-xs text-neutral-700">
                  {c.description}
                  {c.sql && <p className="mt-0.5 font-mono text-[11px] text-neutral-400">SQLite: {c.sql}</p>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <Card icon={<TreeStructure size={18} />} title="関係" description="bleague_ontology.yaml の relations（Neo4j のリレーション）">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <tbody className="divide-y divide-neutral-100">
              {ontology.relations.map((r) => (
                <tr key={r.name}>
                  <td className="px-4 py-2 font-mono text-xs whitespace-nowrap text-neutral-950">{r.pattern}</td>
                  <td className="px-4 py-2 text-xs whitespace-nowrap text-neutral-700">{r.label}</td>
                  <td className="px-4 py-2 text-xs text-neutral-500">{r.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card icon={<BookOpen size={18} />} title="指標とルール" description="metrics.yaml（エージェントは definition ツールで必要な分だけ参照する）">
        <div className="border-b border-neutral-200 px-4 py-3">
          <p className="mb-1.5 text-xs font-medium text-neutral-500">指定がないときの解釈</p>
          <ul className="list-disc space-y-0.5 pl-5 text-xs text-neutral-700">
            {ontology.defaults.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </div>
        <div className="divide-y divide-neutral-100">
          {ontology.concepts.map((c) => (
            <details key={c.name}>
              <summary className="flex cursor-pointer list-none items-baseline gap-3 px-4 py-2 hover:bg-neutral-50">
                <span className="w-12 shrink-0 text-[11px] text-neutral-400">{c.type === 'Metric' ? '指標' : 'ルール'}</span>
                <span className="text-sm font-medium text-neutral-950">{c.name}</span>
                <span className="truncate text-xs text-neutral-500">{c.aliases?.join('・')}</span>
              </summary>
              <div className="space-y-2 px-4 pb-3 pl-19 text-xs text-neutral-700">
                <p>{c.description}</p>
                {[c.sql, c.cypher].filter(Boolean).map((code) => (
                  <pre key={code} className="overflow-x-auto rounded bg-neutral-50 p-2 font-mono text-[11px] whitespace-pre-wrap text-neutral-800">
                    {code}
                  </pre>
                ))}
              </div>
            </details>
          ))}
        </div>
      </Card>
    </div>
  )
}

export default function OntologyPage() {
  const [tab, setTab] = useState<Tab>('graph')
  const [ontology, setOntology] = useState<Ontology | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    fetchOntology()
      .then(setOntology)
      .catch(() => setError('オントロジーを読み込めませんでした。Neo4j が起動しているか、build_graphdb を実行したか確認してください。'))
  }, [])

  return (
    <div>
      <Tabs
        tabs={[
          { value: 'graph', label: 'ナレッジグラフ', icon: <Graph size={16} /> },
          { value: 'definitions', label: '定義書', icon: <BookOpen size={16} /> },
          { value: 'prompt', label: 'オントロジー版エージェントへの入力', icon: <Robot size={16} /> },
        ]}
        value={tab}
        onChange={setTab}
      />
      {error && <p className="rounded-lg border border-neutral-950 bg-white px-4 py-3 text-sm">{error}</p>}
      {ontology && tab === 'graph' && <GraphTab ontology={ontology} />}
      {ontology && tab === 'definitions' && <DefinitionsTab ontology={ontology} />}
      {tab === 'prompt' && (
        <PromptPanel
          agentType="ontology"
          title="オントロジー版エージェントへの入力"
          notes={[
            'オントロジー版エージェントには、テーブル定義に加えて、オントロジーの概要（概念・関係・指標とルールの名前・指定がないときの解釈）を埋め込みます。質問の内容によって変わりません。',
            '指標とルールの中身（定義・SQL のひな形）や呼び名の辞書はプロンプトに入れず、エージェントが definition・resolve ツールで必要な分だけ引きます。',
          ]}
        />
      )}
    </div>
  )
}
