import { useEffect, useRef, useState } from 'react'
import type { PropsWithChildren, ReactNode } from 'react'
import { icons } from './constants'
import type { IconName, Resource } from './types'
import { message } from './api'
export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.65"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={icons[name]} />
    </svg>
  )
}
export function Dialog({
  title,
  close,
  children,
  drawer = false,
}: PropsWithChildren<{ title: string; close: () => void; drawer?: boolean }>) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current!
    el.showModal()
    return () => el.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-label={title}
      className={drawer ? 'drawer' : ''}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <section>
        <header className="between">
          <h2>{title}</h2>
          <button aria-label="Close" className="icon" onClick={close}>
            <Icon name="close" />
          </button>
        </header>
        {children}
      </section>
    </dialog>
  )
}
export function Load<T>({
  state,
  children,
}: {
  state: Resource<T>
  children: (data: T) => ReactNode
}) {
  if (state.error)
    return (
      <p className="error" role="alert">
        {state.error}
      </p>
    )
  if (state.data === undefined) return <p role="status">Loading…</p>
  return <>{children(state.data)}</>
}
export function Submit({ action, children }: PropsWithChildren<{ action: () => Promise<void> }>) {
  const [error, set] = useState(''),
    [busy, pending] = useState(false)
  return (
    <form
      className="stack"
      onSubmit={async (e) => {
        e.preventDefault()
        if (busy) return
        pending(true)
        set('')
        try {
          await action()
        } catch (e) {
          set(message(e))
        } finally {
          pending(false)
        }
      }}
    >
      <fieldset disabled={busy} className="stack">
        {children}
      </fieldset>
      {busy && <span role="status">Sending…</span>}
      {error && (
        <span role="alert" className="error">
          {error}
        </span>
      )}
    </form>
  )
}
export function Json({ data, title = 'View data' }: { data: unknown; title?: string }) {
  const [open, set] = useState(false)
  return (
    <details onToggle={(e) => set(e.currentTarget.open)}>
      <summary>{title}</summary>
      {open && <pre>{JSON.stringify(data, null, 2)}</pre>}
    </details>
  )
}
export const human = (text: string) => text.replaceAll('_', ' ')
export function Status({ value }: { value: string }) {
  return (
    <span className={'status ' + value}>
      <i />
      {human(value)}
    </span>
  )
}
export function date(iso: string) {
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}
