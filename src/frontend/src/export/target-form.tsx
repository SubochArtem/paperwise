import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { ExportTargetIn, ExportTargetOut } from '@/api/generated/model'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  initialValues,
  toExportTargetIn,
  type SaveError,
  type TargetFormValues,
} from '@/export/form'

interface Props {
  initial?: ExportTargetOut
  submitLabel: string
  busy: boolean
  error: SaveError | null
  onChange: () => void
  onSubmit: (body: ExportTargetIn) => void
  onCancel: () => void
}

export function TargetForm({
  initial,
  submitLabel,
  busy,
  error,
  onChange,
  onSubmit,
  onCancel,
}: Props) {
  const { t } = useTranslation()
  const [values, setValues] = useState(() => initialValues(initial))
  const idPrefix = `target-${initial?.id ?? 'new'}`
  const hasSecret = initial?.config.has_secret ?? false
  const set = <K extends keyof TargetFormValues>(key: K, value: TargetFormValues[K]) => {
    setValues((prev) => ({ ...prev, [key]: value }))
    onChange()
  }

  return (
    <form
      className="flex flex-col gap-4 rounded-lg border p-4"
      aria-label={initial ? t('export.targets.editTitle') : t('export.targets.newTitle')}
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit(toExportTargetIn(values))
      }}
    >
      <Field id={`${idPrefix}-name`} label={t('export.targets.fields.name')}>
        <Input
          id={`${idPrefix}-name`}
          required
          maxLength={200}
          value={values.name}
          onChange={(event) => {
            set('name', event.target.value)
          }}
        />
      </Field>
      <Field
        id={`${idPrefix}-url`}
        label={t('export.targets.fields.url')}
        hint={t('export.targets.fields.urlHint')}
      >
        <Input
          id={`${idPrefix}-url`}
          type="url"
          required
          maxLength={2000}
          placeholder="https://"
          value={values.url}
          aria-invalid={error === 'invalid' || undefined}
          onChange={(event) => {
            set('url', event.target.value)
          }}
        />
      </Field>
      <Field
        id={`${idPrefix}-secret`}
        label={t('export.targets.fields.secret')}
        hint={
          hasSecret
            ? t('export.targets.fields.secretKeepHint')
            : t('export.targets.fields.secretHint')
        }
      >
        <Input
          id={`${idPrefix}-secret`}
          type="password"
          autoComplete="off"
          maxLength={200}
          value={values.secret}
          disabled={values.removeSecret}
          onChange={(event) => {
            set('secret', event.target.value)
          }}
        />
      </Field>
      {hasSecret && (
        <Checkbox
          id={`${idPrefix}-remove-secret`}
          label={t('export.targets.fields.removeSecret')}
          checked={values.removeSecret}
          onChange={(checked) => {
            set('removeSecret', checked)
          }}
        />
      )}
      <Checkbox
        id={`${idPrefix}-enabled`}
        label={t('export.targets.fields.enabled')}
        checked={values.enabled}
        onChange={(checked) => {
          set('enabled', checked)
        }}
      />
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {t(`export.targets.errors.${error}`)}
        </p>
      )}
      <div className="flex items-center gap-2">
        <Button type="submit" disabled={busy || !values.name.trim() || !values.url.trim()}>
          {submitLabel}
        </Button>
        <Button type="button" variant="ghost" onClick={onCancel}>
          {t('export.targets.actions.cancel')}
        </Button>
      </div>
    </form>
  )
}

function Field({
  id,
  label,
  hint,
  children,
}: {
  id: string
  label: string
  hint?: string
  children: React.ReactNode
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      {children}
      {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
    </div>
  )
}

function Checkbox({
  id,
  label,
  checked,
  onChange,
}: {
  id: string
  label: string
  checked: boolean
  onChange: (checked: boolean) => void
}) {
  return (
    <label htmlFor={id} className="flex items-center gap-2 text-sm">
      <input
        id={id}
        type="checkbox"
        className="size-4 accent-primary"
        checked={checked}
        onChange={(event) => {
          onChange(event.target.checked)
        }}
      />
      {label}
    </label>
  )
}
