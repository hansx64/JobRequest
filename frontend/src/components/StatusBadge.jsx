import { STATUS_LABELS } from '../api'

const STYLES = {
  PENDING_APPROVAL: 'bg-st-pending-bg text-st-pending',
  APPROVED: 'bg-st-approved-bg text-st-approved',
  DISAPPROVED: 'bg-st-disapproved-bg text-st-disapproved',
  ASSIGNED: 'bg-st-assigned-bg text-st-assigned',
  IN_PROGRESS: 'bg-st-progress-bg text-st-progress',
  COMPLETED: 'bg-st-completed-bg text-st-completed',
  FOR_RECOMMENDATION: 'bg-st-recommend-bg text-st-recommend',
  CLOSED_UNRESOLVED: 'bg-st-unresolved-bg text-st-unresolved',
  CANCELLED: 'bg-st-cancelled-bg text-st-cancelled',
}

export { STYLES as STATUS_STYLES }

export default function StatusBadge({ status }) {
  return (
    <span className={`badge ${STYLES[status]}`}>
      <span className="size-1.5 rounded-full bg-current" aria-hidden="true" />
      {STATUS_LABELS[status]}
    </span>
  )
}
