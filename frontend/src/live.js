import { useEffect, useState } from 'react'

// Instant updates: one server-sent-events connection per tab (opened by Layout) announces "something changed";
// pages then reload their own data through the normal API. The browser reconnects by itself after a drop.
const EVENT = 'live-update'

export function connectLive() {
  const source = new EventSource('/api/live/')
  let last = null
  source.onmessage = (e) => {
    if (last !== null && e.data !== last) window.dispatchEvent(new Event(EVENT)) // the first id is just the baseline
    last = e.data
  }
  return () => source.close()
}

/** A number that goes up on every change anywhere in the system: put it in a data-loading effect's dependencies. */
export function useLiveTick() {
  const [tick, setTick] = useState(0)
  useEffect(() => {
    const bump = () => setTick((t) => t + 1)
    window.addEventListener(EVENT, bump)
    return () => window.removeEventListener(EVENT, bump)
  }, [])
  return tick
}
