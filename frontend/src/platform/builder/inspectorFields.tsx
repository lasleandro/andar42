import { useEffect, useState, type KeyboardEvent } from 'react'
import { Input } from '../../components/ui/input'
import { NativeSelect } from '../../components/ui/native-select'
import { Field } from '../../ui/controls'

// The inspector's fields, shared by its parts (the node's own fields, a decision's conditions).

/** A text field that commits on Enter or when it loses focus: one save per edit, not per key. */
export function CommitInput({ label, value, onCommit, list, pattern }:
  { label: string; value: string; onCommit: (text: string) => void; list?: string; pattern?: string }) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  const commit = () => { if (text !== value) onCommit(text) }
  const onKey = (event: KeyboardEvent<HTMLInputElement>) => { if (event.key === 'Enter') commit() }
  return <Field label={label}><Input value={text} list={list} pattern={pattern} onChange={event => setText(event.target.value)}
    onBlur={commit} onKeyDown={onKey} /></Field>
}

export function Select({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (value: string) => void }) {
  const known = options.some(([key]) => key === value)
  return <Field label={label}><NativeSelect value={value} onChange={event => onChange(event.target.value)}>
    {!known && <option value={value}>{value}</option>}
    {options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
  </NativeSelect></Field>
}

export const asText = (value: unknown) => (value === undefined || value === null ? '' : String(value))
