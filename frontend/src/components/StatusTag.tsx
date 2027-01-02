import type { FieldStatus } from '../lib/types'

const words: Record<FieldStatus, string> = {
  correct: 'Correct',
  incorrect: 'Incorrect',
  unknown: 'Unknown',
  review: 'Review',
}

const marks: Record<FieldStatus, string> = {
  correct: '✓',
  incorrect: '×',
  unknown: '?',
  review: '!',
}

export function StatusTag({ status }: { status: FieldStatus }) {
  return (
    <span className="status-label">
      <span className={`status-icon status-${status}`} aria-hidden="true">{marks[status]}</span>
      {words[status]}
    </span>
  )
}
