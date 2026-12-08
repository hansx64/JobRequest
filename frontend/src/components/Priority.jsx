import { PRIORITY_LABELS } from '../api'

export default function Priority({ value }) {
  const urgent = value === 'URGENT' || value === 'HIGH'
  return <span className={urgent ? 'font-semibold text-danger' : ''}>{PRIORITY_LABELS[value]}</span>
}
