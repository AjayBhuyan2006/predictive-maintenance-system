import { useEffect, useRef, type ReactNode } from 'react'

/** Native modal dialog: keeps focus inside and closes with Escape. Mounted only while open. */
export function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { if (!ref.current?.open) ref.current?.showModal() }, [])
  return (
    <dialog ref={ref} onClose={onClose} aria-label={title} className="m-auto w-[min(32rem,92vw)] rounded-lg p-5 shadow-xl">
      <h2 className="mb-3 text-lg font-semibold">{title}</h2>
      {children}
    </dialog>
  )
}

export function ConfirmDialog({ title, message, confirmLabel, busy, onConfirm, onClose }: {
  title: string; message: string; confirmLabel: string; busy: boolean; onConfirm: () => void; onClose: () => void
}) {
  return (
    <Dialog title={title} onClose={onClose}>
      <p className="text-sm text-slate-600">{message}</p>
      <div className="mt-5 flex justify-end gap-2">
        <button className="btn-secondary" onClick={onClose}>Cancel</button>
        <button className="btn-primary" disabled={busy} onClick={onConfirm}>{confirmLabel}</button>
      </div>
    </Dialog>
  )
}
