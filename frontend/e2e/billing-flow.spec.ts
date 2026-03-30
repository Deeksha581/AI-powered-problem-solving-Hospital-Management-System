/**
 * End-to-End Tests: Invoice Generation and Payment Flow
 * 
 * Tests the complete billing workflow including:
 * - Generating invoices for patients
 * - Recording payments
 * - Tracking payment status
 * - Managing insurance claims
 * - Revenue reporting
 */

import { test, expect } from '@playwright/test';
import { AuthHelper } from './utils/auth-helper';
import { ApiMock } from './utils/api-mock';
import { testPatients, testInvoices } from './fixtures/test-data';

test.describe('Invoice Generation and Payment Flow', () => {
  let authHelper: AuthHelper;
  let apiMock: ApiMock;

  test.beforeEach(async ({ page }) => {
    authHelper = new AuthHelper(page);
    apiMock = new ApiMock(page);
    
    // Setup API mocks
    await apiMock.setupAllMocks();
    
    // Login as billing staff
    await authHelper.login('billing');
  });

  test('should display invoice list and allow filtering', async ({ page }) => {
    await page.goto('/billing/invoices');

    // Verify invoice list is displayed
    await expect(page.locator('[data-testid="invoice-list"]')).toBeVisible();
    await expect(page.locator('[data-testid="invoice-item"]')).toHaveCount(1);

    // Verify invoice information
    await expect(page.locator('[data-testid="invoice-number"]')).toContainText('INV-2024-001');
    await expect(page.locator('[data-testid="patient-name"]')).toContainText('John Doe');
    await expect(page.locator('[data-testid="invoice-amount"]')).toContainText('$247.50');
    await expect(page.locator('[data-testid="invoice-status"]')).toContainText('Pending');

    // Test status filter
    await page.selectOption('[data-testid="status-filter"]', 'Pending');
    await expect(page.locator('[data-testid="invoice-item"]')).toHaveCount(1);

    await page.selectOption('[data-testid="status-filter"]', 'Paid');
    await expect(page.locator('[data-testid="invoice-item"]')).toHaveCount(0);
    await expect(page.locator('[data-testid="no-invoices-message"]')).toBeVisible();

    // Reset filter
    await page.selectOption('[data-testid="status-filter"]', 'All');
    await expect(page.locator('[data-testid="invoice-item"]')).toHaveCount(1);
  });

  test('should generate new invoice', async ({ page }) => {
    await page.goto('/billing/invoices');

    // Click create invoice button
    await page.click('[data-testid="create-invoice-button"]');

    // Verify invoice creation form
    await expect(page.locator('[data-testid="invoice-form"]')).toBeVisible();

    // Select patient
    await page.selectOption('[data-testid="patient-select"]', 'PAT-001');
    await expect(page.locator('[data-testid="selected-patient-name"]')).toContainText('John Doe');

    // Add services
    await page.click('[data-testid="add-service-button"]');
    await page.fill('[data-testid="service-name-0"]', 'Consultation');
    await page.fill('[data-testid="service-quantity-0"]', '1');
    await page.fill('[data-testid="service-price-0"]', '150.00');

    await page.click('[data-testid="add-service-button"]');
    await page.fill('[data-testid="service-name-1"]', 'Blood Test');
    await page.fill('[data-testid="service-quantity-1"]', '1');
    await page.fill('[data-testid="service-price-1"]', '75.00');

    // Verify total calculation
    await expect(page.locator('[data-testid="subtotal"]')).toContainText('$225.00');
    await expect(page.locator('[data-testid="tax"]')).toContainText('$22.50');
    await expect(page.locator('[data-testid="total"]')).toContainText('$247.50');

    // Set due date
    const futureDate = new Date();
    futureDate.setDate(futureDate.getDate() + 30);
    await page.fill('[data-testid="due-date-input"]', futureDate.toISOString().split('T')[0]);

    // Save invoice
    await page.click('[data-testid="save-invoice-button"]');

    // Verify success message
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="success-message"]')).toContainText('Invoice created successfully');

    // Verify redirect to invoice list
    await expect(page).toHaveURL(/\/billing\/invoices/);
    await expect(page.locator('[data-testid="invoice-item"]')).toHaveCount(2);
  });

  test('should view invoice details', async ({ page }) => {
    await page.goto('/billing/invoices');

    // Click on invoice to view details
    await page.click('[data-testid="invoice-item"]');

    // Verify invoice details page
    await expect(page).toHaveURL(/\/billing\/invoices\/inv-001/);
    await expect(page.locator('[data-testid="invoice-header"]')).toBeVisible();
    await expect(page.locator('[data-testid="invoice-number"]')).toContainText('INV-2024-001');

    // Verify patient information
    await expect(page.locator('[data-testid="patient-info"]')).toContainText('John Doe');
    await expect(page.locator('[data-testid="patient-id"]')).toContainText('PAT-001');

    // Verify services
    await expect(page.locator('[data-testid="service-item"]')).toHaveCount(2);
    await expect(page.locator('[data-testid="service-name"]').first()).toContainText('Consultation');
    await expect(page.locator('[data-testid="service-amount"]').first()).toContainText('$150.00');

    // Verify totals
    await expect(page.locator('[data-testid="invoice-subtotal"]')).toContainText('$225.00');
    await expect(page.locator('[data-testid="invoice-tax"]')).toContainText('$22.50');
    await expect(page.locator('[data-testid="invoice-total"]')).toContainText('$247.50');

    // Verify status and dates
    await expect(page.locator('[data-testid="invoice-status"]')).toContainText('Pending');
    await expect(page.locator('[data-testid="due-date"]')).toContainText('2024-02-15');
  });

  test('should record payment for invoice', async ({ page }) => {
    await page.goto('/billing/invoices/inv-001');

    // Click record payment button
    await page.click('[data-testid="record-payment-button"]');

    // Verify payment form
    await expect(page.locator('[data-testid="payment-form"]')).toBeVisible();
    await expect(page.locator('[data-testid="invoice-amount"]')).toContainText('$247.50');

    // Fill payment details
    await page.fill('[data-testid="payment-amount"]', '247.50');
    await page.selectOption('[data-testid="payment-method"]', 'Card');
    await page.fill('[data-testid="transaction-id"]', 'TXN-123456');
    await page.fill('[data-testid="payment-notes"]', 'Full payment received');

    // Submit payment
    await page.click('[data-testid="submit-payment-button"]');

    // Verify success message
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="success-message"]')).toContainText('Payment recorded successfully');

    // Verify invoice status updated
    await expect(page.locator('[data-testid="invoice-status"]')).toContainText('Paid');
    await expect(page.locator('[data-testid="payment-history"]')).toBeVisible();
    await expect(page.locator('[data-testid="payment-item"]')).toHaveCount(1);
    await expect(page.locator('[data-testid="payment-amount"]')).toContainText('$247.50');
    await expect(page.locator('[data-testid="payment-method"]')).toContainText('Card');
  });

  test('should handle partial payments', async ({ page }) => {
    await page.goto('/billing/invoices/inv-001');

    // Record first partial payment
    await page.click('[data-testid="record-payment-button"]');
    await page.fill('[data-testid="payment-amount"]', '100.00');
    await page.selectOption('[data-testid="payment-method"]', 'Cash');
    await page.click('[data-testid="submit-payment-button"]');

    // Verify partial payment status
    await expect(page.locator('[data-testid="invoice-status"]')).toContainText('Partially Paid');
    await expect(page.locator('[data-testid="remaining-balance"]')).toContainText('$147.50');

    // Record second partial payment
    await page.click('[data-testid="record-payment-button"]');
    await page.fill('[data-testid="payment-amount"]', '147.50');
    await page.selectOption('[data-testid="payment-method"]', 'Online');
    await page.click('[data-testid="submit-payment-button"]');

    // Verify full payment status
    await expect(page.locator('[data-testid="invoice-status"]')).toContainText('Paid');
    await expect(page.locator('[data-testid="remaining-balance"]')).toContainText('$0.00');
    await expect(page.locator('[data-testid="payment-item"]')).toHaveCount(2);
  });

  test('should manage insurance claims', async ({ page }) => {
    await page.goto('/billing/claims');

    // Verify claims list
    await expect(page.locator('[data-testid="claims-list"]')).toBeVisible();

    // Create new claim
    await page.click('[data-testid="create-claim-button"]');
    await expect(page.locator('[data-testid="claim-form"]')).toBeVisible();

    // Fill claim details
    await page.selectOption('[data-testid="patient-select"]', 'PAT-001');
    await page.selectOption('[data-testid="invoice-select"]', 'inv-001');
    await page.fill('[data-testid="insurance-provider"]', 'Blue Cross Blue Shield');
    await page.fill('[data-testid="policy-number"]', 'BCBS-123456789');
    await page.fill('[data-testid="claim-amount"]', '247.50');

    // Add treatment codes
    await page.fill('[data-testid="treatment-codes"]', '99213, 85025');

    // Mock claim creation
    await page.route('**/api/v1/billing/claims', async route => {
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            id: 'claim-001',
            claimNumber: 'CLM-2024-001',
            patientId: 'PAT-001',
            invoiceId: 'inv-001',
            insuranceProvider: 'Blue Cross Blue Shield',
            policyNumber: 'BCBS-123456789',
            claimAmount: 247.50,
            status: 'Submitted',
            treatmentCodes: ['99213', '85025'],
            submittedAt: new Date().toISOString()
          }
        })
      });
    });

    // Submit claim
    await page.click('[data-testid="submit-claim-button"]');

    // Verify success
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="success-message"]')).toContainText('Insurance claim submitted successfully');

    // Verify claim appears in list
    await expect(page.locator('[data-testid="claim-item"]')).toHaveCount(1);
    await expect(page.locator('[data-testid="claim-number"]')).toContainText('CLM-2024-001');
    await expect(page.locator('[data-testid="claim-status"]')).toContainText('Submitted');
  });

  test('should update claim status', async ({ page }) => {
    // Mock existing claim
    await page.route('**/api/v1/billing/claims', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: [{
            id: 'claim-001',
            claimNumber: 'CLM-2024-001',
            patientName: 'John Doe',
            insuranceProvider: 'Blue Cross Blue Shield',
            claimAmount: 247.50,
            status: 'Under_Review',
            submittedAt: '2024-01-15'
          }]
        })
      });
    });

    await page.goto('/billing/claims');

    // Click on claim to view details
    await page.click('[data-testid="claim-item"]');

    // Update claim status
    await page.click('[data-testid="update-status-button"]');
    await page.selectOption('[data-testid="status-select"]', 'Approved');
    await page.fill('[data-testid="status-notes"]', 'Claim approved for full amount');

    // Mock status update
    await page.route('**/api/v1/billing/claims/claim-001', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            id: 'claim-001',
            status: 'Approved',
            updatedAt: new Date().toISOString()
          }
        })
      });
    });

    // Save status update
    await page.click('[data-testid="save-status-button"]');

    // Verify success
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="claim-status"]')).toContainText('Approved');
  });

  test('should generate revenue report', async ({ page }) => {
    await page.goto('/billing/revenue');

    // Set date range
    const startDate = new Date();
    startDate.setMonth(startDate.getMonth() - 1);
    const endDate = new Date();

    await page.fill('[data-testid="start-date"]', startDate.toISOString().split('T')[0]);
    await page.fill('[data-testid="end-date"]', endDate.toISOString().split('T')[0]);

    // Mock revenue data
    await page.route('**/api/v1/billing/revenue*', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            totalRevenue: 15750.00,
            paidInvoices: 45,
            pendingInvoices: 12,
            averageInvoiceAmount: 350.00,
            dailyRevenue: [
              { date: '2024-01-01', amount: 1250.00 },
              { date: '2024-01-02', amount: 890.00 },
              { date: '2024-01-03', amount: 1450.00 }
            ]
          }
        })
      });
    });

    // Generate report
    await page.click('[data-testid="generate-report-button"]');

    // Verify report data
    await expect(page.locator('[data-testid="total-revenue"]')).toContainText('$15,750.00');
    await expect(page.locator('[data-testid="paid-invoices"]')).toContainText('45');
    await expect(page.locator('[data-testid="pending-invoices"]')).toContainText('12');
    await expect(page.locator('[data-testid="average-invoice"]')).toContainText('$350.00');

    // Verify chart is displayed
    await expect(page.locator('[data-testid="revenue-chart"]')).toBeVisible();

    // Export report
    await page.click('[data-testid="export-report-button"]');
    
    // Verify download initiated (check for download attribute or mock download)
    const downloadPromise = page.waitForEvent('download');
    await page.click('[data-testid="download-pdf-button"]');
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toContain('revenue-report');
  });
});