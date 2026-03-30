import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../../test/utils';
import ExpiryAlertsPage from '../ExpiryAlertsPage';
import { inventoryApi } from '@/api/inventory';

vi.mock('@/api/inventory');

const mockAlerts = [
  {
    alertId: 'alert-1',
    itemId: 'item-1',
    itemName: 'Paracetamol 500mg',
    batchNumber: 'BATCH-001',
    quantity: 50,
    expiryDate: '2024-02-05T00:00:00Z',
    daysUntilExpiry: 5,
    isCritical: true,
    status: 'Active',
  },
  {
    alertId: 'alert-2',
    itemId: 'item-2',
    itemName: 'Insulin Injection',
    batchNumber: 'BATCH-002',
    quantity: 30,
    expiryDate: '2024-02-03T00:00:00Z',
    daysUntilExpiry: 3,
    isCritical: true,
    status: 'Active',
  },
  {
    alertId: 'alert-3',
    itemId: 'item-3',
    itemName: 'Antibiotic Cream',
    batchNumber: 'BATCH-003',
    quantity: 100,
    expiryDate: '2024-02-20T00:00:00Z',
    daysUntilExpiry: 20,
    isCritical: false,
    status: 'Active',
  },
  {
    alertId: 'alert-4',
    itemId: 'item-4',
    itemName: 'Cough Syrup',
    batchNumber: 'BATCH-004',
    quantity: 75,
    expiryDate: '2024-02-25T00:00:00Z',
    daysUntilExpiry: 25,
    isCritical: false,
    status: 'Active',
  },
];

describe('ExpiryAlertsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display loading state initially', () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithProviders(<ExpiryAlertsPage />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display expiry alerts after loading', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    expect(screen.getByText('Paracetamol 500mg')).toBeInTheDocument();
    expect(screen.getByText('Insulin Injection')).toBeInTheDocument();
    expect(screen.getByText('Antibiotic Cream')).toBeInTheDocument();
    expect(screen.getByText('Cough Syrup')).toBeInTheDocument();
  });

  it('should display correct alert counts in summary cards', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    // Verify counts using test IDs
    expect(screen.getByTestId('critical-count')).toHaveTextContent('2');
    expect(screen.getByTestId('warning-count')).toHaveTextContent('2');
    expect(screen.getByTestId('total-count')).toHaveTextContent('4');
  });

  it('should sort alerts by expiry date (earliest first)', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    // Get all rows in critical alerts table
    const criticalSection = screen.getByText('Critical Alerts - Expiring Within 7 Days').closest('div');
    expect(criticalSection).toBeInTheDocument();

    // Check that Insulin (3 days) appears before Paracetamol (5 days)
    const rows = screen.getAllByRole('row');
    const insulinRowIndex = rows.findIndex(row => row.textContent?.includes('Insulin Injection'));
    const paracetamolRowIndex = rows.findIndex(row => row.textContent?.includes('Paracetamol 500mg'));
    
    expect(insulinRowIndex).toBeLessThan(paracetamolRowIndex);
  });

  it('should display critical alerts section with correct items', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    // Verify critical section heading exists
    const criticalHeading = screen.getByText(/Critical Alerts.*Expiring Within 7 Days/i);
    expect(criticalHeading).toBeInTheDocument();

    // Verify critical items are present
    expect(screen.getByText('Paracetamol 500mg')).toBeInTheDocument();
    expect(screen.getByText('Insulin Injection')).toBeInTheDocument();
    expect(screen.getByText('BATCH-001')).toBeInTheDocument();
    expect(screen.getByText('BATCH-002')).toBeInTheDocument();
  });

  it('should display warning alerts section with correct items', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    // Verify warning section heading exists
    const warningHeading = screen.getByText(/Warning Alerts.*Expiring Within 8-30 Days/i);
    expect(warningHeading).toBeInTheDocument();

    // Verify warning items are present
    expect(screen.getByText('Antibiotic Cream')).toBeInTheDocument();
    expect(screen.getByText('Cough Syrup')).toBeInTheDocument();
    expect(screen.getByText('BATCH-003')).toBeInTheDocument();
    expect(screen.getByText('BATCH-004')).toBeInTheDocument();
  });

  it('should display days until expiry for each alert', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    expect(screen.getByText('3 days')).toBeInTheDocument();
    expect(screen.getByText('5 days')).toBeInTheDocument();
    expect(screen.getByText('20 days')).toBeInTheDocument();
    expect(screen.getByText('25 days')).toBeInTheDocument();
  });

  it('should toggle email notifications preference', async () => {
    const user = userEvent.setup();
    const consoleSpy = vi.spyOn(console, 'log');
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    const emailSwitch = screen.getByRole('checkbox', { name: /enable email notifications/i });
    expect(emailSwitch).toBeChecked();

    await user.click(emailSwitch);

    expect(consoleSpy).toHaveBeenCalledWith('Email notifications:', false);
  });

  it('should toggle critical only notifications preference', async () => {
    const user = userEvent.setup();
    const consoleSpy = vi.spyOn(console, 'log');
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    const criticalOnlySwitch = screen.getByRole('checkbox', { name: /send emails for critical alerts only/i });
    expect(criticalOnlySwitch).not.toBeChecked();

    await user.click(criticalOnlySwitch);

    expect(consoleSpy).toHaveBeenCalledWith('Critical only notifications:', true);
  });

  it('should disable critical only switch when email notifications are off', async () => {
    const user = userEvent.setup();
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    const emailSwitch = screen.getByRole('checkbox', { name: /enable email notifications/i });
    const criticalOnlySwitch = screen.getByRole('checkbox', { name: /send emails for critical alerts only/i });

    expect(criticalOnlySwitch).not.toBeDisabled();

    await user.click(emailSwitch);

    expect(criticalOnlySwitch).toBeDisabled();
  });

  it('should display no alerts message when there are no alerts', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue([]);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('No expiry alerts at this time')).toBeInTheDocument();
    });

    expect(screen.getByText('All medicines are within safe expiry periods')).toBeInTheDocument();
  });

  it('should display error message when API call fails', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockRejectedValue(new Error('Network error'));

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Network error')).toBeInTheDocument();
    });
  });

  it('should display batch numbers for each alert', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    expect(screen.getByText('BATCH-001')).toBeInTheDocument();
    expect(screen.getByText('BATCH-002')).toBeInTheDocument();
    expect(screen.getByText('BATCH-003')).toBeInTheDocument();
    expect(screen.getByText('BATCH-004')).toBeInTheDocument();
  });

  it('should display quantities for each alert', async () => {
    vi.mocked(inventoryApi.getExpiryAlerts).mockResolvedValue(mockAlerts);

    renderWithProviders(<ExpiryAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Medicine Expiry Alerts')).toBeInTheDocument();
    });

    const rows = screen.getAllByRole('row');
    const hasQuantity50 = rows.some(row => row.textContent?.includes('50'));
    const hasQuantity30 = rows.some(row => row.textContent?.includes('30'));
    const hasQuantity100 = rows.some(row => row.textContent?.includes('100'));
    const hasQuantity75 = rows.some(row => row.textContent?.includes('75'));

    expect(hasQuantity50).toBe(true);
    expect(hasQuantity30).toBe(true);
    expect(hasQuantity100).toBe(true);
    expect(hasQuantity75).toBe(true);
  });
});
