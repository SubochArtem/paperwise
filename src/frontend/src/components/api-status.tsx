import { useHealth } from '@/api/generated/health/health'
import { Badge } from '@/components/ui/badge'

export function ApiStatus() {
  const { isPending, isError } = useHealth({ query: { refetchInterval: 30_000 } })

  if (isPending) return <Badge variant="outline">API: checking…</Badge>
  if (isError) return <Badge variant="destructive">API: offline</Badge>
  return <Badge variant="secondary">API: online</Badge>
}
