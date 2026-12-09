import { useEffect, useRef, useState } from 'react'

const POP = [{ transform: 'scale(1)' }, { transform: 'scale(1.3)', offset: 0.35 }, { transform: 'scale(1)' }]

/** Sidebar count badge: pops and rolls to the new number when `count` changes, shrinks away when `show` turns off. */
export default function UnreadBadge({ count, show }) {
  const el = useRef(null)
  const prev = useRef(count)
  const [old, setOld] = useState(null) // the number rolling out: { value, up }

  useEffect(() => {
    if (count === prev.current) return
    setOld({ value: prev.current, up: count > prev.current })
    prev.current = count
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      el.current?.animate(POP, { duration: 420, easing: 'cubic-bezier(.3, 1.4, .6, 1)' })
    }
  }, [count])

  const dir = old?.up ? 'up' : 'down'
  return (
    <span ref={el} aria-hidden="true"
      className={`ml-auto inline-grid h-5 min-w-5 place-items-center overflow-hidden rounded-full bg-danger px-1.5 text-xs font-semibold
        text-paper tabular-nums transition-[scale,opacity] duration-200 ease-out ${show ? 'scale-100' : 'scale-0 opacity-0'}`}>
      {old && <span key={`out-${count}`} className={`col-start-1 row-start-1 roll-out-${dir}`}
        onAnimationEnd={() => setOld(null)}>{old.value}</span>}
      <span key={count} className={`col-start-1 row-start-1 ${old ? `roll-in-${dir}` : ''}`}>{count}</span>
    </span>
  )
}
