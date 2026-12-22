import { useState } from 'react'
import { Button } from '../components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../components/ui/dialog'
import { useLocale } from '../localeContext'
import { message } from '../messages'

/** Asked every time an assistant is allowed or the office's own client is issued (D-MR15, Kirya's egress
 * acknowledgment): its answers are stored by the AI provider. Confirm stays off until the box is ticked. */
export default function EgressAck({ assistant, onConfirm, onCancel }: { assistant: string; onConfirm: () => void; onCancel: () => void }) {
  const { locale } = useLocale()
  const [ticked, setTicked] = useState(false)
  return <Dialog open onOpenChange={open => { if (!open) onCancel() }}>
    <DialogContent closeLabel={message(locale, 'admin.assistants.close')} className="max-w-lg">
      <DialogTitle>{message(locale, 'admin.assistants.ack.title', { assistant })}</DialogTitle>
      <DialogDescription>{message(locale, 'admin.assistants.ack.text', { assistant })}</DialogDescription>
      <label className="flex items-start gap-2 text-ink">
        <input type="checkbox" className="mt-1" checked={ticked} onChange={event => setTicked(event.target.checked)} />
        <span>{message(locale, 'admin.assistants.ack.box')}</span>
      </label>
      <div className="flex flex-wrap justify-end gap-3">
        <Button type="button" variant="outline" onClick={onCancel}>{message(locale, 'admin.assistants.cancel')}</Button>
        <Button type="button" disabled={!ticked} onClick={onConfirm}>{message(locale, 'admin.assistants.ack.confirm')}</Button>
      </div>
    </DialogContent>
  </Dialog>
}
