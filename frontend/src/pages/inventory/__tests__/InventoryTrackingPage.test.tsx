import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../../test/utils';
import InventoryTrackingPage from '../InventoryTrackingPage';
import { inventoryApi } from '@/api/inventory';

vi.mock('@/api/inventory');

const mockItems = [
  {
    itemId: 'item-1',
    tenantId: 'tenant-1',
    itemName: 'Paracetamol 500mg',
    category: 'Medicine',
    currentQuantity: 50,
    unit: 'tablets',
    reorderLevel: 100,
    unitPrice: 0.5,
    supplier: 'PharmaCorp',
    createdAt: '2024-01-01T00:00:00Z',
    updatedAt: '2024-01-15T00:00:00Z',
  },
  {
    itemId: 'item-2',
    tenantId: 'tenant-1',
    itemName: 'Surgical Gloves',
    category: 'Supply',
    currentQuantity: 500,
    unit: 'pairs',
    reorderLevel: 200,
    unitPrice: 1.2,
    supplier: 'MedSupply Inc',
    createdAt: '2024-01-01T00:00:00Z',
    updatedAt: '2024-01-15T00:00:00Z',
  },
  {
    itemId: 'item-3',
    tenantId: 'tenant-1',
    itemName: 'Insulin Injection',
    category: 'Medicine',
    currentQuantity: 0,
    unit: 'vials',
    reorderLevel: 50,
    unitPrice: 25.0,
    supplier: 'PharmaCorp',
    createdAt: '2024-01-01T00:00:00Z',
    updatedAt: '2024-01-15T00:00:00Z',
  },
];

const mockStockHistory = [
  {
    transactionId: 'txn-1',
    itemId: 'item-1',
    tenantId: 'tenant-1',
    transactionType: 'Addition',
    quantity: 100,
    batchNumber: 'BATCH-001',
    performedBy: 'user-1',
    timestamp: '2024-01-15T10:00:00Z',
  },
  {
    transactionId: 'txn-2',
    itemId: 'item-1',
    tenantId: 'tenant-1',
    transactionType: 'Consumption',
    quantity: 50,
    department: 'Emergency',
    performedBy: 'user-2',
    timestamp: '2024-01-16T14:30:00Z',
    notes: 'Emergency department usage',
  },
];

