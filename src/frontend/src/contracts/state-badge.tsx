import { useTranslation } from 'react-i18next'
import type { ContractState } from '@/api/generated/model'
import { Badge } from '@/components/ui/badge'

const variants: Record<ContractState, 'default' | 'secondary' | 'destructive' | 'outline'> = {
  active: 'secondary',
  expiring: 'default',
  expired: 'destructive',
  open_ended: 'outline',
}

export function ContractStateBadge({ state }: { state: ContractState }) {
  const { t } = useTranslation()
  return <Badge variant={variants[state]}>{t(`contracts.state.${state}`)}</Badge>
}
