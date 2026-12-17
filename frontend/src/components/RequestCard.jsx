import { Printer, User } from 'lucide-react'
import { Link } from 'react-router'
import { STATUS_LABELS, stage } from '../api'
import StatusBadge, { STATUS_STYLES } from './StatusBadge'

const TOUCH = window.matchMedia('(hover: none)').matches // nothing to hover with: show the details right away

/**
 * Job request card. At rest: a status-tinted tile with the control number, the client and the status.
 * On hover or keyboard focus the tile shrinks to a corner avatar and the details slide in (CSS: .jcard in index.css).
 * The whole card is one link to the request; the print button sits above it.
 */
export default function RequestCard({ job, canPrint, place }) {
  const cut = job.tracking_no.lastIndexOf('-') // ICT26-0001: prefix with year, then the number
  const { who, note, when } = stage(job)
  return (
    <article className="jcard panel" data-open={TOUCH || undefined}>
      <Link to={`/requests/${job.id}`} className="jcard-link"
        aria-label={`${place ? `Number ${place} in the queue, ` : ''}${job.tracking_no}, ${job.client_name}, ${STATUS_LABELS[job.status]}${who ? `, with ${who}` : ''}, ${when}`} />
      {place && <span className="jcard-place" aria-hidden="true">#{place}</span>}

      <div className={`jcard-tile ${STATUS_STYLES[job.status]}`} aria-hidden="true">
        <span className="text-[11px] font-medium opacity-80">{job.tracking_no.slice(0, cut)}</span>
        <span className="text-[28px] leading-none font-bold tabular-nums">{job.tracking_no.slice(cut + 1)}</span>
      </div>
      <div className="jcard-name" aria-hidden="true">
        <p className="truncate leading-5 font-semibold">{job.client_name}</p>
        <p className="jcard-d text-xs leading-4 font-medium text-brand tabular-nums" style={{ '--d': '300ms' }}>{job.tracking_no}</p>
      </div>
      <div className="jcard-rest" aria-hidden="true"><StatusBadge status={job.status} /></div>

      <div className="jcard-details" aria-hidden="true">
        <div className="jcard-d" style={{ '--d': '340ms' }}><StatusBadge status={job.status} /></div>
        <p className="jcard-d truncate text-sm text-muted" style={{ '--d': '380ms' }}>
          {job.category_names.join(', ')} · {job.department_name}
        </p>
        {who && (
          <p className="jcard-d flex items-center gap-1.5 truncate text-sm font-medium" style={{ '--d': '420ms' }}>
            <User size={14} className="shrink-0 text-muted" aria-hidden="true" /><span className="truncate">{who}</span>
          </p>
        )}
        <p className={`jcard-d text-sm ${who ? 'line-clamp-1' : 'line-clamp-2'}`} style={{ '--d': '460ms' }}>{note ? `Recommendation: ${note}` : job.description}</p>
      </div>
      <div className="jcard-foot">
        <p className="jcard-d text-xs text-muted" style={{ '--d': '530ms' }} aria-hidden="true">
          {when}
        </p>
        {canPrint && (
          <Link to={`/requests/${job.id}/print`} className="jcard-d btn btn-secondary relative z-10 px-2.5" style={{ '--d': '600ms' }}
            aria-label={`Print form for ${job.tracking_no}`}>
            <Printer size={16} aria-hidden="true" />
          </Link>
        )}
      </div>
    </article>
  )
}
