import LookupManager from '../components/LookupManager'

export default function Categories() {
  return (
    <LookupManager title="Categories" noun="category" endpoint="/categories/"
      description="Kinds of ICT work. They appear in the request form and in reports."
      fields={[
        { key: 'name', label: 'Name', required: true },
        { key: 'description', label: 'Description' },
      ]} />
  )
}
