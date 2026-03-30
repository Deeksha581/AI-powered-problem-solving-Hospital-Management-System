import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../../test/utils';
import InvoiceManagementPage from '../InvoiceManagementPage';
import { billingApi } from '@/api/billing';

vi.mock('@/api/billing');

const mockInvoices = [
  {
    invoiceId: 'inv-1',
    invoiceNumber: 'INV-2024-001',
    tenantId: 'tenant-1',
    patientId: 'patient-1',
    services: [
      { serviceName: 'Consultation', quantity: 1, unitPrice: 100, total: 100 },
      { serviceName: 'Lab Test', quantity: 2, unitPrice: 50, total: 100 },
    ],
    subtotal: 200,
    tax: 20,
    discount: 0,
    totalAmount: 220,
    status: 'Pending',
    dueDate: '2024-02-15T00:00:00Z',
    createdAt: '2024-01-15T10:00:00Z',
    s3DocumentKey: 'invoices/inv-1.pdf',
  },
  {
    invoiceId: 'inv-2',
    invoiceNumber: 'INV-2024-002',
    tenantId: 'tenant-1',
    patientId: 'patient-2',
    services: [
      { serviceName: 'Surgery', quantity: 1, unitPrice: 5000, total: 5000 },
    ],
    subtotal: 5000,
    tax: 500,
    discount: 100,
    totalAmount: 5400,
    status: 'Overdue',
    dueDate: '2024-01-10T00:00:00Z',
    createdAt: '2024-01-01T10:00:00Z',
    s3DocumentKey: 'invoices/inv-2.pdf',
  },
  {
    invoiceId: 'inv-3',
    invoiceNumber: 'INV-2024-003',
    tenantId: 'tenant-1',
    patientId: 'patient-3',
    services: [
      { serviceName: 'X-Ray', quantity: 1, unitPrice: 150, total: 150 },
    ],
    subtotal: 150,
    tax: 15,
    discount: 0,
    totalAmount: 165,
    status: 'Paid',
    dueDate: '2024-01-20T00:00:00Z',
    createdAt: '2024-01-10T10:00:00Z',
    s3DocumentKey: 'invoices/inv-3.pdf',
  },
];

const mockRevenueData = {
  totalRevenue: 5785,
  periodStart: '2024-01-01',
  periodEnd: '2024-01-31',
  revenueByDay: [
    { date: '2024-01-15', amount: 220 },
    { date: '2024-01-16', amount: 165 },
    { date: '2024-01-17', amount: 5400 },
  ],
  revenueByService: [
    { serviceName: 'Consultation', amount: 100 },
    { serviceName: 'Lab Test', amount: 100 },
    { serviceName: 'Surgery', amount: 5000 },
    { serviceName: 'X-Ray', amount: 150 },
  ],
};

