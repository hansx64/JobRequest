import { Printer } from 'lucide-react'
import { Link } from 'react-router'
import { STATUS_LABELS, stage } from '../api'
import StatusBadge, { STATUS_STYLES } from './StatusBadge'

/** One job request as a list row (the list view of RequestCard). The whole row links to the request. */
export default function RequestRow({ job, canPrint, place }) {
  const cut = job.tracking_no.lastIndexOf('-')
  const { who, note, when } = stage(job)
  return (
    <li className="relative grid grid-cols-[3rem_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1.5 md:grid-cols-[3rem_minmax(10rem,1.2fr)_minmax(0,2fr)_10rem_10rem_2.75rem] md:gap-4 px-4 py-3 transition-colors hover:bg-brand-soft has-[a:focus-visible]:bg-brand-soft">
      <Link to={`/requests/${job.id}`} className="absolute inset-0 focus-visible:outline-offset-[-3px]"
        title={`${job.client_name}, ${job.department_name}\n${job.category_names.join(', ')}\n${job.description}`}
        aria-label={`${place ? `Number ${place} in the queue, ` : ''}${job.tracking_no}, ${job.client_name}, ${STATUS_LABELS[job.status]}${who ? `, with ${who}` : ''}, ${when}`} />
      <div className={`grid size-12 place-items-center rounded-lg leading-none ${STATUS_STYLES[job.status]}`} aria-hidden="true">
        <span className="text-[15px] font-bold tabular-nums">{job.tracking_no.slice(cut + 1)}</span>
      </div>
      <div className="min-w-0" aria-hidden="true">
        <p className="truncate font-semibold">
          {place && <span className="mr-1.5 rounded-full bg-ink/[0.06] px-1.5 py-0.5 text-xs font-semibold text-muted tabular-nums">#{place}</span>}
          {job.client_name}
        </p>
        <p className="truncate text-sm text-muted"><span className="font-medium text-brand tabular-nums">{job.tracking_no}</span> · {job.department_name}</p>
      </div>
      <div className="min-w-0 max-md:col-span-2 max-md:col-start-2" aria-hidden="true">
        <p className="truncate text-sm font-medium">{job.category_names.join(', ')}</p>
        <p className="truncate text-sm text-muted">{note ? `Recommendation: ${note}` : job.description}</p>
      </div>
      <div className="min-w-0 max-md:col-span-2 max-md:col-start-2" aria-hidden="true">
        <StatusBadge status={job.status} />
        {who && <p className="mt-1 truncate text-xs text-muted">{who}</p>}
      </div>
      <p className="truncate text-sm text-muted tabular-nums max-md:col-span-2 max-md:col-start-2" aria-hidden="true">{when}</p>
      {canPrint ? (
        <Link to={`/requests/${job.id}/print`} className="btn btn-ghost relative z-10 px-2.5 max-md:col-start-3 max-md:row-start-1" aria-label={`Print form for ${job.tracking_no}`}>
          <Printer size={16} aria-hidden="true" />
        </Link>
      ) : <span className="max-md:hidden" />}
    </li>
  )
}
