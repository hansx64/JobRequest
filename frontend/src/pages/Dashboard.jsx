import { Inbox } from 'lucide-react'
import { useAuth } from '../auth'
import PageHeader from '../components/PageHeader'

export default function Dashboard() {
  const { user } = useAuth()
  return (
    <>
      <PageHeader title="Dashboard" description={`Signed in as ${user.full_name || user.username}`} />
      <div className="p-8">
        <div className="panel flex flex-col items-center px-6 py-16 text-center">
          <Inbox size={32} className="text-muted" aria-hidden="true" />
          <h2 className="mt-3 font-semibold">No job requests yet</h2>
          <p className="mt-1 max-w-sm text-sm text-muted">
            Job requests and their status counts will appear here once request encoding is set up.
          </p>
        </div>
      </div>
    </>
  )
}
