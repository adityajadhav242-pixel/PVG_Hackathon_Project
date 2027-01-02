import dagre from '@dagrejs/dagre'
import { useEffect, useMemo, useState } from 'react'
import { Background, Controls, ReactFlow, type Edge, type Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '../lib/api'
import type { Scholarship, TreeNode } from '../lib/types'

type TreeResponse = {
  scholarship: { id: string; code: string; name: string }
  nodes: TreeNode[]
  edges: Edge[]
  review: string[]
}

function nodeStatus(node: TreeNode) {
  if (node.review_reason) return 'review'
  if (Object.values(node.status).includes('incorrect')) return 'incorrect'
  if (Object.values(node.status).includes('unknown')) return 'unknown'
  return 'correct'
}

function statusIcon(status: string) {
  if (status === 'incorrect') return '×'
  if (status === 'unknown') return '?'
  if (status === 'review') return '!'
  return '✓'
}

function layoutNodes(messages: TreeNode[], edges: Edge[]): Node[] {
  const graph = new dagre.graphlib.Graph()
  graph.setDefaultEdgeLabel(() => ({}))
  graph.setGraph({ rankdir: 'TB', nodesep: 32, ranksep: 60 })
  messages.forEach((message) => graph.setNode(message.message_id, { width: 230, height: 94 }))
  edges.forEach((edge) => {
    if (graph.hasNode(edge.source) && graph.hasNode(edge.target)) graph.setEdge(edge.source, edge.target)
  })
  dagre.layout(graph)
  return messages.map((message) => {
    const point = graph.node(message.message_id)
    const status = nodeStatus(message)
    const summary = message.review_reason
      ? 'Review'
      : `Fee ${message.status.fee ?? '—'} · Date ${message.status.deadline ?? '—'}`
    return {
      id: message.message_id,
      position: { x: point.x - 115, y: point.y - 47 },
      data: {
        label: (
          <div className={`tree-node ${message.kind === 'official' ? 'official' : ''} status-${status}`}>
            <div className="tree-node-heading">
              <span>{message.message_id}{message.kind === 'official' ? ' · Official' : ''}</span>
              <span className={`status-icon status-${status}`} aria-label={status}>
                {statusIcon(status)}
              </span>
            </div>
            <p>{message.group ?? message.kind} · {message.sender ?? 'Office'}</p>
            <p>{summary}</p>
          </div>
        ),
      },
      draggable: false,
      selectable: true,
    }
  })
}

export function TreePage() {
  const queryClient = useQueryClient()
  const [scholarshipId, setScholarshipId] = useState('')
  const [filter, setFilter] = useState('all')
  const scholarships = useQuery({
    queryKey: ['scholarships'],
    queryFn: () => api<Scholarship[]>('/api/scholarships'),
  })
  useEffect(() => {
    if (!scholarshipId && scholarships.data?.length) setScholarshipId(scholarships.data[0].id)
  }, [scholarshipId, scholarships.data])
  const tree = useQuery({
    queryKey: ['tree', scholarshipId],
    queryFn: () => api<TreeResponse>(`/api/tree/${scholarshipId}`),
    enabled: Boolean(scholarshipId),
  })

  useEffect(() => {
    const events = new EventSource('/api/stream')
    events.addEventListener('tree_changed', () => {
      void queryClient.invalidateQueries({ queryKey: ['tree', scholarshipId] })
      void queryClient.invalidateQueries({ queryKey: ['notes'] })
    })
    events.onerror = () => {
      events.close()
      toast.error('Live updates disconnected. Refresh the page to reconnect.')
    }
    return () => events.close()
  }, [queryClient, scholarshipId])

  const counts = useMemo(() => {
    const rows = tree.data?.nodes ?? []
    return {
      incorrect: rows.filter((node) => nodeStatus(node) === 'incorrect').length,
      unknown: rows.filter((node) => nodeStatus(node) === 'unknown').length,
      review: rows.filter((node) => nodeStatus(node) === 'review').length,
    }
  }, [tree.data])
  const visible = (tree.data?.nodes ?? []).filter((node) => filter === 'all' || nodeStatus(node) === filter)
  const visibleIds = new Set(visible.map((node) => node.message_id))
  const edges = (tree.data?.edges ?? []).filter(
    (edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target),
  )
  const nodes = useMemo(() => layoutNodes(visible, edges), [visible, edges])
  const simulator = useMutation<{ detail: string }, Error, 'start' | 'pause' | 'reset'>({
    mutationFn: (action: 'start' | 'pause' | 'reset') =>
      api<{ detail: string }>(`/api/simulator/${action}`, { method: 'POST' }),
    onSuccess: (result) => {
      toast.success(result.detail)
      void queryClient.invalidateQueries({ queryKey: ['settings'] })
      void queryClient.invalidateQueries({ queryKey: ['tree'] })
    },
    onError: (error) => toast.error(error.message),
  })

  return (
    <>
      <div className="page-heading">
        <div><h1>Scholarship message tree</h1><p>Trace each field back to the message that changed it.</p></div>
        <div className="form-actions">
          <select
            aria-label="Select scholarship"
            className="input"
            value={scholarshipId}
            onChange={(event) => setScholarshipId(event.target.value)}
          >
            {(scholarships.data ?? []).map((item) => (
              <option key={item.id} value={item.id}>{item.code} · {item.name}</option>
            ))}
          </select>
        </div>
      </div>
      <div className="metric-row" aria-label="Message status counts">
        <div className="metric"><strong>{counts.incorrect}</strong><span>Incorrect messages</span></div>
        <div className="metric"><strong>{counts.unknown}</strong><span>Unknown details</span></div>
        <div className="metric"><strong>{counts.review}</strong><span>In review</span></div>
      </div>
      <section className="panel">
        <div className="page-heading" style={{ marginBottom: 14 }}>
          <div className="filter-row" aria-label="Filter tree">
            {['all', 'incorrect', 'unknown', 'review'].map((status) => (
              <button
                type="button"
                key={status}
                className={`filter-chip ${filter === status ? 'active' : ''}`}
                onClick={() => setFilter(status)}
              >
                {status === 'all' ? 'All messages' : status[0].toUpperCase() + status.slice(1)}
              </button>
            ))}
          </div>
          <div className="form-actions">
            <button type="button" className="button button-secondary button-small" onClick={() => simulator.mutate('start')}>
              Start
            </button>
            <button type="button" className="button button-secondary button-small" onClick={() => simulator.mutate('pause')}>
              Pause
            </button>
            <button type="button" className="button button-danger button-small" onClick={() => simulator.mutate('reset')}>
              Reset demo
            </button>
          </div>
        </div>
        {tree.isLoading ? <p className="empty-state">Loading the tree…</p> : null}
        {tree.isError ? <p className="error-text">{tree.error.message}</p> : null}
        {tree.data && tree.data.nodes.length === 0 ? (
          <div className="empty-state"><strong>No messages yet</strong>Publish an office notice to start a tree.</div>
        ) : null}
        {tree.data && tree.data.nodes.length > 0 && (
          <div className="tree-panel" role="region" aria-label="Scholarship message tree">
            <ReactFlow nodes={nodes} edges={edges} fitView fitViewOptions={{ padding: 0.18 }} nodesConnectable={false}>
              <Background color="#dce2e9" gap={22} />
              <Controls />
            </ReactFlow>
          </div>
        )}
        {tree.data?.review.length ? (
          <div className="panel review-tray">
            <strong>Review items</strong>
            <p className="muted">{tree.data.review.join(', ')}</p>
          </div>
        ) : null}
      </section>
    </>
  )
}
