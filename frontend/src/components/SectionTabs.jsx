/**
 * Big push-button tabs that split a page into sections (ARIA tabs: arrow keys move, only the selected tab is in the
 * Tab order). `sections`: [{ id, label, icon, count, unit, hint }]. The panel uses id `panel-<id>`.
 */
export default function SectionTabs({ sections, value, onChange, label }) {
  const onKeyDown = (e) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key]
    if (!step) return
    const i = sections.findIndex((s) => s.id === value)
    const next = sections[(i + step + sections.length) % sections.length].id
    onChange(next)
    document.getElementById(`tab-${next}`)?.focus()
  }
  return (
    <div role="tablist" aria-label={label} className="grid gap-4" onKeyDown={onKeyDown}
      style={{ gridTemplateColumns: `repeat(${sections.length}, minmax(0, 1fr))` }}>
      {sections.map((s) => {
        const on = s.id === value
        return (
          <button key={s.id} type="button" role="tab" id={`tab-${s.id}`} aria-selected={on} aria-controls={`panel-${s.id}`}
            tabIndex={on ? 0 : -1} onClick={() => onChange(s.id)} title={`${s.hint}: ${s.count} ${s.unit}`}
            className={`flex h-14 cursor-pointer items-center justify-center gap-2.5 rounded-xl border text-base font-semibold
              transition-[background-color,transform,box-shadow] duration-150 active:translate-y-px ${on
                ? 'border-brand bg-brand text-paper shadow-[inset_0_1px_0_rgb(255_255_255/0.2),0_4px_12px_-4px_rgb(0_0_0/0.35)]'
                : 'border-ink/12 bg-surface text-ink shadow-[0_1px_1px_rgb(0_0_0/0.06),0_2px_6px_-2px_rgb(0_0_0/0.10)] hover:-translate-y-px hover:bg-zebra active:shadow-none [&_svg]:text-brand'}`}>
            <s.icon size={20} aria-hidden="true" />
            {s.label}
            <span className={`rounded-full px-2.5 py-0.5 text-sm tabular-nums ${on ? 'bg-paper/20' : 'bg-brand-soft text-brand'}`}>
              {s.count}<span className="sr-only"> {s.unit}</span>
            </span>
          </button>
        )
      })}
    </div>
  )
}
