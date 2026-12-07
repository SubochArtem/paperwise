import { useTranslation } from 'react-i18next'
import type { PageKey } from '@/components/nav'

export function PagePlaceholder({ page }: { page: PageKey }) {
  const { t } = useTranslation()
  return (
    <section className="flex flex-col gap-2">
      <h1 className="text-2xl font-semibold">{t(`nav.${page}`)}</h1>
      <p className="text-muted-foreground">{t(`pages.${page}`)}</p>
    </section>
  )
}
