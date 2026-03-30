import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../../test/utils';
import PurchaseOrderPage from '../PurchaseOrderPage';
import { inventoryApi } from '@/api/inventory';

vi.mock('@/api/inventory');

const mockPurchaseOrders = [
  {
    poId: 'po-1',
    poNumber: 'PO-2024-001',
    tenantId: 'tenant-1',
    supplierId: 'supplier-1',
    supplierName: 'PharmaCorp',
    items: [
      { itemId: 'item-1', itemName: 'Paracetamol 500mg', quantity: 1000, unitPrice: 0.5 },
      { itemId: 'item-2', itemName: 'Insulin Injection', quantity: 100, unitPrice: 25.0 },
    ],
    totalAmount: 3000,
    status: 'Sent',
    expectedDeliveryDate: '2024-02-10T00:00:00Z',
    createdAt: '2024-01-15T00:00:00Z',
    createdBy: 'user-1',
  },
  {
    poId: 'po-2',
    poNumber: 'PO-2024-002',
    tenantId: 'tenant-1',
    supplierId: 'supplier-2',
    supplierName: 'MedSupply Inc',
    items: [
      { itemId: 'item-3', itemName: 'Surgical Gloves', quantity: 2000, unitPrice: 1.2 },
    ],
    totalAmount: 2400,
    status: 'Created',
    expectedDeliveryDate: '2024-02-05T00:00:00Z',
    createdAt: '2024-01-20T00:00:00Z',
    createdBy: 'user-1',
  },
  {
    poId: 'po-3',
    poNumber: 'PO-2024-003',
    tenantId: 'tenant-1',
    supplierId: 'supplier-1',
    supplierName: 'PharmaCorp',
    items: [
      { itemId: 'item-4', itemName: 'Antibiotic Cream', quantity: 500, unitPrice: 5.0 },
    ],
    totalAmount: 2500,
    status: 'Received',
    expectedDeliveryDate: '2024-01-25T00:00:00Z',
    actualDeliveryDate: '2024-01-26T00:00:00Z',
    createdAt: '2024-01-10T00:00:00Z',
    createdBy: 'user-1',
  },
];

const mockDemandForecasts = [
  {
    itemId: 'item-1',
    itemName: 'Paracetamol 500mg',
    forecastPeriod: '30 days',
    predictedDemand: 800,
    confidenceIntervalLower: 700,
    confidenceIntervalUpper: 900,
    recommendedReorderQuantity: 1000,
    currentStock: 50,
    generatedAt: '2024-01-20T00:00:00Z',
  },
  {
    itemId: 'item-2',
    itemName: 'Insulin Injection',
    forecastPeriod: '30 days',
    predictedDemand: 150,
    confidenceIntervalLower: 120,
    confidenceIntervalUpper: 180,
    recommendedReorderQuantity: 200,
    currentStock: 0,
    generatedAt: '2024-01-20T00:00:00Z',
  },
  {
    itemId: 'item-3',
    itemName: 'Surgical Gloves',
    forecastPeriod: '30 days',
    predictedDemand: 1500,
    confidenceIntervalLower: 1300,
    confidenceIntervalUpper: 1700,
    recommendedReorderQuantity: 2000,
    currentStock: 500,
    generatedAt: '2024-01-20T00:00:00Z',
  },
];

