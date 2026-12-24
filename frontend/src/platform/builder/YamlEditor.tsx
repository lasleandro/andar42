import { useRef, type ReactNode } from 'react'

// A YAML text area with its syntax coloured (roadmap WB2 step 1): the text is typed in a transparent text area laid
// over a copy of it drawn in colour, so editing, selection and the keyboard stay the browser's own.

const LINE = /^(\s*)(- )?([A-Za-z0-9_."'-]+)(:)(\s|$)(.*)$/
const SCALAR = /^(true|false|null|~|-?\d+(\.\d+)?)$/

function value(text: string, key: string): ReactNode {
  const comment = text.match(/^(.*?)(\s#.*)$/)
  const body = comment ? comment[1] : text
  const trimmed = body.trim()
  const kind = /^["']/.test(trimmed) ? 'yaml-string' : SCALAR.test(trimmed) ? 'yaml-scalar' : 'yaml-text'
  return <span key={key}><span className={kind}>{body}</span>{comment && <span className="yaml-comment">{comment[2]}</span>}</span>
}

/** One line in colour: a comment, a key and its value, or a list item. */
export function colour(line: string, index: number): ReactNode {
  if (/^\s*#/.test(line)) return <span key={index} className="yaml-comment">{line}</span>
  const found = line.match(LINE)
  if (!found) {
    const item = line.match(/^(\s*- )(.*)$/)
    return item ? <span key={index}>{item[1]}{value(item[2], 'v')}</span> : <span key={index}>{line}</span>
  }
  const [, indent, dash, key, colon, space, rest] = found
  return <span key={index}>{indent}{dash}<span className="yaml-key">{key}</span>{colon}{space}{value(rest, 'v')}</span>
}

export default function YamlEditor({ id, value: text, label, onChange, className = 'min-h-96' }:
  { id?: string; value: string; label?: string; onChange: (text: string) => void; className?: string }) {
  const drawn = useRef<HTMLPreElement>(null)
  const lines = text.split('\n')
  return <div className={`yaml-editor ${className}`}>
    <pre ref={drawn} aria-hidden="true">{lines.map((line, index) => <span key={index}>{colour(line, index)}{'\n'}</span>)}</pre>
    <textarea id={id} aria-label={label} spellCheck={false} value={text} onChange={event => onChange(event.target.value)}
      onScroll={event => { if (drawn.current) { drawn.current.scrollTop = event.currentTarget.scrollTop; drawn.current.scrollLeft = event.currentTarget.scrollLeft } }} />
  </div>
}
