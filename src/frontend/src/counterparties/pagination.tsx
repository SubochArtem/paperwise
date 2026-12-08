import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'

interface Props {
  offset: number
  count: number
  total: number
  onPage: (step: -1 | 1) => void
}

export function Pagination({ offset, count, total, onPage }: Props) {
  const { t } = useTranslation()
  return (
    <nav className="flex items-center justify-end gap-3 text-sm">
      <span className="text-muted-foreground">
        {t('counterparties.pagination.range', { from: offset + 1, to: offset + count, total })}
      </span>
      <Button
        size="sm"
        variant="outline"
        disabled={offset === 0}
        onClick={() => {
          onPage(-1)
        }}
      >
        {t('counterparties.pagination.previous')}
      </Button>
      <Button
        size="sm"
        variant="outline"
        disabled={offset + count >= total}
        onClick={() => {
          onPage(1)
        }}
      >
        {t('counterparties.pagination.next')}
      </Button>
    </nav>
  )
}
