import { keepPreviousData } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { useTranslation } from 'react-i18next'
import { useListDocuments } from '@/api/generated/documents/documents'
import { DocumentStatus } from '@/api/generated/model'
import { Button } from '@/components/ui/button'
import { DocumentsTable } from '@/documents/documents-table'

const PAGE_SIZE = 25
const statuses = Object.values(DocumentStatus)

interface DocumentsSearch {
  status?: DocumentStatus[]
  page?: number
}

function isStatus(value: unknown): value is DocumentStatus {
  return statuses.includes(value as DocumentStatus)
}

function validateSearch(search: Record<string, unknown>): DocumentsSearch {
  const raw = Array.isArray(search.status) ? search.status : [search.status]
  const status = statuses.filter((s) => raw.filter(isStatus).includes(s))
  const page = Number(search.page)
  return {
    status: status.length > 0 ? status : undefined,
    page: Number.isInteger(page) && page > 1 ? page : undefined,
  }
}

export const Route = createFileRoute('/documents/')({
  validateSearch,
  component: DocumentsPage,
})

function DocumentsPage() {
  const { t } = useTranslation()
  const { status, page = 1 } = Route.useSearch()
  const navigate = Route.useNavigate()
  const offset = (page - 1) * PAGE_SIZE
  const { data, isPending, isError } = useListDocuments(
    { status, limit: PAGE_SIZE, offset },
    { query: { placeholderData: keepPreviousData } },
  )
  const list = data?.status === 200 ? data.data : undefined
  const total = list?.total ?? 0

  const toggleStatus = (value: DocumentStatus) => {
    const selected = status ?? []
    const next = selected.includes(value)
      ? selected.filter((s) => s !== value)
      : statuses.filter((s) => s === value || selected.includes(s))
    void navigate({ search: { status: next.length > 0 ? next : undefined } })
  }

  const goToPage = (next: number) => {
    void navigate({ search: (prev) => ({ ...prev, page: next > 1 ? next : undefined }) })
  }

  return (
    <section className="flex max-w-5xl flex-col gap-6">
      <header className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold">{t('nav.documents')}</h1>
        <p className="text-muted-foreground">{t('pages.documents')}</p>
      </header>
      <div
        role="group"
        aria-label={t('documents.filter.label')}
        className="flex flex-wrap items-center gap-2"
      >
        <Button
          size="sm"
          variant={status ? 'outline' : 'secondary'}
          aria-pressed={!status}
          onClick={() => void navigate({ search: {} })}
        >
          {t('documents.filter.all')}
        </Button>
        {statuses.map((value) => {
          const active = status?.includes(value) ?? false
          return (
            <Button
              key={value}
              size="sm"
              variant={active ? 'secondary' : 'outline'}
              aria-pressed={active}
              onClick={() => {
                toggleStatus(value)
              }}
            >
              {t(`documents.status.${value}`)}
            </Button>
          )
        })}
      </div>
      {isPending ? (
        <p className="text-sm text-muted-foreground">{t('documents.loading')}</p>
      ) : isError ? (
        <p className="text-sm text-destructive">{t('documents.loadError')}</p>
      ) : !list || list.items.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t('documents.empty')}</p>
      ) : (
        <>
          <DocumentsTable documents={list.items} />
          <nav className="flex items-center justify-end gap-3 text-sm">
            <span className="text-muted-foreground">
              {t('documents.pagination.range', {
                from: offset + 1,
                to: offset + list.items.length,
                total,
              })}
            </span>
            <Button
              size="sm"
              variant="outline"
              disabled={page <= 1}
              onClick={() => {
                goToPage(page - 1)
              }}
            >
              {t('documents.pagination.previous')}
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={offset + list.items.length >= total}
              onClick={() => {
                goToPage(page + 1)
              }}
            >
              {t('documents.pagination.next')}
            </Button>
          </nav>
        </>
      )}
    </section>
  )
}
