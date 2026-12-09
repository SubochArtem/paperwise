import { useTranslation } from 'react-i18next'
import type { RunStatus } from '@/api/generated/model'

const styles: Record<RunStatus, string> = {
  running: 'bg-sky-500/15 text-sky-700 dark:text-sky-300',
  completed: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300',
  failed: 'bg-rose-500/15 text-rose-700 dark:text-rose-300',
}

export function RunStatusBadge({ status }: { status: RunStatus }) {
  const { t } = useTranslation()
  return (
    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${styles[status]}`}>
      {t(`evals.status.${status}`)}
    </span>
  )
}
