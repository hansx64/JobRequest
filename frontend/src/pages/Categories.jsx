import LookupManager from '../components/LookupManager'

export default function Categories() {
  return (
    <LookupManager title="Services" noun="service" endpoint="/categories/"
      description="Kinds of ICT work the office offers. They appear in the request form and in reports."
      fields={[
        { key: 'name', label: 'Name', required: true },
        { key: 'description', label: 'Description' },
      ]} />
  )
}
