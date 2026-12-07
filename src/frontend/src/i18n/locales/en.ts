export const en = {
  app: { name: 'Paperwise' },
  nav: {
    inbox: 'Inbox',
    documents: 'Documents',
    review: 'Review',
    counterparties: 'Counterparties',
    dashboard: 'Dashboard',
    evals: 'Evals',
    settings: 'Settings',
  },
  pages: {
    inbox: 'Upload documents and follow their processing status.',
    documents: 'All documents with filters.',
    review: 'Documents waiting for human review.',
    counterparties: 'Supplier and customer registry.',
    dashboard: 'Volume, STP rate, cost and time per document.',
    evals: 'Extraction quality runs and comparisons.',
    settings: 'Intake channels, export targets and thresholds.',
  },
  apiStatus: {
    checking: 'API: checking…',
    online: 'API: online',
    offline: 'API: offline',
  },
  theme: {
    label: 'Theme',
    light: 'Light',
    dark: 'Dark',
    system: 'System',
  },
  language: { label: 'Language' },
}

export type Translation = typeof en
