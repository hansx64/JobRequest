import LookupManager from '../components/LookupManager'

export default function Departments() {
  return (
    <LookupManager title="Departments" noun="department" endpoint="/departments/"
      description="Offices that send requests. They appear in the request form and in reports."
      fields={[
        { key: 'name', label: 'Name', required: true },
        { key: 'code', label: 'Code', required: true, hint: 'Short code for reports, e.g. REG.' },
      ]} />
  )
}
