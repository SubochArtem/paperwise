import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { cn } from 'cn'
import { CircleAlert, CircleCheck, LoaderCircle, Upload } from 'lucide-react'
import { type DragEvent, useEffect, useEffectEvent, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { getListDocumentsQueryKey, uploadDocument } from '@/api/generated/documents/documents'
import { ApiError } from '@/api/client'
import { currentUserKey, useCurrentUser } from '@/auth/session'
import { Button } from '@/components/ui/button'

const ACCEPT = 'application/pdf,image/png,image/jpeg,.pdf,.png,.jpg,.jpeg'

type UploadState =
  | 'uploading'
  | 'done'
  | 'duplicate'
  | 'tooLarge'
  | 'unsupported'
  | 'quotaExceeded'
  | 'dailyLimit'
  | 'failed'

interface UploadItem {
  key: number
  name: string
  state: UploadState
  // For a duplicate, the document that was uploaded before.
  documentId?: string
}

function failureState(error: unknown): UploadState {
  if (error instanceof ApiError && error.status === 413) return 'tooLarge'
  if (error instanceof ApiError && error.status === 415) return 'unsupported'
  if (error instanceof ApiError && error.status === 403) return 'quotaExceeded'
  if (error instanceof ApiError && error.status === 429) return 'dailyLimit'
  return 'failed'
}

export function UploadDropzone() {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)
  const nextKey = useRef(0)
  const [items, setItems] = useState<UploadItem[]>([])
  const [dragging, setDragging] = useState(false)
  const quota = useCurrentUser()?.document_quota

  const setState = (key: number, state: UploadState, documentId?: string) => {
    setItems((current) =>
      current.map((item) => (item.key === key ? { ...item, state, documentId } : item)),
    )
  }

  const upload = async (file: File, key: number) => {
    try {
      const response = await uploadDocument({ file })
      if (response.status === 200 || response.status === 201) {
        setState(key, response.status === 200 ? 'duplicate' : 'done', response.data.id)
      } else {
        setState(key, 'failed')
      }
    } catch (error) {
      setState(key, failureState(error))
    }
  }

  const uploadAll = async (files: File[]) => {
    if (files.length === 0) return
    const added = files.map((file) => ({ file, key: nextKey.current++ }))
    setItems((current) => [
      ...added.map(({ file, key }) => ({ key, name: file.name, state: 'uploading' as const })),
      ...current,
    ])
    await Promise.all(added.map(({ file, key }) => upload(file, key)))
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: getListDocumentsQueryKey() }),
      quota && queryClient.invalidateQueries({ queryKey: currentUserKey }),
    ])
  }

  // Ctrl+V anywhere on the page uploads pasted files (screenshots, copied images or files).
  const onPaste = useEffectEvent((event: ClipboardEvent) => {
    const files = Array.from(event.clipboardData?.files ?? [])
    if (files.length === 0) return
    event.preventDefault()
    void uploadAll(files)
  })
  useEffect(() => {
    document.addEventListener('paste', onPaste)
    return () => {
      document.removeEventListener('paste', onPaste)
    }
  }, [])

  const onDrop = (event: DragEvent) => {
    event.preventDefault()
    setDragging(false)
    void uploadAll(Array.from(event.dataTransfer.files))
  }

  return (
    <div className="flex flex-col gap-3">
      <div
        data-testid="dropzone"
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => {
          setDragging(false)
        }}
        onDrop={onDrop}
        className={cn(
          'flex flex-col items-center gap-3 rounded-lg border-2 border-dashed p-8 text-center transition-colors',
          dragging && 'border-primary bg-muted/50',
        )}
      >
        <Upload className="size-8 text-muted-foreground" aria-hidden />
        <p className="text-sm text-muted-foreground">{t('upload.hint')}</p>
        <Button
          variant="outline"
          onClick={() => {
            inputRef.current?.click()
          }}
        >
          {t('upload.choose')}
        </Button>
        {quota && (
          <p className="text-xs text-muted-foreground">
            {quota.remaining > 0
              ? t('upload.quota', { remaining: quota.remaining, limit: quota.limit })
              : t('upload.quotaUsed', { limit: quota.limit })}
          </p>
        )}
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ACCEPT}
          aria-label={t('upload.choose')}
          className="hidden"
          onChange={(event) => {
            const files = Array.from(event.target.files ?? [])
            event.target.value = ''
            void uploadAll(files)
          }}
        />
      </div>
      {items.length > 0 && (
        <div className="flex flex-col gap-1">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-medium">{t('upload.results')}</h2>
            <Button
              variant="ghost"
              size="xs"
              onClick={() => {
                setItems((current) => current.filter((item) => item.state === 'uploading'))
              }}
            >
              {t('upload.clear')}
            </Button>
          </div>
          <ul className="flex flex-col gap-1 text-sm">
            {items.map((item) => (
              <li key={item.key} className="flex items-center gap-2">
                <UploadStateIcon state={item.state} />
                {item.documentId ? (
                  <Link
                    to="/documents/$documentId"
                    params={{ documentId: item.documentId }}
                    className="truncate hover:underline"
                  >
                    {item.name}
                  </Link>
                ) : (
                  <span className="truncate">{item.name}</span>
                )}
                <span className="ml-auto shrink-0 text-muted-foreground">
                  {t(`upload.state.${item.state}`)}
                </span>
                {item.state === 'duplicate' && item.documentId && (
                  <Link
                    to="/documents/$documentId"
                    params={{ documentId: item.documentId }}
                    className="shrink-0 text-primary hover:underline"
                  >
                    {t('upload.openOriginal')}
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function UploadStateIcon({ state }: { state: UploadState }) {
  if (state === 'uploading') return <LoaderCircle className="size-4 animate-spin" aria-hidden />
  if (state === 'done' || state === 'duplicate')
    return <CircleCheck className="size-4 text-muted-foreground" aria-hidden />
  return <CircleAlert className="size-4 text-destructive" aria-hidden />
}