describe('PurchaseOrderPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display loading state initially', () => {
    vi.mocked(inventoryApi.getPurchaseOrders).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );
    vi.mocked(inventoryApi.getDemandForecasts).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithProviders(<PurchaseOrderPage />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display purchase orders after loading', async () => {
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    // Check pending orders (Created and Sent status) - default tab
    await waitFor(() => {
      expect(screen.getByText('PO-2024-001')).toBeInTheDocument();
      expect(screen.getByText('PO-2024-002')).toBeInTheDocument();
    });
    
    // PO-2024-003 is received, so switch to all orders tab to see it
    const user = userEvent.setup();
    const allOrdersTab = screen.getByRole('tab', { name: /all orders/i });
    await user.click(allOrdersTab);
    
    await waitFor(() => {
      expect(screen.getByText('PO-2024-003')).toBeInTheDocument();
    });
  });

  it('should display pending orders count correctly', async () => {
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    // Pending orders are those not Received or Cancelled (Created and Sent)
    expect(screen.getByRole('tab', { name: /pending orders \(2\)/i })).toBeInTheDocument();
  });

  it('should sort pending orders by expected delivery date', async () => {
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    const rows = screen.getAllByRole('row');
    // PO-2024-002 (Feb 5) should appear before PO-2024-001 (Feb 10)
    const po2Index = rows.findIndex(row => row.textContent?.includes('PO-2024-002'));
    const po1Index = rows.findIndex(row => row.textContent?.includes('PO-2024-001'));
    
    expect(po2Index).toBeLessThan(po1Index);
  });

  it('should open create PO dialog when button clicked', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    const createButton = screen.getByRole('button', { name: /create purchase order/i });
    await user.click(createButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
      expect(screen.getByLabelText('Supplier ID')).toBeInTheDocument();
    });
  });

  it('should create purchase order with form data', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);
    vi.mocked(inventoryApi.createPurchaseOrder).mockResolvedValue(mockPurchaseOrders[0]);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    // Open create dialog
    const createButton = screen.getByRole('button', { name: /create purchase order/i });
    await user.click(createButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });

    // Fill form
    const supplierIdInput = screen.getByLabelText('Supplier ID');
    await user.type(supplierIdInput, 'supplier-1');

    const supplierNameInput = screen.getByLabelText('Supplier Name');
    await user.type(supplierNameInput, 'PharmaCorp');

    const itemIdInput = screen.getByLabelText('Item ID');
    await user.type(itemIdInput, 'item-1');

    const itemNameInput = screen.getByLabelText('Item Name');
    await user.type(itemNameInput, 'Paracetamol 500mg');

    const quantityInput = screen.getByLabelText('Quantity');
    await user.clear(quantityInput);
    await user.type(quantityInput, '1000');

    const unitPriceInput = screen.getByLabelText('Unit Price');
    await user.clear(unitPriceInput);
    await user.type(unitPriceInput, '0.5');

    const deliveryDateInput = screen.getByLabelText('Expected Delivery Date');
    await user.type(deliveryDateInput, '2024-02-10');

    // Submit
    const submitButton = screen.getByRole('button', { name: /^create po$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(inventoryApi.createPurchaseOrder).toHaveBeenCalledWith({
        supplierId: 'supplier-1',
        supplierName: 'PharmaCorp',
        items: [
          { itemId: 'item-1', itemName: 'Paracetamol 500mg', quantity: 1000, unitPrice: 0.5 },
        ],
        expectedDeliveryDate: '2024-02-10',
      });
    }, { timeout: 15000 });
  }, 20000);

  it('should open update status dialog when edit button clicked', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    const editButtons = screen.getAllByTitle('Update Status');
    await user.click(editButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('Update Purchase Order Status')).toBeInTheDocument();
      expect(screen.getByLabelText('Status')).toBeInTheDocument();
    });
  });

  it('should update PO status with form data', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);
    vi.mocked(inventoryApi.updatePOStatus).mockResolvedValue({
      ...mockPurchaseOrders[0],
      status: 'Received',
      actualDeliveryDate: '2024-02-10T00:00:00Z',
    });

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    // Open update status dialog
    const editButtons = screen.getAllByTitle('Update Status');
    await user.click(editButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('Update Purchase Order Status')).toBeInTheDocument();
    });

    // Change status to Received
    const statusSelect = screen.getByLabelText('Status');
    await user.click(statusSelect);
    const receivedOption = screen.getByRole('option', { name: 'Received' });
    await user.click(receivedOption);

    // Fill actual delivery date
    await waitFor(() => {
      expect(screen.getByLabelText('Actual Delivery Date')).toBeInTheDocument();
    });

    const deliveryDateInput = screen.getByLabelText('Actual Delivery Date');
    await user.type(deliveryDateInput, '2024-02-10');

    // Submit
    const submitButton = screen.getByRole('button', { name: /^update status$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(inventoryApi.updatePOStatus).toHaveBeenCalledWith('po-2', {
        status: 'Received',
        actualDeliveryDate: '2024-02-10',
      });
    });
  });

  it('should switch to all orders tab', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    const allOrdersTab = screen.getByRole('tab', { name: /all orders/i });
    await user.click(allOrdersTab);

    await waitFor(() => {
      expect(screen.getByText('All Purchase Orders')).toBeInTheDocument();
    });

    // Should show all orders including received ones
    expect(screen.getByText('PO-2024-001')).toBeInTheDocument();
    expect(screen.getByText('PO-2024-002')).toBeInTheDocument();
    expect(screen.getByText('PO-2024-003')).toBeInTheDocument();
  });

  it('should switch to demand forecasts tab', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    const forecastsTab = screen.getByRole('tab', { name: /demand forecasts/i });
    await user.click(forecastsTab);

    await waitFor(() => {
      expect(screen.getByText('AI-Powered Demand Forecasts')).toBeInTheDocument();
    });

    expect(screen.getByText('Detailed Forecast Data')).toBeInTheDocument();
  });

  it('should display demand forecast data correctly', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    // Switch to forecasts tab
    const forecastsTab = screen.getByRole('tab', { name: /demand forecasts/i });
    await user.click(forecastsTab);

    await waitFor(() => {
      expect(screen.getByText('AI-Powered Demand Forecasts')).toBeInTheDocument();
    });

    // Check forecast items
    expect(screen.getByText('Paracetamol 500mg')).toBeInTheDocument();
    expect(screen.getByText('Insulin Injection')).toBeInTheDocument();
    expect(screen.getByText('Surgical Gloves')).toBeInTheDocument();

    // Check predicted demand values
    expect(screen.getByText('800')).toBeInTheDocument();
    expect(screen.getByText('150')).toBeInTheDocument();
    expect(screen.getByText('1500')).toBeInTheDocument();
  });

  it('should display AI recommended reorder quantities', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    // Switch to forecasts tab
    const forecastsTab = screen.getByRole('tab', { name: /demand forecasts/i });
    await user.click(forecastsTab);

    await waitFor(() => {
      expect(screen.getByText('AI-Powered Demand Forecasts')).toBeInTheDocument();
    });

    // Check recommended reorder quantities
    expect(screen.getByText('1000 units')).toBeInTheDocument();
    expect(screen.getByText('200 units')).toBeInTheDocument();
    expect(screen.getByText('2000 units')).toBeInTheDocument();
  });

  it('should display confidence intervals for forecasts', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    // Switch to forecasts tab
    const forecastsTab = screen.getByRole('tab', { name: /demand forecasts/i });
    await user.click(forecastsTab);

    await waitFor(() => {
      expect(screen.getByText('AI-Powered Demand Forecasts')).toBeInTheDocument();
    });

    // Check confidence intervals
    expect(screen.getByText('700 - 900')).toBeInTheDocument();
    expect(screen.getByText('120 - 180')).toBeInTheDocument();
    expect(screen.getByText('1300 - 1700')).toBeInTheDocument();
  });

  it('should display error message when API call fails', async () => {
    vi.mocked(inventoryApi.getPurchaseOrders).mockRejectedValue(new Error('Network error'));
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Network error')).toBeInTheDocument();
    });
  });

  it('should calculate total amount in create PO form', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    // Open create dialog
    const createButton = screen.getByRole('button', { name: /create purchase order/i });
    await user.click(createButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });

    // Fill item details
    const quantityInput = screen.getByLabelText('Quantity');
    await user.clear(quantityInput);
    await user.type(quantityInput, '100');

    const unitPriceInput = screen.getByLabelText('Unit Price');
    await user.clear(unitPriceInput);
    await user.type(unitPriceInput, '10');

    // Check total calculation
    await waitFor(() => {
      expect(screen.getByText('Total Amount: $1,000')).toBeInTheDocument();
    });
  });

  it('should disable edit button for received and cancelled orders', async () => {
    vi.mocked(inventoryApi.getPurchaseOrders).mockResolvedValue(mockPurchaseOrders);
    vi.mocked(inventoryApi.getDemandForecasts).mockResolvedValue(mockDemandForecasts);

    renderWithProviders(<PurchaseOrderPage />);

    await waitFor(() => {
      expect(screen.getByText('Purchase Order Management')).toBeInTheDocument();
    });

    // Switch to all orders tab to see received orders
    const user = userEvent.setup();
    const allOrdersTab = screen.getByRole('tab', { name: /all orders/i });
    await user.click(allOrdersTab);

    await waitFor(() => {
      expect(screen.getByText('All Purchase Orders')).toBeInTheDocument();
      expect(screen.getByText('PO-2024-003')).toBeInTheDocument();
    });

    // Check that the button for the received order (po-3) is disabled
    const receivedOrderButton = screen.getByTestId('update-status-all-po-3');
    expect(receivedOrderButton).toBeDisabled();
    
    // Check that buttons for pending orders are not disabled
    const createdOrderButton = screen.getByTestId('update-status-all-po-2');
    expect(createdOrderButton).not.toBeDisabled();
  });
});
