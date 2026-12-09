import { Printer } from 'lucide-react'
import { Link } from 'react-router'
import { STATUS_LABELS, since } from '../api'
import Priority from './Priority'
import StatusBadge, { STATUS_STYLES } from './StatusBadge'

/**
 * Job request card. At rest: a status-tinted tile with the tracking number, the client and the status.
 * On hover or keyboard focus the tile shrinks to a corner avatar and the details slide in (CSS: .jcard in index.css).
 * The whole card is one link to the request; the print button sits above it.
 */
export default function RequestCard({ job, canPrint }) {
  const [, year, seq] = job.tracking_no.split('-')
  return (
    <article className="jcard panel">
      <Link to={`/requests/${job.id}`} className="jcard-link"
        aria-label={`${job.tracking_no}, ${job.client_name}, ${STATUS_LABELS[job.status]}`} />

      <div className={`jcard-tile ${STATUS_STYLES[job.status]}`} aria-hidden="true">
        <span className="text-[11px] font-medium opacity-80">ICT-{year}</span>
        <span className="text-[28px] leading-none font-bold tabular-nums">{seq}</span>
      </div>
      <div className="jcard-name" aria-hidden="true">
        <p className="truncate leading-5 font-semibold">{job.client_name}</p>
        <p className="jcard-d text-xs leading-4 font-medium text-brand tabular-nums" style={{ '--d': '300ms' }}>{job.tracking_no}</p>
      </div>
      <div className="jcard-rest" aria-hidden="true"><StatusBadge status={job.status} /></div>

      <div className="jcard-details" aria-hidden="true">
        <div className="jcard-d flex items-center justify-between gap-2 text-xs" style={{ '--d': '340ms' }}>
          <StatusBadge status={job.status} />
          <Priority value={job.priority} />
        </div>
        <p className="jcard-d truncate text-sm text-muted" style={{ '--d': '380ms' }}>
          {job.category_name} · {job.department_name}
        </p>
        <p className="jcard-d line-clamp-2 text-sm" style={{ '--d': '460ms' }}>{job.description}</p>
      </div>
      <div className="jcard-foot">
        <p className="jcard-d text-xs text-muted" style={{ '--d': '530ms' }} aria-hidden="true">
          Encoded {since(job.created_at)} ago
        </p>
        {canPrint && (
          <Link to={`/requests/${job.id}/print`} className="jcard-d btn btn-secondary relative z-10 h-8 px-2" style={{ '--d': '600ms' }}
            aria-label={`Print form for ${job.tracking_no}`}>
            <Printer size={16} aria-hidden="true" />
          </Link>
        )}
      </div>
    </article>
  )
}
