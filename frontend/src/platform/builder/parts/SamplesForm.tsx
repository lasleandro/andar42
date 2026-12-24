import { useLocale } from '../../../localeContext'
import { message } from '../../../messages'
import type { Palette } from '../../../services/builder'
import { Add, Group, Remove, Text } from './fields'

// The synthetic objects of a template (`samples/objects.yaml`, roadmap WB3 step 6): a table per declared type, one
// row per object, which must validate against its type. A simulation starts from samples like these.

export type Samples = Record<string, Record<string, unknown>[]>

/** The value as its attribute's range holds it: a number or a flag as such, anything else as text. */
function typed(range: string | undefined, text: string): unknown {
  if (range === 'number' && text.trim() !== '' && Number.isFinite(Number(text))) return Number(text)
  if (range === 'flag' && (text === 'true' || text === 'false')) return text === 'true'
  return text
}

export default function SamplesForm({ value, palette, onChange }: { value: Samples; palette: Palette | null; onChange: (value: Samples) => void }) {
  const { locale } = useLocale()
  return <div className="flex flex-col gap-4">
    {(palette?.types ?? []).map(type => {
      const rows = value[type.key] ?? []
      const names = (type.attributes ?? []).map(a => a.name)
      const rangeOf = (name: string) => type.attributes?.find(a => a.name === name)?.range
      const put = (index: number, name: string, text: string) =>
        onChange({ ...value, [type.key]: rows.map((row, i) => i === index ? { ...row, [name]: typed(rangeOf(name), text) } : row) })
      return <Group key={type.key} title={type.key}>
        {rows.map((row, index) => <div key={index} className="grid items-end gap-2" style={{ gridTemplateColumns: `repeat(${names.length}, minmax(0, 1fr)) auto` }}>
          {names.map(name => <Text key={name} label={name} value={row[name] === undefined ? '' : String(row[name])} onChange={text => put(index, name, text)} />)}
          <Remove label={message(locale, 'admin.builder.form.removeRow', { n: index + 1 })} onClick={() => onChange({ ...value, [type.key]: rows.filter((_, i) => i !== index) })} />
        </div>)}
        <Add label={message(locale, 'admin.builder.form.addRow')} onClick={() => onChange({ ...value, [type.key]: [...rows, {}] })} />
      </Group>
    })}
  </div>
}
