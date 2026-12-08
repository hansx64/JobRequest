export default function PageHeader({ title, description, children }) {
  return (
    <header className="flex items-center justify-between gap-4 border-b border-line bg-surface px-8 py-5">
      <div>
        <h1 className="text-xl font-semibold">{title}</h1>
        {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      </div>
      <div className="print:hidden">{children}</div>
    </header>
  )
}
