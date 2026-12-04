import { useCallback, useEffect, useMemo } from 'react';
import ReactFlow, { Background, Handle, MarkerType, Position, ReactFlowProvider, useEdgesState, useNodesState, useReactFlow, type Node, type NodeProps } from 'reactflow';
import 'reactflow/dist/style.css';
import { Download, Maximize, RotateCcw, ZoomIn, ZoomOut, Link2 } from 'lucide-react';
import { Button } from '@/components/common/Button';
import { cn } from '@/utils/cn';
import type { ArchComponent, ArchEdge, NodeKind } from '@/types';

interface NodeData { label: string; kind: NodeKind; evidence: string[]; showEvidence: boolean }
export const kindStyle: Record<NodeKind, { label: string; cls: string }> = {
  application: { label: 'Application', cls: 'border-blue-300 bg-blue-50' },
  api: { label: 'API', cls: 'border-indigo-300 bg-indigo-50' },
  database: { label: 'Database', cls: 'border-slate-400 bg-slate-100' },
  security: { label: 'Security', cls: 'border-red-300 bg-red-50' },
  compliance: { label: 'Compliance control', cls: 'border-teal/60 bg-teal/10' },
  external: { label: 'External user', cls: 'border-amber-300 bg-amber-50' },
};

function ArchNode({ data, selected }: NodeProps<NodeData>) {
  return (
    <div className={cn('w-44 rounded-lg border-2 px-3 py-2 text-left shadow-card', kindStyle[data.kind].cls, selected && 'ring-2 ring-brand ring-offset-2')}>
      <Handle type="target" position={Position.Left} className="!bg-slate-400" /><Handle type="source" position={Position.Right} className="!bg-slate-400" />
      <p className="text-[10px] font-medium text-muted">{kindStyle[data.kind].label}</p>
      <p className="text-xs font-semibold leading-tight text-ink">{data.label}</p>
      {data.showEvidence && <p className="mt-1 flex items-center gap-1 text-[10px] text-brand"><Link2 className="h-3 w-3" aria-hidden />{data.evidence.length ? data.evidence.join(', ') : 'No evidence linked'}</p>}
    </div>
  );
}
const nodeTypes = { arch: ArchNode };

function Inner({ components, edges, selectedId, onSelect, showEvidence }: { components: ArchComponent[]; edges: ArchEdge[]; selectedId: string | null; onSelect: (id: string | null) => void; showEvidence: boolean }) {
  const initialNodes = useMemo<Node<NodeData>[]>(() => components.map((c) => ({ id: c.id, type: 'arch', position: { x: c.x, y: c.y }, data: { label: c.label, kind: c.kind, evidence: c.evidenceIds, showEvidence } })), [components, showEvidence]);
  const initialEdges = useMemo(() => edges.map((e) => ({ id: e.id, source: e.source, target: e.target, label: e.label, markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: '#64748B' }, labelStyle: { fontSize: 10 } })), [edges]);
  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [rfEdges, , onEdgesChange] = useEdgesState(initialEdges);
  const rf = useReactFlow();
  useEffect(() => { setNodes((ns) => ns.map((n) => ({ ...n, data: { ...n.data, showEvidence } }))); }, [showEvidence, setNodes]);
  const reset = useCallback(() => { setNodes(initialNodes); setTimeout(() => rf.fitView({ padding: 0.15 }), 50); }, [initialNodes, setNodes, rf]);
  const exportJson = () => {
    const blob = new Blob([JSON.stringify({ nodes: nodes.map((n) => ({ id: n.id, label: n.data.label, kind: n.data.kind, position: n.position })), edges }, null, 2)], { type: 'application/json' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'lexforge-architecture.json'; a.click(); URL.revokeObjectURL(a.href);
  };
  return (
    <div className="card relative h-[560px] overflow-hidden">
      <div className="absolute left-3 top-3 z-10 flex flex-wrap gap-1 rounded-md border border-line bg-white p-1 shadow-card" role="toolbar" aria-label="Canvas controls">
        <Button size="sm" variant="ghost" aria-label="Zoom in" onClick={() => rf.zoomIn()}><ZoomIn className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" aria-label="Zoom out" onClick={() => rf.zoomOut()}><ZoomOut className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" aria-label="Fit view" onClick={() => rf.fitView({ padding: 0.15 })}><Maximize className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" aria-label="Reset layout" onClick={reset}><RotateCcw className="h-4 w-4" /></Button>
        <Button size="sm" variant="ghost" aria-label="Export diagram as JSON" onClick={exportJson}><Download className="h-4 w-4" /></Button>
      </div>
      <ReactFlow nodes={nodes.map((n) => ({ ...n, selected: n.id === selectedId }))} edges={rfEdges} onNodesChange={onNodesChange} onEdgesChange={onEdgesChange} nodeTypes={nodeTypes}
        onNodeClick={(_, n) => onSelect(n.id)} onPaneClick={() => onSelect(null)} fitView fitViewOptions={{ padding: 0.15 }} minZoom={0.3} proOptions={{ hideAttribution: true }}>
        <Background color="#CBD5E1" gap={20} />
      </ReactFlow>
    </div>
  );
}

export function ArchitectureCanvas(props: { components: ArchComponent[]; edges: ArchEdge[]; selectedId: string | null; onSelect: (id: string | null) => void; showEvidence: boolean }) {
  return <ReactFlowProvider><Inner {...props} /></ReactFlowProvider>;
}
