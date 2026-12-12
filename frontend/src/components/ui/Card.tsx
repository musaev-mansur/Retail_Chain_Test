import type { ReactNode } from 'react'

import { cn } from '../../lib/cn'

type Props = {
  title?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
}

export function Card({ title, actions, children, className }: Props) {
  return (
    <section className={cn('rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200', className)}>
      {(title || actions) && (
        <header className="mb-3 flex flex-wrap items-center justify-between gap-2">
          {title && <h2 className="text-base font-semibold text-slate-900">{title}</h2>}
          {actions}
        </header>
      )}
      {children}
    </section>
  )
}