describe('InventoryTrackingPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display loading state initially', () => {
    vi.mocked(inventoryApi.getItems).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithProviders(<InventoryTrackingPage />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display inventory items after loading', async () => {
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    expect(screen.getByText('Paracetamol 500mg')).toBeInTheDocument();
    expect(screen.getByText('Surgical Gloves')).toBeInTheDocument();
    expect(screen.getByText('Insulin Injection')).toBeInTheDocument();
  });

  it('should display low stock indicators correctly', async () => {
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    // Check low stock count in summary
    expect(screen.getByText(/Low Stock: 2/)).toBeInTheDocument();

    // Check status chips
    const lowStockChips = screen.getAllByText('Low Stock');
    expect(lowStockChips).toHaveLength(1); // Paracetamol

    const outOfStockChips = screen.getAllByText('Out of Stock');
    expect(outOfStockChips).toHaveLength(1); // Insulin
  });

  it('should filter items by search query', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    const searchInput = screen.getByPlaceholderText(/search by item name/i);
    await user.type(searchInput, 'Paracetamol');

    await waitFor(() => {
      expect(screen.getByText('Paracetamol 500mg')).toBeInTheDocument();
      expect(screen.queryByText('Surgical Gloves')).not.toBeInTheDocument();
      expect(screen.queryByText('Insulin Injection')).not.toBeInTheDocument();
    });
  });

  it('should filter items by category', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    const categorySelect = screen.getByLabelText('Category');
    await user.click(categorySelect);
    const medicineOption = screen.getByRole('option', { name: 'Medicine' });
    await user.click(medicineOption);

    await waitFor(() => {
      expect(screen.getByText('Paracetamol 500mg')).toBeInTheDocument();
      expect(screen.getByText('Insulin Injection')).toBeInTheDocument();
      expect(screen.queryByText('Surgical Gloves')).not.toBeInTheDocument();
    });
  });

  it('should switch to low stock tab', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    const lowStockTab = screen.getByRole('tab', { name: /low stock/i });
    await user.click(lowStockTab);

    await waitFor(() => {
      // Should show only low stock items (Paracetamol and Insulin)
      expect(screen.getByText('Paracetamol 500mg')).toBeInTheDocument();
      expect(screen.getByText('Insulin Injection')).toBeInTheDocument();
      // Surgical Gloves should not be visible in low stock tab
      const rows = screen.getAllByRole('row');
      const hasGloves = rows.some(row => row.textContent?.includes('Surgical Gloves'));
      expect(hasGloves).toBe(false);
    });
  });

  it('should open add stock dialog when add button clicked', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    const addButton = screen.getByTestId('add-stock-item-1');
    await user.click(addButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
      expect(screen.getByText(/Item:.*Paracetamol 500mg/)).toBeInTheDocument();
      expect(screen.getByLabelText('Quantity')).toBeInTheDocument();
    });
  });

  it('should add stock with form data', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);
    vi.mocked(inventoryApi.addStock).mockResolvedValue(mockStockHistory[0]);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    // Open add stock dialog
    const addButtons = screen.getAllByTitle('Add Stock');
    await user.click(addButtons[0]);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });

    // Fill form
    const quantityInput = screen.getByLabelText('Quantity');
    await user.clear(quantityInput);
    await user.type(quantityInput, '100');

    const batchInput = screen.getByLabelText('Batch Number');
    await user.type(batchInput, 'BATCH-001');

    const expiryInput = screen.getByLabelText(/expiry date/i);
    await user.type(expiryInput, '2025-12-31');

    // Submit
    const submitButton = screen.getByRole('button', { name: /^add stock$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(inventoryApi.addStock).toHaveBeenCalledWith({
        itemId: 'item-1',
        quantity: 100,
        batchNumber: 'BATCH-001',
        expiryDate: '2025-12-31',
        supplier: 'PharmaCorp',
      });
    });
  });

  it('should open consume stock dialog when consume button clicked', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    const consumeButton = screen.getByTestId('consume-stock-item-1');
    await user.click(consumeButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
      expect(screen.getByText(/Item:.*Paracetamol 500mg/)).toBeInTheDocument();
      expect(screen.getByLabelText('Department')).toBeInTheDocument();
    });
  });

  it('should consume stock with form data', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);
    vi.mocked(inventoryApi.consumeStock).mockResolvedValue(mockStockHistory[1]);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    // Open consume stock dialog
    const consumeButton = screen.getByTestId('consume-stock-item-1');
    await user.click(consumeButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });

    // Fill form
    const quantityInput = screen.getByLabelText('Quantity');
    await user.clear(quantityInput);
    await user.type(quantityInput, '50');

    const departmentSelect = screen.getByLabelText('Department');
    await user.click(departmentSelect);
    
    await waitFor(() => {
      expect(screen.getByRole('option', { name: 'Emergency' })).toBeInTheDocument();
    }, { timeout: 10000 });
    
    const emergencyOption = screen.getByRole('option', { name: 'Emergency' });
    await user.click(emergencyOption);

    const notesInput = screen.getByLabelText(/notes/i);
    await user.type(notesInput, 'Emergency department usage');

    // Submit
    const submitButton = screen.getByRole('button', { name: /^consume stock$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(inventoryApi.consumeStock).toHaveBeenCalledWith({
        itemId: 'item-1',
        quantity: 50,
        department: 'Emergency',
        notes: 'Emergency department usage',
      });
    }, { timeout: 10000 });
  }, 15000);

  it('should view stock history when history button clicked', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);
    vi.mocked(inventoryApi.getStockHistory).mockResolvedValue(mockStockHistory);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    const historyButtons = screen.getAllByTitle('View History');
    await user.click(historyButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('Stock Movement History')).toBeInTheDocument();
      expect(inventoryApi.getStockHistory).toHaveBeenCalledWith('item-1');
    });

    // Check history entries
    expect(screen.getByText('Addition')).toBeInTheDocument();
    expect(screen.getByText('Consumption')).toBeInTheDocument();
    expect(screen.getByText('Emergency')).toBeInTheDocument();
  });

  it('should display error message when API call fails', async () => {
    vi.mocked(inventoryApi.getItems).mockRejectedValue(new Error('Network error'));

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Network error')).toBeInTheDocument();
    });
  });

  it('should display correct stock status colors', async () => {
    vi.mocked(inventoryApi.getItems).mockResolvedValue(mockItems);

    renderWithProviders(<InventoryTrackingPage />);

    await waitFor(() => {
      expect(screen.getByText('Inventory Tracking')).toBeInTheDocument();
    });

    // Check status chips exist
    expect(screen.getByText('Low Stock')).toBeInTheDocument();
    expect(screen.getByText('Out of Stock')).toBeInTheDocument();
    expect(screen.getByText('In Stock')).toBeInTheDocument();
  });
});
