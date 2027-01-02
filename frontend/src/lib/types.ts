export type FieldName = 'fee' | 'deadline'
export type FieldStatus = 'correct' | 'incorrect' | 'unknown' | 'review'

export interface Scholarship {
  id: string
  code: string
  name: string
  version: number | null
  fee: number | null
  deadline: string | null
}

export interface Group {
  id: string
  code: string
  name: string
  members: { id: string; login_id: string; name: string }[]
}

export interface TreeNode {
  id: string
  message_id: string
  parent_id: string | null
  group: string | null
  sender: string | null
  kind: string
  edits: Record<string, unknown>
  text: string
  values: Record<FieldName, unknown>
  status: Partial<Record<FieldName, FieldStatus>>
  origin: Partial<Record<FieldName, string>>
  path: string[]
  review_reason: string | null
}

export interface CorrectionNote {
  id: string
  scholarship_id: string
  field: FieldName
  origin_id: string
  status: 'incorrect' | 'unknown'
  affected: string[]
  text: string
  state: 'draft' | 'approved' | 'rejected' | 'withdrawn'
  change: string
  decisions?: { action: string; created_at: string }[]
}

export interface StudentMessage {
  message_id: string
  parent_id: string | null
  scholarship_id: string | null
  group: string | null
  sender: string | null
  text: string
  values: Record<FieldName, unknown>
  status: Partial<Record<FieldName, FieldStatus>>
  notes: { id: string; field: FieldName; text: string; change: string }[]
}
