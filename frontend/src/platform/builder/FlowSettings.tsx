import { useState } from 'react'
import { SlidersHorizontal } from 'lucide-react'
import { Button } from '../../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../../components/ui/dialog'
import { Input } from '../../components/ui/input'
import { useLocale } from '../../localeContext'
import { message } from '../../messages'
import type { FlowContent, Palette } from '../../services/builder'
import { Field } from '../../ui/controls'
import { Add, Choice, Remove, Text } from './parts/fields'

/** The value types a flow's input may have: the scalars and a reference to each kernel and declared type. */
export function inputTypes(palette: Palette | null): string[] {
  const types = [...(palette?.grammar?.kernel_types ?? []), ...(palette?.types ?? []).map(type => type.key)]
  return [...(palette?.grammar?.value_types ?? []), ...[...new Set(types)].map(type => `ref<${type}>`)]
}

/** The flow's own settings, beside its steps: its title and the inputs a run starts with (the intake flow takes the
 * entry, `entry: ref<entry>`; a flow called from another takes what the calling step gives it). Saved together. */
export default function FlowSettings({ flow, palette, onSave, onClose }: {
  flow: FlowContent; palette: Palette | null; onSave: (flow: FlowContent) => Promise<boolean>; onClose: () => void
}) {
  const { locale } = useLocale()
  const [title, setTitle] = useState(flow.title ?? '')
  const [inputs, setInputs] = useState<[string, string][]>(Object.entries(flow.inputs ?? {}))
  const put = (index: number, row: [string, string]) => setInputs(inputs.map((item, i) => i === index ? row : item))
  const kept = inputs.map(([name, type]) => [name.trim(), type] as [string, string]).filter(([name]) => name)
  const save = async () => { if (await onSave({ ...flow, title: title.trim(), inputs: Object.fromEntries(kept) })) onClose() }

  return <Dialog open onOpenChange={open => { if (!open) onClose() }}>
    <DialogContent closeLabel={message(locale, 'admin.builder.closeFlowSettings')} className="max-w-2xl">
      <div className="flex items-center gap-3">
        <span className="studio-icon is-large"><SlidersHorizontal size={22} aria-hidden="true" /></span>
        <div className="min-w-0">
          <DialogTitle>{message(locale, 'admin.builder.flowSettings')}</DialogTitle>
          <DialogDescription><code>{flow.id}</code> · {message(locale, 'admin.builder.flowSettingsLead')}</DialogDescription>
        </div>
      </div>
      <Text label={message(locale, 'admin.builder.field.title')} value={title} onChange={setTitle} />
      <fieldset className="flex flex-col gap-2"><legend className="mb-1 text-xs font-bold text-navy">{message(locale, 'admin.builder.flowInputs')}</legend>
        {inputs.length === 0 && <p className="text-sm text-ink-muted">{message(locale, 'admin.builder.flowNoInputs')}</p>}
        {inputs.map(([name, type], index) => <div key={index} className="grid items-end gap-2 sm:grid-cols-[1fr_1fr_auto]">
          <Field label={message(locale, 'admin.builder.form.name')}><Input value={name} pattern="[a-z](_?[a-z0-9])*"
            onChange={event => put(index, [event.target.value, type])} /></Field>
          <Choice label={message(locale, 'admin.builder.form.range')} value={type} options={inputTypes(palette)} onChange={next => put(index, [name, next])} />
          <Remove label={message(locale, 'admin.builder.form.removeOf', { name: name || String(index + 1) })} onClick={() => setInputs(inputs.filter((_, i) => i !== index))} />
        </div>)}
        <Add label={message(locale, 'admin.builder.addFlowInput')} onClick={() => setInputs([...inputs, ['', 'text']])} />
      </fieldset>
      <div className="flex gap-2">
        <Button disabled={!title.trim()} onClick={() => void save()}>{message(locale, 'admin.save')}</Button>
        <Button variant="outline" onClick={onClose}>{message(locale, 'shared.dialog.cancel')}</Button>
      </div>
    </DialogContent>
  </Dialog>
}
