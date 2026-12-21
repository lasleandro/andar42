// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { LocaleProvider } from '../locale'
import LanguageSwitcher from '../LanguageSwitcher'
import { Input } from '../components/ui/input'
import { Field, Toggle } from './controls'
import PlatformDialog from './PlatformDialog'
import { ToastProvider, useToast } from './ToastContext'

function Controls({ onConfirm }: { onConfirm: () => void }) {
  const [checked, setChecked] = useState(false)
  const [name, setName] = useState('')
  const [open, setOpen] = useState(false)
  const toast = useToast()
  return <>
    <LanguageSwitcher />
    <Field label="Case name"><Input value={name} onChange={event => setName(event.target.value)} /></Field>
    <Toggle checked={checked} label="permission" onChange={() => setChecked(!checked)} />
    <button onClick={() => toast.error({ key: 'home.status.reason.noResponse' })}>show notice</button>
    <button onClick={() => toast.info('Free server-provided notice')}>show free notice</button>
    <button onClick={() => setOpen(true)}>open dialog</button>
    <PlatformDialog open={open} title="Remove case" description="This cannot be undone." confirmLabel="Remove"
      onCancel={() => setOpen(false)} onConfirm={onConfirm} />
  </>
}

function renderControls(onConfirm = () => {}) {
  return render(<LocaleProvider><ToastProvider><Controls onConfirm={onConfirm} /></ToastProvider></LocaleProvider>)
}

function switchLanguage(from: string, to: 'pt-BR' | 'en-US') {
  fireEvent.change(screen.getByRole('combobox', { name: from }), { target: { value: to } })
}

beforeEach(() => { window.localStorage.clear() })
afterEach(() => { cleanup(); vi.useRealTimers() })

describe('shared controls', () => {
  it('keep a typed field and a toggle through a language switch', () => {
    renderControls()
    const field = screen.getByRole('textbox', { name: 'Case name' })
    fireEvent.change(field, { target: { value: 'customer-owned-value' } })
    fireEvent.click(screen.getByRole('switch', { name: 'permission' }))
    expect(screen.getByRole('switch', { name: 'permission' }).getAttribute('aria-checked')).toBe('true')
    expect(screen.getByText('Ativo')).toBeTruthy()
    switchLanguage('Idioma da interface', 'en-US')
    expect(screen.getByRole('textbox', { name: 'Case name' })).toBe(field)
    expect((field as HTMLInputElement).value).toBe('customer-owned-value')
    expect(screen.getByRole('switch', { name: 'permission' }).getAttribute('aria-checked')).toBe('true')
    expect(screen.getByText('Active')).toBeTruthy()
  })

  it('show a toast in the current language, keep free text as given, and dismiss it', () => {
    renderControls()
    fireEvent.click(screen.getByRole('button', { name: 'show notice' }))
    fireEvent.click(screen.getByRole('button', { name: 'show free notice' }))
    expect(screen.getByRole('alert').textContent).toBe('Não foi possível obter resposta do servidor.')
    switchLanguage('Idioma da interface', 'en-US')
    expect(screen.getByRole('alert').textContent).toBe('The server could not be reached.')
    expect(screen.getByText('Free server-provided notice')).toBeTruthy()
    fireEvent.click(screen.getAllByRole('button', { name: 'Dismiss notification' })[0])
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByText('Free server-provided notice')).toBeTruthy()
  })

  it('remove a toast by themselves after its time, an error later than a notice', () => {
    vi.useFakeTimers()
    renderControls()
    fireEvent.click(screen.getByRole('button', { name: 'show notice' }))
    fireEvent.click(screen.getByRole('button', { name: 'show free notice' }))
    act(() => { vi.advanceTimersByTime(4000) })
    expect(screen.queryByText('Free server-provided notice')).toBeNull()
    expect(screen.getByRole('alert')).toBeTruthy()
    act(() => { vi.advanceTimersByTime(3000) })
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('open a dialog that confirms, and closes on Cancel or Escape giving the focus back', () => {
    const onConfirm = vi.fn()
    renderControls(onConfirm)
    const opener = screen.getByRole('button', { name: 'open dialog' })
    opener.focus()
    fireEvent.click(opener)
    const dialog = screen.getByRole('dialog', { name: 'Remove case' })
    expect(dialog.textContent).toContain('This cannot be undone.')
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Cancelar' }))
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }))
    expect(onConfirm).toHaveBeenCalledTimes(1)
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.activeElement).toBe(opener)
    fireEvent.click(opener)
    fireEvent.click(screen.getByRole('button', { name: 'Fechar diálogo' }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})
