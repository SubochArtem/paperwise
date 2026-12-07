import type { Translation } from './en'

export const ru: Translation = {
  app: { name: 'Paperwise' },
  nav: {
    inbox: 'Входящие',
    documents: 'Документы',
    review: 'Проверка',
    counterparties: 'Контрагенты',
    dashboard: 'Дашборд',
    evals: 'Оценка качества',
    settings: 'Настройки',
  },
  pages: {
    inbox: 'Загрузка документов и статус их обработки.',
    documents: 'Все документы с фильтрами.',
    review: 'Документы, ожидающие ручной проверки.',
    counterparties: 'Реестр поставщиков и покупателей.',
    dashboard: 'Объём, доля автообработки, стоимость и время на документ.',
    evals: 'Прогоны оценки качества извлечения и их сравнение.',
    settings: 'Каналы поступления, выгрузка и пороги автоодобрения.',
  },
  apiStatus: {
    checking: 'API: проверка…',
    online: 'API: доступен',
    offline: 'API: недоступен',
  },
  theme: {
    label: 'Тема',
    light: 'Светлая',
    dark: 'Тёмная',
    system: 'Системная',
  },
  language: { label: 'Язык' },
}
