import { LoaderCircle } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import type { DocumentStatus } from '@/api/generated/model'
import { Badge } from '@/components/ui/badge'

type BadgeVariant = 'default' | 'secondary' | 'destructive' | 'outline'

const variants: Record<DocumentStatus, BadgeVariant> = {
  received: 'outline',
  extracting: 'outline',
  validating: 'outline',
  needs_review: 'default',
  approved: 'secondary',
  exported: 'secondary',
  rejected: 'destructive',
  failed: 'destructive',
}

const inProgress = new Set<DocumentStatus>(['received', 'extracting', 'validating'])

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const { t } = useTranslation()
  return (
    <Badge variant={variants[status]}>
      {inProgress.has(status) && <LoaderCircle className="animate-spin" aria-hidden />}
      {t(`documents.status.${status}`)}
    </Badge>
  )
}
