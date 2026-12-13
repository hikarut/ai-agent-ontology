// ノードとリレーションを SVG で描くグラフ（ライブラリ不使用）
// - center を指定したとき：中心のノードのまわりに、つながるノードを種類ごとに放射状に並べる
// - positions を指定したとき：決めた位置に置く（スキーマ図など、ノードが決まっているとき）
import { useMemo, useState } from 'react'

export type GraphNode = { id: string; label: string; name: string }
export type GraphEdge = { source: string; target: string; type: string; detail?: string }

type Props = {
  nodes: GraphNode[]
  edges: GraphEdge[]
  center?: string // 中央に置いて黒で強調するノード
  positions?: Record<string, { x: number; y: number }> // ノードの位置（0〜1 の割合）
  height?: number
  showEdgeLabels?: boolean // リレーション名を線の上に表示する（ノードが少ないとき向け）
  onNodeClick?: (node: GraphNode) => void
}

const WIDTH = 900

function layout(nodes: GraphNode[], height: number, center?: string, positions?: Props['positions']) {
  const pos = new Map<string, { x: number; y: number }>()
  const cx = WIDTH / 2
  const cy = height / 2
  if (positions) {
    // 位置が決まっていないノードは、右端に縦に並べる
    let extra = 0
    for (const n of nodes) {
      const p = positions[n.id]
      pos.set(n.id, p ? { x: p.x * WIDTH, y: p.y * height } : { x: WIDTH - 60, y: 40 + 60 * extra++ })
    }
    return pos
  }
  // 中心のまわりに、種類（label）ごとにまとめて楕円状に並べる。多いときは内側と外側の2重にする
  const others = nodes.filter((n) => n.id !== center).sort((a, b) => a.label.localeCompare(b.label) || a.name.localeCompare(b.name))
  const twoRings = others.length > 18
  others.forEach((n, i) => {
    const angle = (2 * Math.PI * i) / others.length - Math.PI / 2
    const outer = !twoRings || i % 2 === 0
    const rx = outer ? WIDTH / 2 - 90 : WIDTH / 2 - 220
    const ry = outer ? height / 2 - 45 : height / 2 - 140
    pos.set(n.id, { x: cx + rx * Math.cos(angle), y: cy + ry * Math.sin(angle) })
  })
  if (center) pos.set(center, { x: cx, y: cy })
  return pos
}

export default function GraphView({ nodes, edges, center, positions, height = 520, showEdgeLabels = false, onNodeClick }: Props) {
  const pos = useMemo(() => layout(nodes, height, center, positions), [nodes, height, center, positions])
  const [hover, setHover] = useState<string | null>(null)

  // マウスを乗せたノードと、そのノードにつながる線だけを強調する
  const active = (e: GraphEdge) => hover === null || e.source === hover || e.target === hover

  return (
    <svg viewBox={`0 0 ${WIDTH} ${height}`} className="w-full select-none">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#a3a3a3" />
        </marker>
      </defs>

      {edges.map((e, i) => {
        const a = pos.get(e.source)
        const b = pos.get(e.target)
        if (!a || !b) return null
        if (e.source === e.target) {
          // 自分自身へのリレーション（例: Division -[SUCCEEDED_BY]-> Division）は、ノードの右側に小さな輪で描く
          return (
            <g key={i} opacity={active(e) ? 1 : 0.15}>
              <path d={`M ${a.x + 9} ${a.y - 6} C ${a.x + 70} ${a.y - 45}, ${a.x + 70} ${a.y + 45}, ${a.x + 11} ${a.y + 6}`} fill="none" stroke="#a3a3a3" markerEnd="url(#arrow)">
                <title>{`${e.type}${e.detail ? ` (${e.detail})` : ''}`}</title>
              </path>
              {showEdgeLabels && (
                <text x={a.x + 58} y={a.y + 4} textAnchor="start" fontSize="10" fill="#737373" fontFamily="JetBrains Mono, monospace">
                  {e.type}
                </text>
              )}
            </g>
          )
        }
        // 矢印がノードの円に重ならないよう、終点を少し手前にする
        const d = Math.hypot(b.x - a.x, b.y - a.y) || 1
        const r = e.target === center ? 16 : 9
        const tx = b.x - ((b.x - a.x) / d) * (r + 2)
        const ty = b.y - ((b.y - a.y) / d) * (r + 2)
        return (
          <g key={i} opacity={active(e) ? 1 : 0.15}>
            <line x1={a.x} y1={a.y} x2={tx} y2={ty} stroke="#a3a3a3" markerEnd="url(#arrow)">
              <title>{`${e.type}${e.detail ? ` (${e.detail})` : ''}`}</title>
            </line>
            {(showEdgeLabels || hover !== null) && active(e) && (
              <text x={(a.x + b.x) / 2} y={(a.y + b.y) / 2 - 4} textAnchor="middle" fontSize="10" fill="#737373" fontFamily="JetBrains Mono, monospace">
                {e.type}
              </text>
            )}
          </g>
        )
      })}

      {nodes.map((n) => {
        const p = pos.get(n.id)!
        const isCenter = n.id === center
        const dim = hover !== null && hover !== n.id && !edges.some((e) => active(e) && (e.source === n.id || e.target === n.id))
        return (
          <g
            key={n.id}
            opacity={dim ? 0.2 : 1}
            className={onNodeClick ? 'cursor-pointer' : ''}
            onClick={() => onNodeClick?.(n)}
            onMouseEnter={() => setHover(n.id)}
            onMouseLeave={() => setHover(null)}
          >
            <circle cx={p.x} cy={p.y} r={isCenter ? 16 : 9} fill={isCenter ? '#0a0a0a' : '#fff'} stroke="#0a0a0a" strokeWidth={isCenter ? 0 : 1.5} />
            <text x={p.x} y={p.y - (isCenter ? 34 : 24)} textAnchor="middle" fontSize="9" fill="#a3a3a3" fontFamily="JetBrains Mono, monospace">
              {n.label}
            </text>
            <text x={p.x} y={p.y - (isCenter ? 21 : 13)} textAnchor="middle" fontSize={isCenter ? 13 : 11} fontWeight={isCenter ? 600 : 400} fill="#171717">
              {n.name.length > 16 ? `${n.name.slice(0, 15)}…` : n.name}
            </text>
          </g>
        )
      })}
    </svg>
  )
}
