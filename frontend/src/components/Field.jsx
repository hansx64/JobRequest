/** Labelled input, select or textarea with its error (or hint) wired up for screen readers. */
export default function Field({ id, label, error, hint, as: Tag = 'input', className = '', children, ...props }) {
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined
  return (
    <div className={className}>
      <label htmlFor={id} className="label">
        {label}
        {props.required && <span className="text-danger" aria-hidden="true"> *</span>}
      </label>
      <Tag id={id} className={Tag === 'textarea' ? 'input h-auto py-2' : 'input'} aria-invalid={!!error}
        aria-describedby={describedBy} {...props}>
        {children}
      </Tag>
      {error ? <p id={`${id}-error`} className="field-error">{error}</p>
        : hint && <p id={`${id}-hint`} className="hint">{hint}</p>}
    </div>
  )
}
