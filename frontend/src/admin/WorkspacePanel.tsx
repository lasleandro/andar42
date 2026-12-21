import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { KeyRound, Pause, Play, PlugZap, Save } from 'lucide-react'
import { Badge } from '../components/ui/badge'
import { Button } from '../components/ui/button'
import { useLocale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import {
  checkConnection, createConnection, getMappings, listConnections, newIdempotencyKey, replaceConnectionKey, setMappings,
  type Mappings, type Project, type SheetMapping, type WorkspaceConnection, type WriteResult,
} from '../services/admin'
import { setConnectionPaused } from '../services/health'
import { Field } from '../ui/controls'
import { useToast } from '../ui/ToastContext'
import { useApply } from './useApply'
import { Input } from '../components/ui/input'
import { NativeSelect } from '../components/ui/native-select'
import { Textarea } from '../components/ui/textarea'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../components/ui/table'

const STATE_VARIANT = { ok: 'rules', read_only: 'team', failing: 'danger', unchecked: 'outline' } as const

/** The state a connector card and this page show: paused wins over the last test. */
export function connectionState(connection: WorkspaceConnection | undefined): MessageKey {
  if (!connection) return 'admin.workspace.state.none'
  return connection.paused ? 'admin.workspace.state.paused' : `admin.workspace.state.${connection.state}`
}

/** A service account key chosen from a file: read here and sent once, never shown. */
function KeyFile({ onRead }: { onRead: (key: string) => void }) {
  const { locale } = useLocale()
  return <Field label={message(locale, 'admin.workspace.keyFile')}>
    <Input type="file" accept="application/json,.json" className="py-1.5"
      onChange={event => { const file = event.target.files?.[0]; if (file) void file.text().then(onRead) }} />
  </Field>
}

function NewConnection({ projectId, onDone }: { projectId: number; onDone: () => void }) {
  const { locale } = useLocale()
  const refused = useRefusal()
  const [operator, setOperator] = useState('')
  const [mailboxes, setMailboxes] = useState('')
  const [key, setKey] = useState('')
  const [idempotency] = useState(newIdempotencyKey)

  async function submit(event: FormEvent) {
    event.preventDefault()
    const result = await createConnection(projectId, { operator_subject: operator.trim(), service_account_key: key,
      mailboxes: mailboxes.split(/[\s,;]+/).filter(Boolean) }, idempotency)
    if (refused(result)) onDone()
  }

  return <form className="flex flex-col gap-4" onSubmit={event => void submit(event)}>
    <p className="text-ink-muted">{message(locale, 'admin.workspace.none')}</p>
    <Field label={message(locale, 'admin.workspace.operator')}>
      <Input type="email" required value={operator} onChange={event => setOperator(event.target.value)} />
    </Field>
    <Field label={message(locale, 'admin.workspace.mailboxes')}>
      <Input required value={mailboxes} onChange={event => setMailboxes(event.target.value)}
        placeholder="controladoria@escritorio.com.br" />
    </Field>
    <KeyFile onRead={setKey} />
    <Button type="submit" className="w-fit" disabled={!key}><PlugZap size={16} aria-hidden="true" />{message(locale, 'admin.workspace.create')}</Button>
  </form>
}

/** A write's refusal in words; true when it succeeded. */
function useRefusal() {
  const toast = useToast()
  return useCallback((result: WriteResult<unknown>) => {
    if (result.ok) { toast.success({ key: 'admin.saved' }); return true }
    toast.error({ key: result.code === 'CONNECTION_INVALID' ? 'admin.workspace.invalid'
      : result.code === 'CONFLICT' ? 'admin.workspace.conflict' : 'admin.error.generic' })
    return false
  }, [toast])
}

function ConnectionView({ connection, onChanged }: { connection: WorkspaceConnection; onChanged: () => void }) {
  const { locale } = useLocale()
  const refused = useRefusal()
  const apply = useApply(onChanged)
  const [key, setKey] = useState('')
  const subjects = Object.entries(connection.checks)

  async function replace(event: FormEvent) {
    event.preventDefault()
    if (refused(await replaceConnectionKey(connection.id, key, newIdempotencyKey()))) { setKey(''); onChanged() }
  }

  return <div className="flex flex-col gap-5">
    <div className="flex flex-wrap items-center gap-3 rounded-control bg-surface-raised p-4">
      <Badge variant={connection.paused ? 'outline' : STATE_VARIANT[connection.state]}>{message(locale, connectionState(connection))}</Badge>
      <span className="font-semibold text-ink">{connection.operator_subject}</span>
      <span className="text-sm text-ink-muted">{connection.mailboxes.join(', ')}</span>
      {connection.checked_at && <span className="text-sm text-ink-muted">
        {message(locale, 'admin.workspace.checkedAt')}: {new Date(connection.checked_at).toLocaleString(locale)}</span>}
    </div>
    <div className="flex flex-wrap gap-2">
      <Button variant="outline" onClick={() => void checkConnection(connection.id, newIdempotencyKey()).then(r => { if (refused(r)) onChanged() })}>
        <PlugZap size={16} aria-hidden="true" />{message(locale, 'admin.workspace.check')}</Button>
      <Button variant="outline" onClick={() => void apply(setConnectionPaused(connection.id, !connection.paused))}>
        {connection.paused ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}
        {message(locale, connection.paused ? 'admin.workspace.resume' : 'admin.workspace.pause')}</Button>
    </div>
    {subjects.length > 0 && <Table aria-label={message(locale, 'admin.workspace.checks')}>
      <TableHeader><TableRow>
        <TableHead scope="col">{message(locale, 'admin.workspace.subject')}</TableHead>
        <TableHead scope="col">{message(locale, 'admin.workspace.scopes')}</TableHead></TableRow></TableHeader>
      <TableBody>{subjects.map(([subject, scopes]) => <TableRow key={subject} className="align-top">
        <TableCell className="font-semibold">{subject}</TableCell>
        <TableCell><span className="flex flex-wrap gap-1">{Object.entries(scopes).map(([scope, result]) =>
          <Badge key={scope} variant={result === 'granted' ? 'rules' : 'danger'}>
            {scope.replace('https://www.googleapis.com/auth/', '')}: {message(locale, result === 'granted' ? 'admin.workspace.granted' : 'admin.workspace.denied')}</Badge>)}</span>
        </TableCell></TableRow>)}</TableBody>
    </Table>}
    <form className="flex flex-col gap-3" onSubmit={event => void replace(event)}>
      <h3 className="font-bold text-navy">{message(locale, 'admin.workspace.replaceKey')}</h3>
      <p className="text-sm text-ink-muted">{message(locale, 'admin.workspace.replaceHint')}</p>
      <KeyFile onRead={setKey} />
      <Button type="submit" variant="outline" className="w-fit" disabled={!key}><KeyRound size={16} aria-hidden="true" />{message(locale, 'admin.workspace.replace')}</Button>
    </form>
  </div>
}

type SheetDraft = { spreadsheet_id: string; tab: string; key_column: string; columns: string; release_column: string; release_value: string }
const toDraft = (sheet: SheetMapping | null): SheetDraft => ({
  spreadsheet_id: sheet?.spreadsheet_id ?? '', tab: sheet?.tab ?? '', key_column: sheet?.key_column ?? '',
  columns: Object.entries(sheet?.columns ?? {}).map(([field, header]) => `${field}=${header}`).join('\n'),
  release_column: sheet?.release_column ?? '', release_value: sheet?.release_value ?? '' })
const fromDraft = (draft: SheetDraft): SheetMapping | undefined => draft.spreadsheet_id.trim() ? {
  spreadsheet_id: draft.spreadsheet_id.trim(), tab: draft.tab.trim(), key_column: draft.key_column.trim(),
  columns: Object.fromEntries(draft.columns.split('\n').map(line => line.split('=').map(part => part.trim()))
    .filter(([field, header]) => field && header)),
  release_column: draft.release_column.trim() || null, release_value: draft.release_value.trim() || null } : undefined

function SheetFields({ purpose, draft, onChange }: { purpose: 'intake' | 'register'; draft: SheetDraft; onChange: (draft: SheetDraft) => void }) {
  const { locale } = useLocale()
  const field = (name: keyof SheetDraft, label: MessageKey) => <Field label={message(locale, label)}>
    {name === 'columns'
      ? <Textarea className="min-h-20 font-mono text-xs" value={draft.columns} placeholder="reference=Processo"
        onChange={event => onChange({ ...draft, columns: event.target.value })} />
      : <Input value={draft[name]} onChange={event => onChange({ ...draft, [name]: event.target.value })} />}
  </Field>
  return <fieldset className="flex flex-col gap-3 rounded-control border border-line p-4">
    <legend className="px-1 font-bold text-navy">{message(locale, `admin.workspace.sheet.${purpose}`)}</legend>
    <div className="grid gap-3 sm:grid-cols-3">
      {field('spreadsheet_id', 'admin.workspace.sheet.id')}{field('tab', 'admin.workspace.sheet.tab')}{field('key_column', 'admin.workspace.sheet.key')}
      {purpose === 'intake' && <>{field('release_column', 'admin.workspace.sheet.releaseColumn')}{field('release_value', 'admin.workspace.sheet.releaseValue')}</>}
    </div>
    {field('columns', 'admin.workspace.sheet.columns')}
  </fieldset>
}

function MappingsForm({ projectId, mappings, onSaved }: { projectId: number; mappings: Mappings; onSaved: () => void }) {
  const { locale } = useLocale()
  const refused = useRefusal()
  const [root, setRoot] = useState(mappings.drive_root_folder_id ?? '')
  const [template, setTemplate] = useState(mappings.answer_template_id ?? '')
  const [intake, setIntake] = useState(() => toDraft(mappings.intake_sheet))
  const [register, setRegister] = useState(() => toDraft(mappings.register_sheet))

  async function save(event: FormEvent) {
    event.preventDefault()
    const body: Partial<Mappings> = { drive_root_folder_id: root.trim() || null, answer_template_id: template.trim() || null }
    const sheets = { intake_sheet: fromDraft(intake), register_sheet: fromDraft(register) }
    for (const [name, sheet] of Object.entries(sheets)) if (sheet) Object.assign(body, { [name]: sheet })
    if (refused(await setMappings(projectId, body))) onSaved()
  }

  return <form className="flex flex-col gap-4" aria-labelledby="mappings-title" onSubmit={event => void save(event)}>
    <div>
      <h3 id="mappings-title" className="font-bold text-navy">{message(locale, 'admin.workspace.mappings')}</h3>
      <p className="text-sm text-ink-muted">{message(locale, 'admin.workspace.mappingsHint')}</p>
    </div>
    <div className="grid gap-3 sm:grid-cols-2">
      <Field label={message(locale, 'admin.workspace.driveRoot')}>
        <Input value={root} onChange={event => setRoot(event.target.value)} /></Field>
      <Field label={message(locale, 'admin.workspace.template')}>
        <Input value={template} onChange={event => setTemplate(event.target.value)} /></Field>
    </div>
    <SheetFields purpose="intake" draft={intake} onChange={setIntake} />
    <SheetFields purpose="register" draft={register} onChange={setRegister} />
    <Button type="submit" className="w-fit"><Save size={16} aria-hidden="true" />{message(locale, 'admin.workspace.saveMappings')}</Button>
  </form>
}

/** Google Workspace for a project (FC6b step 6): its connection (create, test, pause, replace the key), where the
 * flow reads and writes, and the Chat alerts that go through it. */
export default function WorkspacePanel({ projects }: { projects: Project[] }) {
  const { locale } = useLocale()
  const [projectId, setProjectId] = useState<number | null>(null)
  const [connection, setConnection] = useState<WorkspaceConnection | undefined | null>(null)
  const [mappings, setMappingsState] = useState<Mappings | null>(null)
  const chosen = projectId ?? projects[0]?.id ?? null

  const load = useCallback(() => {
    if (chosen === null) return
    listConnections(chosen).then(found => setConnection(found.find(c => c.kind === 'google_workspace')), () => setConnection(undefined))
    getMappings(chosen).then(setMappingsState, () => setMappingsState(null))
  }, [chosen])
  useEffect(load, [load])

  if (chosen === null) return <p className="text-ink-muted">{message(locale, 'admin.workspace.noProject')}</p>
  return <div className="flex flex-col gap-6">
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 className="text-lg font-bold text-navy">Google Workspace</h2>
        <p className="text-sm text-ink-muted">{message(locale, 'admin.workspace.lead')}</p>
      </div>
      {projects.length > 1 && <Field label={message(locale, 'admin.workspace.project')}>
        <NativeSelect value={chosen} onChange={event => { setConnection(null); setMappingsState(null); setProjectId(Number(event.target.value)) }}>
          {projects.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
        </NativeSelect></Field>}
    </div>
    {connection === null ? null : connection
      ? <ConnectionView connection={connection} onChanged={load} />
      : <NewConnection key={chosen} projectId={chosen} onDone={load} />}
    {mappings && <MappingsForm key={`${chosen}-${JSON.stringify(mappings)}`} projectId={chosen} mappings={mappings} onSaved={load} />}
    <section id="chat" aria-labelledby="chat-title" className="flex flex-col gap-1 rounded-control bg-surface-raised p-4">
      <h3 id="chat-title" className="font-bold text-navy">{message(locale, 'admin.workspace.chat')}</h3>
      <p className="text-sm text-ink-muted">{message(locale, 'admin.workspace.chatHint')}</p>
    </section>
  </div>
}
