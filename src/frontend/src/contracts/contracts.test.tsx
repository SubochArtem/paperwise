import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type {
  ApproveRequest,
  ContractDetail,
  ContractList,
  ContractOutput,
} from '@/api/generated/model'
import { makeReview, REVIEW_ID, reviewList, stubApi } from '@/test/api'
import { renderApp } from '@/test/render'

const DOCUMENT_ID = '00000000-0000-0000-0000-000000000001'

const extracted: ContractOutput = {
  number: '17/2026',
  signed_date: '2026-01-15',
  kind: 'services',
  subject: 'Техническая поддержка',
  supplier: { role: 'Исполнитель', name: 'Vector LLC', tax_id: '7707083893' },
  customer: { role: 'Заказчик', name: 'Romashka LLC', tax_id: '7743013901' },
  currency: 'RUB',
  total_amount: '1200000.00',
  end_date: '2027-06-30',
  auto_renewal: true,
  penalties: [{ payer: 'customer', rate_percent: '0.5', period: 'day', text: 'Пеня 0,5 %' }],
  risk_flags: [],
}

function contractDetail(overrides: Partial<ContractDetail> = {}): ContractDetail {
  return {
    document_id: DOCUMENT_ID,
    filename: 'contract.pdf',
    mime_type: 'application/pdf',
    analysis: {
      analysis_id: '00000000-0000-0000-0000-0000000000a1',
      extraction_id: '00000000-0000-0000-0000-0000000000e1',
      decision: 'review',
      created_at: '2026-12-01T10:00:00Z',
      issues: [
        {
          rule: 'auto_renewal',
          severity: 'warning',
          field_path: 'auto_renewal',
          message: 'The contract is renewed automatically unless a party objects',
          params: {},
        },
        {
          rule: 'risk_flag',
          severity: 'warning',
          field_path: 'risk_flags[0]',
          message: 'Liability is not capped',
          params: {
            category: 'unlimited_liability',
            against: 'supplier',
            quote: 'The supplier compensates all losses',
            note: 'Liability is not capped',
          },
        },
      ],
    },
    extracted,
    approved: null,
    state: null,
    ...overrides,
  }
}

const contractReview = makeReview({
  doc_type: 'contract',
  filename: 'contract.pdf',
  supplier_name: 'Vector LLC',
  invoice_number: '17/2026',
  extracted: null,
  extracted_contract: extracted,
  validation_run_id: null,
  contract_analysis_id: '00000000-0000-0000-0000-0000000000a1',
})

describe('contract review', () => {
  it('shows risks with quotes and approves the edited contract', async () => {
    let approved: ApproveRequest | undefined
    stubApi((url, init) => {
      if (url.pathname === `/api/reviews/${REVIEW_ID}/approve`) {
        approved = JSON.parse(init.body as string) as ApproveRequest
        return Response.json({ ...contractReview, status: 'approved' })
      }
      if (url.pathname === `/api/reviews/${REVIEW_ID}`) return Response.json(contractReview)
      if (url.pathname === `/api/contracts/${DOCUMENT_ID}`) return Response.json(contractDetail())
      if (url.pathname === '/api/reviews') return reviewList([])
      return undefined
    })
    const { router } = renderApp(`/review/${REVIEW_ID}`)

    expect(await screen.findByLabelText('Subject')).toHaveValue('Техническая поддержка')
    expect(
      await screen.findByText('Unlimited liability: Liability is not capped'),
    ).toBeInTheDocument()
    expect(screen.getByText('The supplier compensates all losses')).toBeInTheDocument()
    expect(screen.getByText('(against the supplier)')).toBeInTheDocument()
    expect(screen.getByText(/0.5 % per day/)).toBeInTheDocument()

    await userEvent.clear(screen.getByLabelText('Ends'))
    await userEvent.type(screen.getByLabelText('Ends'), '2027-12-31')
    await userEvent.selectOptions(screen.getByLabelText('Auto-renewal'), 'false')
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/review')
    })
    expect(approved?.invoice).toBeUndefined()
    expect(approved?.contract?.end_date).toBe('2027-12-31')
    expect(approved?.contract?.auto_renewal).toBe(false)
    expect(approved?.contract?.penalties).toEqual(extracted.penalties)
  })
})

describe('contracts pages', () => {
  it('lists approved contracts and opens one', async () => {
    const list: ContractList = {
      items: [
        {
          document_id: DOCUMENT_ID,
          filename: 'contract.pdf',
          number: '17/2026',
          signed_date: '2026-01-15',
          subject: 'Техническая поддержка',
          supplier_name: 'Vector LLC',
          customer_name: 'Romashka LLC',
          currency: 'RUB',
          total_amount: '1200000.00',
          start_date: null,
          end_date: '2026-12-31',
          auto_renewal: false,
          state: 'expiring',
          approved_at: '2026-12-01T10:00:00Z',
        },
      ],
      total: 1,
    }
    stubApi((url) => {
      if (url.pathname === '/api/contracts') return Response.json(list)
      if (url.pathname === `/api/contracts/${DOCUMENT_ID}`) {
        return Response.json(contractDetail({ approved: extracted, state: 'active' }))
      }
      if (url.pathname === `/api/documents/${DOCUMENT_ID}/review`) {
        return Response.json({ detail: 'Not found' }, { status: 404 })
      }
      return undefined
    })
    renderApp('/contracts')

    expect(await screen.findByText('Expiring soon')).toBeInTheDocument()
    expect(screen.getByText('Vector LLC')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('link', { name: 'Contract No. 17/2026' }))

    expect(await screen.findByText('Active')).toBeInTheDocument()
    expect(screen.getByLabelText('Subject')).toHaveAttribute('readonly')
    expect(screen.getByLabelText('Auto-renewal')).toBeDisabled()
  })
})
