// One live connection shared by all of this browser's tabs. Browsers allow about 6 connections per site over plain
// http, so one per tab would leave none for loading pages.
const tabs = new Set()
let source = null
let last = null

function connect() {
  source?.close()
  source = new EventSource('/api/live/')
  source.onmessage = (e) => {
    if (last !== null && e.data !== last) tabs.forEach((tab) => tab.postMessage('changed')) // the first id is just the baseline
    last = e.data
  }
}

self.onconnect = ({ ports: [tab] }) => {
  tabs.add(tab)
  connect() // again for each tab: after a new sign-in, the connection must belong to the new login
  tab.onmessage = () => { // the tab signed out or left the app
    tabs.delete(tab)
    if (!tabs.size) source.close()
  }
}
