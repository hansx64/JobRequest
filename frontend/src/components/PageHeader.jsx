export default function PageHeader({ title, description, children }) {
  return (
    <header className="flex items-center justify-between gap-4 px-2 pt-5 pb-1 max-sm:flex-col max-sm:items-start max-sm:gap-3 sm:px-6">
      <div>
        <h1 className="text-[26px] leading-tight font-bold tracking-tight">{title}</h1>
        {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      </div>
      <div className="empty:hidden print:hidden">{children}</div>
    </header>
  )
}
