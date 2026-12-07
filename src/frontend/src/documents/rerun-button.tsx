import { useQueryClient } from '@tanstack/react-query'
import { RotateCcw } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { getListDocumentsQueryKey } from '@/api/generated/documents/documents'
import { useRerunExtraction } from '@/api/generated/extraction/extraction'
import { Button } from '@/components/ui/button'

export function RerunButton({ documentId }: { documentId: string }) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const rerun = useRerunExtraction({
    mutation: {
      onSuccess: () => queryClient.invalidateQueries({ queryKey: getListDocumentsQueryKey() }),
    },
  })
  return (
    <span className="inline-flex items-center gap-2">
      <Button
        size="xs"
        variant="outline"
        disabled={rerun.isPending}
        onClick={() => {
          rerun.mutate({ documentId })
        }}
      >
        <RotateCcw />
        {t('documents.rerun.action')}
      </Button>
      {rerun.isError && (
        <span role="alert" className="text-xs text-destructive">
          {t('documents.rerun.failed')}
        </span>
      )}
    </span>
  )
}
