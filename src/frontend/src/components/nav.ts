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

export interface NavItem {
  to: '/' | '/documents' | '/review' | '/counterparties' | '/dashboard' | '/evals' | '/settings'
  label: string
  icon: LucideIcon
}

export const navItems: readonly NavItem[] = [
  { to: '/', label: 'Inbox', icon: Inbox },
  { to: '/documents', label: 'Documents', icon: FileText },
  { to: '/review', label: 'Review', icon: ClipboardCheck },
  { to: '/counterparties', label: 'Counterparties', icon: Building2 },
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/evals', label: 'Evals', icon: FlaskConical },
  { to: '/settings', label: 'Settings', icon: Settings },
]