describe('InvoiceManagementPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display loading state initially', () => {
    vi.mocked(billingApi.getInvoices).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );
    vi.mocked(billingApi.getRevenue).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithProviders(<InvoiceManagementPage />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display invoice data after loading', async () => {
    vi.mocked(billingApi.getInvoices).mockResolvedValue(mockInvoices);
    vi.mocked(billingApi.getRevenue).mockResolvedValue(mockRevenueData);

    renderWithProviders(<InvoiceManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Invoice Management')).toBeInTheDocument();
    });

    // Check outstanding invoices (Pending and Overdue, not Paid)
    expect(screen.getByText('Outstanding Invoices (2)')).toBeInTheDocument();
    expect(screen.getByText('INV-2024-001')).toBeInTheDocument();
    expect(screen.getByText('INV-2024-002')).toBeInTheDocument();
    expect(screen.queryByText('INV-2024-003')).not.toBeInTheDocument(); // Paid invoice not shown
  });

  it('should display revenue chart with total revenue', async () => {
    vi.mocked(billingApi.getInvoices).mockResolvedValue(mockInvoices);
    vi.mocked(billingApi.getRevenue).mockResolvedValue(mockRevenueData);

    renderWithProviders(<InvoiceManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Revenue Overview')).toBeInTheDocument();
    });

    expect(screen.getByText('$5,785')).toBeInTheDocument();
  });

  it('should open generate invoice dialog when button clicked', async () => {
    vi.mocked(billingApi.getInvoices).mockResolvedValue(mockInvoices);
    vi.mocked(billingApi.getRevenue).mockResolvedValue(mockRevenueData);

    renderWithProviders(<InvoiceManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Invoice Management')).toBeInTheDocument();
    });

    const generateButton = screen.getByRole('button', { name: /generate invoice/i });
    fireEvent.click(generateButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
      expect(screen.getByLabelText('Patient ID')).toBeInTheDocument();
    });
  });

  it('should generate invoice with form data', async () => {
    const user = userEvent.setup();
    vi.mocked(billingApi.getInvoices).mockResolvedValue(mockInvoices);
    vi.mocked(billingApi.getRevenue).mockResolvedValue(mockRevenueData);
    vi.mocked(billingApi.generateInvoice).mockResolvedValue(mockInvoices[0]);

    renderWithProviders(<InvoiceManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Invoice Management')).toBeInTheDocument();
    });

    // Open dialog
    const generateButton = screen.getByRole('button', { name: /generate invoice/i });
    await user.click(generateButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });

    // Fill form
    const patientIdInput = screen.getByLabelText('Patient ID');
    await user.type(patientIdInput, 'patient-123');

    const serviceNameInput = screen.getByLabelText('Service Name');
    await user.type(serviceNameInput, 'Consultation');

    const quantityInput = screen.getByLabelText('Quantity');
    await user.clear(quantityInput);
    await user.type(quantityInput, '1');

    const unitPriceInput = screen.getByLabelText('Unit Price');
    await user.clear(unitPriceInput);
    await user.type(unitPriceInput, '100');

    // Submit
    const submitButton = screen.getByRole('button', { name: /^generate$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(billingApi.generateInvoice).toHaveBeenCalledWith({
        patientId: 'patient-123',
        services: [
          { serviceName: 'Consultation', quantity: 1, unitPrice: 100 },
        ],
      });
    });
  });

  it('should open payment dialog when payment button clicked', async () => {
    const user = userEvent.setup();
    vi.mocked(billingApi.getInvoices).mockResolvedValue(mockInvoices);
    vi.mocked(billingApi.getRevenue).mockResolvedValue(mockRevenueData);

    renderWithProviders(<InvoiceManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Invoice Management')).toBeInTheDocument();
    });

    // Find and click payment button for first invoice
    const paymentButtons = screen.getAllByTitle('Record Payment');
    await user.click(paymentButtons[0]);

    await waitFor(() => {
      expect(screen.getByLabelText('Payment Amount')).toBeInTheDocument();
      expect(screen.getByText(/INV-2024-001/)).toBeInTheDocument();
    });
  });

  it('should record payment with form data', async () => {
    const user = userEvent.setup();
    vi.mocked(billingApi.getInvoices).mockResolvedValue(mockInvoices);
    vi.mocked(billingApi.getRevenue).mockResolvedValue(mockRevenueData);
    vi.mocked(billingApi.recordPayment).mockResolvedValue({
      paymentId: 'pay-1',
      invoiceId: 'inv-2',
      tenantId: 'tenant-1',
      amount: 5400,
      paymentMethod: 'Card',
      timestamp: '2024-01-20T10:00:00Z',
      recordedBy: 'user-1',
    });

    renderWithProviders(<InvoiceManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Invoice Management')).toBeInTheDocument();
    });

    // Open payment dialog for first invoice (inv-2, which is overdue and sorted first)
    const paymentButtons = screen.getAllByTitle('Record Payment');
    await user.click(paymentButtons[0]);

    await waitFor(() => {
      expect(screen.getByLabelText('Payment Amount')).toBeInTheDocument();
    });

    // Change payment method
    const paymentMethodSelect = screen.getByLabelText('Payment Method');
    await user.click(paymentMethodSelect);
    const cardOption = screen.getByRole('option', { name: 'Card' });
    await user.click(cardOption);

    // Submit
    const submitButton = screen.getByRole('button', { name: /^record payment$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(billingApi.recordPayment).toHaveBeenCalledWith({
        invoiceId: 'inv-2',
        amount: 5400,
        paymentMethod: 'Card',
      });
    });
  });

  it('should display error message when API call fails', async () => {
    vi.mocked(billingApi.getInvoices).mockRejectedValue(new Error('Network error'));
    vi.mocked(billingApi.getRevenue).mockResolvedValue(mockRevenueData);

    renderWithProviders(<InvoiceManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Network error')).toBeInTheDocument();
    });
  });

  it('should sort outstanding invoices by due date', async () => {
    vi.mocked(billingApi.getInvoices).mockResolvedValue(mockInvoices);
    vi.mocked(billingApi.getRevenue).mockResolvedValue(mockRevenueData);

    renderWithProviders(<InvoiceManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Outstanding Invoices (2)')).toBeInTheDocument();
    });

    const rows = screen.getAllByRole('row');
    // First row is header, second should be overdue (earliest due date), third should be pending
    expect(rows[1]).toHaveTextContent('INV-2024-002'); // Overdue, due 2024-01-10
    expect(rows[2]).toHaveTextContent('INV-2024-001'); // Pending, due 2024-02-15
  });

  it('should update revenue when date range changes', async () => {
    const user = userEvent.setup();
    vi.mocked(billingApi.getInvoices).mockResolvedValue(mockInvoices);
    vi.mocked(billingApi.getRevenue).mockResolvedValue(mockRevenueData);

    renderWithProviders(<InvoiceManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Revenue Overview')).toBeInTheDocument();
    });

    // Change date range
    const startDateInput = screen.getByLabelText('Start Date');
    await user.clear(startDateInput);
    await user.type(startDateInput, '2024-01-01');

    const endDateInput = screen.getByLabelText('End Date');
    await user.clear(endDateInput);
    await user.type(endDateInput, '2024-01-31');

    const updateButton = screen.getByRole('button', { name: /update/i });
    await user.click(updateButton);

    await waitFor(() => {
      expect(billingApi.getRevenue).toHaveBeenCalledWith('2024-01-01', '2024-01-31');
    });
  });
});
