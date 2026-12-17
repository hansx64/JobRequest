import { FileDown, RotateCcw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import api from '../api'
import { useAuth } from '../auth'
import PageHeader from '../components/PageHeader'

const thisMonth = () => new Date().toLocaleDateString('en-CA').slice(0, 7) // YYYY-MM in local time
const DAYS = Array.from({ length: 31 }, (_, i) => i + 1) // the form always has 31 rows
const BULLET = '➢ '

/** The form's values, filled from the server: name, position and one bullet per job on the day it was done. */
function fromServer(data) {
  const lines = Object.fromEntries(data.days.map((d) => [d.day, d.lines]))
  const texts = DAYS.map((d) => (lines[d] ? lines[d].map((l) => BULLET + l).join('\n') : BULLET))
  return {
    base: texts, // the server's text per day, to tell the user's edits from days they left alone
    lastName: data.last_name, firstName: data.first_name, middleName: data.middle_name, position: data.position, place: 'ICT Unit', rate: '', period: '', rendered: '', absent: '',
    signer: '', approver: '', approverPosition: '',
    rows: texts.map((text) => ({ amIn: '', amOut: '', pmIn: '', pmOut: '', text })),
  }
}

/** IT personnel: the HR office's accomplishment form (MPSU-HRM-F-030), pre-filled from their returned job forms.
 *  The page is the preview: every blank can be edited in place, then saved as PDF from the print window.
 *  Edits are saved to the person's account per month until reset; this browser only holds what isn't saved yet. */
export default function AccomplishmentReport() {
  const { user } = useAuth()
  const [month, setMonth] = useState(thisMonth)
  const [form, setForm] = useState(null)
  const [error, setError] = useState('')
  const [saveState, setSaveState] = useState('')
  const key = `accomplishment-report:${user.id}:${month}`
  const url = `/reports/accomplishment/?month=${month}`
  const unsaved = useRef(null) // the newest edits not sent yet: { key, url, json }
  const timer = useRef(null)
  const canSave = useRef(false) // a server not updated yet has no drafts: edits then stay in this browser

  const save = () => {
    clearTimeout(timer.current)
    const u = unsaved.current
    if (!u || !canSave.current) return
    unsaved.current = null
    api.put(u.url, { form: JSON.parse(u.json) }).then(() => {
      if (localStorage.getItem(u.key) === u.json) localStorage.removeItem(u.key)
      setSaveState('Saved.')
    }).catch(() => setSaveState('Couldn’t save just now. Your edits are kept on this PC and saved when you open this report again.'))
  }

  const load = () => {
    // shortcut: edits left in this browser win over the account's; compare times if people switch PCs mid-edit a lot
    const local = localStorage.getItem(key)
    let live = true // a reply for a month the user already left is dropped
    setForm(local ? JSON.parse(local) : null)
    setSaveState('')
    api.get(url).then((r) => {
      if (!live) return
      canSave.current = 'draft' in r.data
      if (local) unsaved.current ??= { key, url, json: local }
      save()
      const fresh = fromServer(r.data)
      // A saved draft keeps the user's edits; days they never changed take the server's latest jobs.
      setForm((edited) => {
        const draft = edited ?? r.data.draft
        return !draft ? fresh : {
          ...draft, base: fresh.base,
          rows: draft.rows.map((row, i) => (row.text === (draft.base?.[i] ?? BULLET) ? { ...row, text: fresh.base[i] } : row)),
        }
      })
      setError('')
    }).catch((err) => live && setError(err.response?.data?.month || 'Couldn’t load the report.'))
    return () => { live = false; save() }
  }
  useEffect(load, [key]) // eslint-disable-line react-hooks/exhaustive-deps

  const update = (next) => {
    const json = JSON.stringify(next)
    setForm(next)
    localStorage.setItem(key, json)
    unsaved.current = { key, url, json }
    if (canSave.current) setSaveState('Saving…')
    clearTimeout(timer.current)
    timer.current = setTimeout(save, 800)
  }
  const set = (k) => (e) => update({ ...form, [k]: e.target.value })
  const setRow = (i, k) => (e) => update({ ...form, rows: form.rows.map((r, j) => (j === i ? { ...r, [k]: e.target.value } : r)) })
  const reset = async () => {
    clearTimeout(timer.current)
    unsaved.current = null
    try {
      if (canSave.current) await api.delete(url)
    } catch {
      setSaveState('Couldn’t reset. Try again.')
      return
    }
    localStorage.removeItem(key)
    load()
  }

  const download = () => {
    const title = document.title
    document.title = `accomplishment-report-${month}` // the PDF's suggested file name
    window.print()
    document.title = title
  }

  return (
    <>
      <div className="print:hidden">
        <PageHeader title="Accomplishment report"
          description="Your HR accomplishment form, with the daily accomplishments filled in from your returned job forms. Click any blank to edit it, then download it as PDF. Your edits are saved to your account, and only you can see them." />
        <div className="flex flex-wrap items-end gap-3 px-2 pt-5 sm:px-6">
          <div>
            <label htmlFor="ar-month" className="label">Month</label>
            <input id="ar-month" type="month" className="input w-auto" value={month} max={thisMonth()} required
              onChange={(e) => e.target.value && setMonth(e.target.value)} />
          </div>
          <button type="button" className="btn btn-primary" onClick={download} disabled={!form}>
            <FileDown size={16} aria-hidden="true" /> Download PDF
          </button>
          <button type="button" className="btn btn-secondary" onClick={reset} disabled={!form}>
            <RotateCcw size={16} aria-hidden="true" /> Reset to filled-in data
          </button>
          <p className="basis-full text-sm text-muted">
            Edits are saved for each month as you type. In the print window, choose “Save as PDF” and long bond (8.5 × 13 in) paper.
          </p>
          <p role="status" className="min-h-5 basis-full text-sm font-medium">{saveState}</p>
        </div>
        {error && <p role="alert" className="field-error px-2 sm:px-6 pt-3">{error}</p>}
        {!form && !error && <p className="px-2 pt-3 sm:px-6 text-sm text-muted" role="status">Loading…</p>}
      </div>

      {/* paper-size sheet: on a small screen only the sheet scrolls sideways */}
      {form && <div className="overflow-x-auto print:overflow-visible"><Sheet form={form} set={set} setRow={setRow} /></div>}
    </>
  )
}

function Sheet({ form, set, setRow }) {
  const cell = 'border border-black px-[3pt]'
  return (
    <article className="hr-form-sheet it-form mx-auto my-6 flex min-h-[13in] w-[8.5in] flex-col bg-white px-[0.5in] py-[0.35in] text-[10pt] leading-tight text-black shadow-sm print:m-0 print:min-h-0 print:w-auto print:p-0 print:shadow-none">
      <img src="/hr-form-header.png" alt="Republic of the Philippines, Mountain Province State University" className="block h-auto w-full" />

      <p className="mt-[4pt] text-[8pt]">(This JOP Form1 should be accomplished in <b>three copies</b> - (One copy COA, Accounting and HRMO) to be submitted at the HR Office <b>every first working day</b> of the month.)</p>

      <div className="mt-[10pt] flex items-end gap-[6pt]">
        <span>Name:</span>
        <span className="relative grid w-[3.3in] grid-cols-[1.2fr_1.1fr_1fr] border-b border-black">
          <input className="hr-blank bare" aria-label="Family name" value={form.lastName} onChange={set('lastName')} />
          <input className="hr-blank bare" aria-label="First name" value={form.firstName} onChange={set('firstName')} />
          <input className="hr-blank bare" aria-label="Middle name" value={form.middleName} onChange={set('middleName')} />
          {/* each label sits under its own box */}
          <span className="absolute top-full left-0 grid w-full grid-cols-[1.2fr_1.1fr_1fr] text-[9.5pt] italic" aria-hidden="true">
            <span>(Family Name</span><span>First Name</span><span>Middle Name)</span>
          </span>
        </span>
        <span className="ml-[0.3in]">Position:</span>
        <input className="hr-blank flex-1 font-bold" aria-label="Position" value={form.position} onChange={set('position')} />
      </div>
      <div className="mt-[20pt] flex items-end gap-[6pt]">
        <span>Place of Assignment:</span>
        <input className="hr-blank w-[3.5in]" aria-label="Place of assignment" value={form.place} onChange={set('place')} />
        <span className="ml-[0.2in]">Rate per Month:</span>
        <input className="hr-blank flex-1" aria-label="Rate per month" value={form.rate} onChange={set('rate')} />
      </div>
      <div className="flex items-end gap-[6pt]">
        <span>Period:</span>
        <input className="hr-blank bare flex-1" aria-label="Period" value={form.period} onChange={set('period')} />
      </div>

      <h1 className="mt-[6pt] text-center text-[11pt] font-bold">CERTIFICATION OF SERVICE RENDERED AND ACCOMPLISHMENT</h1>
      <p className="text-center text-[8pt] font-bold">(Contracted Personnel)</p>
      <p className="mt-[8pt]">TO WHOM IT MAY CONCERN:</p>
      <p className="mt-[8pt] indent-[0.35in]">This is to certify that I have rendered services for the following dates:</p>

      <table className="mt-[2pt] w-full table-fixed border-collapse">
        <colgroup>
          <col className="w-[0.78in]" /><col className="w-[0.66in]" /><col className="w-[0.74in]" />
          <col className="w-[0.72in]" /><col className="w-[0.6in]" /><col />
        </colgroup>
        <thead>
          <tr className="font-bold">
            <th scope="col" className={cell}>DATES</th>
            <th scope="colgroup" colSpan={2} className={cell}>AM</th>
            <th scope="colgroup" colSpan={2} className={cell}>PM</th>
            <th scope="col" className={cell}>DAILY ACCOMPLISHMENTS</th>
          </tr>
        </thead>
        <tbody>
          {form.rows.map((r, i) => (
            <tr key={i} className="align-top">
              <th scope="row" className={`${cell} text-center font-bold`}>{i + 1}</th>
              {[['amIn', 'AM in'], ['amOut', 'AM out'], ['pmIn', 'PM in'], ['pmOut', 'PM out']].map(([k, l]) => (
                <td key={k} className={`${cell} px-0`}>
                  <input className="hr-blank bare w-full text-center" aria-label={`Day ${i + 1} ${l}`} value={r[k]} onChange={setRow(i, k)} />
                </td>
              ))}
              <td className={cell}>
                <textarea className="hr-blank bare" rows={1} aria-label={`Day ${i + 1} daily accomplishments`} value={r.text} onChange={setRow(i, 'text')} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="flex items-end gap-[6pt]">
        <span>Total No. of days rendered:</span>
        <input className="hr-blank bare w-[1.5in]" aria-label="Total number of days rendered" value={form.rendered} onChange={set('rendered')} />
      </div>
      <div className="flex items-end gap-[6pt]">
        <span>Total days absent:</span>
        <input className="hr-blank bare w-[1.5in]" aria-label="Total days absent" value={form.absent} onChange={set('absent')} />
      </div>

      <div className="mt-[16pt] w-[3in]">
        <input className="hr-blank w-full border-b-2 text-center" aria-label="Your printed name over the signature line" value={form.signer} onChange={set('signer')} />
        <p className="mt-[2pt] pl-[3pt]">SIGNATURE OVER PRINTED NAME</p>
      </div>
      <p className="mt-[10pt]">APPROVED:</p>
      <div className="ml-[1.1in] w-[3in]">
        <input className="hr-blank bare w-full" aria-label="Approver's printed name" value={form.approver} onChange={set('approver')} />
        <p>SIGNATURE OVER PRINTED NAME</p>
      </div>
      <div className="mt-[6pt] flex items-end gap-[6pt]">
        <span>Position/Designation:</span>
        <input className="hr-blank bare flex-1" aria-label="Approver's position or designation" value={form.approverPosition} onChange={set('approverPosition')} />
      </div>

      <footer className="mt-auto pt-[8pt] text-[9pt] italic print:fixed print:bottom-0 print:left-0">{/* on paper: the page footer, like Word's */}
        <p>MPSU-HRM-F-030/03/December 20, 2024</p>
        <p>Page <b>1</b> of <b>1</b></p>
      </footer>
    </article>
  )
}
