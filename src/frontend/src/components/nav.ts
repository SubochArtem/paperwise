import type { LucideIcon } from 'lucide-react'
import {
  Building2,
  ClipboardCheck,
  FileText,
  FlaskConical,
  Inbox,
  LayoutDashboard,
  Settings,
} from 'lucide-react'
import type { Translation } from '@/i18n/locales/en'

export type PageKey = keyof Translation['nav']

export interface NavItem {
  to: '/' | '/documents' | '/review' | '/counterparties' | '/dashboard' | '/evals' | '/settings'
  page: PageKey
  icon: LucideIcon
}

export const navItems: readonly NavItem[] = [
  { to: '/', page: 'inbox', icon: Inbox },
  { to: '/documents', page: 'documents', icon: FileText },
  { to: '/review', page: 'review', icon: ClipboardCheck },
  { to: '/counterparties', page: 'counterparties', icon: Building2 },
  { to: '/dashboard', page: 'dashboard', icon: LayoutDashboard },
  { to: '/evals', page: 'evals', icon: FlaskConical },
  { to: '/settings', page: 'settings', icon: Settings },
]
