export default function PageHeader({ title, description, children }) {
  return (
    <header className="flex items-center justify-between gap-4 px-8 pt-7 pb-1">
      <div>
        <h1 className="text-[26px] leading-tight font-bold tracking-tight">{title}</h1>
        {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      </div>
      <div className="print:hidden">{children}</div>
    </header>
  )
}
