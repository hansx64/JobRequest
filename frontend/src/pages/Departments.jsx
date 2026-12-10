import LookupManager from '../components/LookupManager'

export default function Departments() {
  return (
    <LookupManager title="Offices" noun="office" endpoint="/departments/"
      description="Offices and units that send job requests. They appear in the request form and in reports."
      fields={[
        { key: 'name', label: 'Name', required: true },
        { key: 'code', label: 'Code', required: true, hint: 'Short code for reports, e.g. REG.' },
      ]} />
  )
}
