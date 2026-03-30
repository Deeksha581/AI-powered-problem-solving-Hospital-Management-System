import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../../test/utils';
import InsuranceClaimsPage from '../InsuranceClaimsPage';
import { billingApi } from '@/api/billing';

vi.mock('@/api/billing');

const mockClaims = [
  {
    claimId: 'claim-1',
    claimNumber: 'CLM-2024-001',
    tenantId: 'tenant-1',
    patientId: 'patient-1',
    invoiceId: 'inv-1',
    insuranceProvider: 'Blue Cross',
    policyNumber: 'BC123456',
    claimAmount: 1000,
    status: 'Submitted',
    treatmentCodes: ['CPT-99213', 'CPT-80053'],
    submittedAt: '2024-01-15T10:00:00Z',
    updatedAt: '2024-01-15T10:00:00Z',
    supportingDocuments: ['doc1.pdf'],
  },
  {
    claimId: 'claim-2',
    claimNumber: 'CLM-2024-002',
    tenantId: 'tenant-1',
    patientId: 'patient-2',
    invoiceId: 'inv-2',
    insuranceProvider: 'Aetna',
    policyNumber: 'AET789012',
    claimAmount: 5000,
    status: 'Under_Review',
    treatmentCodes: ['CPT-99285'],
    submittedAt: '2024-01-10T10:00:00Z',
    updatedAt: '2024-01-12T10:00:00Z',
    supportingDocuments: [],
  },
  {
    claimId: 'claim-3',
    claimNumber: 'CLM-2024-003',
    tenantId: 'tenant-1',
    patientId: 'patient-3',
    invoiceId: 'inv-3',
    insuranceProvider: 'UnitedHealth',
    policyNumber: 'UH345678',
    claimAmount: 750,
    status: 'Approved',
    treatmentCodes: ['CPT-70450'],
    submittedAt: '2024-01-05T10:00:00Z',
    updatedAt: '2024-01-08T10:00:00Z',
    supportingDocuments: ['doc2.pdf'],
  },
  {
    claimId: 'claim-4',
    claimNumber: 'CLM-2024-004',
    tenantId: 'tenant-1',
    patientId: 'patient-4',
    invoiceId: 'inv-4',
    insuranceProvider: 'Cigna',
    policyNumber: 'CIG901234',
    claimAmount: 300,
    status: 'Rejected',
    treatmentCodes: ['CPT-99214'],
    submittedAt: '2024-01-03T10:00:00Z',
    updatedAt: '2024-01-06T10:00:00Z',
    supportingDocuments: [],
  },
];

const mockFraudAlerts = [
  {
    alertId: 'alert-1',
    anomalyId: 'anomaly-1',
    transactionId: 'txn-1',
    transactionType: 'billing',
    anomalyScore: 0.85,
    reason: 'Duplicate billing detected for same service within 24 hours',
    detectedAt: '2024-01-15T14:30:00Z',
    status: 'Open',
    requiresSupervisorApproval: true,
  },
  {
    alertId: 'alert-2',
    anomalyId: 'anomaly-2',
    transactionId: 'txn-2',
    transactionType: 'billing',
    anomalyScore: 0.65,
    reason: 'Unusual service combination detected',
    detectedAt: '2024-01-14T09:15:00Z',
    status: 'Open',
    requiresSupervisorApproval: false,
  },
];

describe('InsuranceClaimsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display loading state initially', () => {
    vi.mocked(billingApi.getClaims).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );
    vi.mocked(billingApi.getFraudAlerts).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithProviders(<InsuranceClaimsPage />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display claims data after loading', async () => {
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Insurance Claims')).toBeInTheDocument();
    });

    // Check metrics
    expect(screen.getByText('Total Claims')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();
    expect(screen.getByText('Approval Rate')).toBeInTheDocument();
    expect(screen.getByText('25.0%')).toBeInTheDocument(); // 1 approved out of 4
    expect(screen.getByText('Fraud Alerts')).toBeInTheDocument();
    expect(screen.getByText('2')).toBeInTheDocument();
  });

  it('should display all claims in the table', async () => {
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Insurance Claims')).toBeInTheDocument();
    });

    expect(screen.getByText('CLM-2024-001')).toBeInTheDocument();
    expect(screen.getByText('CLM-2024-002')).toBeInTheDocument();
    expect(screen.getByText('CLM-2024-003')).toBeInTheDocument();
    expect(screen.getByText('CLM-2024-004')).toBeInTheDocument();
  });

  it('should filter claims by status', async () => {
    const user = userEvent.setup();
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Insurance Claims')).toBeInTheDocument();
    });

    // Click on "Approved" tab
    const approvedTab = screen.getByRole('tab', { name: 'Approved' });
    await user.click(approvedTab);

    await waitFor(() => {
      // Should only show approved claim
      expect(screen.getByText('CLM-2024-003')).toBeInTheDocument();
      expect(screen.queryByText('CLM-2024-001')).not.toBeInTheDocument();
      expect(screen.queryByText('CLM-2024-002')).not.toBeInTheDocument();
      expect(screen.queryByText('CLM-2024-004')).not.toBeInTheDocument();
    });
  });

  it('should display fraud alerts with anomaly scores', async () => {
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Fraud Detection Alerts')).toBeInTheDocument();
    });

    expect(screen.getByText('Anomaly Score: 0.85')).toBeInTheDocument();
    expect(screen.getByText('Duplicate billing detected for same service within 24 hours')).toBeInTheDocument();
    expect(screen.getByText('Anomaly Score: 0.65')).toBeInTheDocument();
    expect(screen.getByText('Unusual service combination detected')).toBeInTheDocument();
  });

  it('should show supervisor approval requirement for high-risk alerts', async () => {
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Fraud Detection Alerts')).toBeInTheDocument();
    });

    expect(screen.getByText('Requires Supervisor Approval')).toBeInTheDocument();
  });

  it('should open create claim dialog when button clicked', async () => {
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Insurance Claims')).toBeInTheDocument();
    });

    const createButton = screen.getByRole('button', { name: /create claim/i });
    fireEvent.click(createButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
      expect(screen.getByText('Create Insurance Claim')).toBeInTheDocument();
    });
  });

  it('should create claim with form data', async () => {
    const user = userEvent.setup();
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);
    vi.mocked(billingApi.createClaim).mockResolvedValue(mockClaims[0]);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Insurance Claims')).toBeInTheDocument();
    });

    // Open dialog
    const createButton = screen.getByRole('button', { name: /create claim/i });
    await user.click(createButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });

    // Fill form
    const patientIdInput = screen.getByLabelText('Patient ID');
    await user.type(patientIdInput, 'patient-123');

    const invoiceIdInput = screen.getByLabelText('Invoice ID');
    await user.type(invoiceIdInput, 'inv-123');

    const providerInput = screen.getByLabelText('Insurance Provider');
    await user.type(providerInput, 'Blue Cross');

    const policyInput = screen.getByLabelText('Policy Number');
    await user.type(policyInput, 'BC123456');

    const amountInput = screen.getByLabelText('Claim Amount');
    await user.clear(amountInput);
    await user.type(amountInput, '1000');

    const treatmentCodeInput = screen.getByLabelText('Treatment Code 1');
    await user.type(treatmentCodeInput, 'CPT-99213');

    // Submit
    const submitButton = screen.getByRole('button', { name: /^create claim$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(billingApi.createClaim).toHaveBeenCalledWith({
        patientId: 'patient-123',
        invoiceId: 'inv-123',
        insuranceProvider: 'Blue Cross',
        policyNumber: 'BC123456',
        claimAmount: 1000,
        treatmentCodes: ['CPT-99213'],
      });
    });
  }, 10000);

  it('should open update status dialog when button clicked', async () => {
    const user = userEvent.setup();
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Insurance Claims')).toBeInTheDocument();
    });

    // Find and click update status button for first claim
    const updateButtons = screen.getAllByRole('button', { name: /update status/i });
    await user.click(updateButtons[0]);

    await waitFor(() => {
      expect(screen.getByLabelText('New Status')).toBeInTheDocument();
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });
  });

  it('should update claim status', async () => {
    const user = userEvent.setup();
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);
    vi.mocked(billingApi.updateClaimStatus).mockResolvedValue({
      ...mockClaims[0],
      status: 'Approved',
    });

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Insurance Claims')).toBeInTheDocument();
    });

    // Open update status dialog
    const updateButtons = screen.getAllByRole('button', { name: /update status/i });
    await user.click(updateButtons[0]);

    await waitFor(() => {
      expect(screen.getByText('Update Claim Status')).toBeInTheDocument();
    });

    // Change status
    const statusSelect = screen.getByLabelText('New Status');
    await user.click(statusSelect);
    const approvedOption = screen.getByRole('option', { name: 'Approved' });
    await user.click(approvedOption);

    // Submit
    const submitButton = screen.getByRole('button', { name: /^update status$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(billingApi.updateClaimStatus).toHaveBeenCalledWith('claim-1', {
        status: 'Approved',
      });
    });
  });

  it('should display error message when API call fails', async () => {
    vi.mocked(billingApi.getClaims).mockRejectedValue(new Error('Network error'));
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Network error')).toBeInTheDocument();
    });
  });

  it('should display no fraud alerts message when none exist', async () => {
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue([]);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Fraud Detection Alerts')).toBeInTheDocument();
    });

    expect(screen.getByText('No fraud alerts detected')).toBeInTheDocument();
  });

  it('should calculate approval rate correctly', async () => {
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Insurance Claims')).toBeInTheDocument();
    });

    // 1 approved out of 4 total = 25%
    expect(screen.getByText('25.0%')).toBeInTheDocument();
  });

  it('should add multiple treatment codes', async () => {
    const user = userEvent.setup();
    vi.mocked(billingApi.getClaims).mockResolvedValue(mockClaims);
    vi.mocked(billingApi.getFraudAlerts).mockResolvedValue(mockFraudAlerts);

    renderWithProviders(<InsuranceClaimsPage />);

    await waitFor(() => {
      expect(screen.getByText('Insurance Claims')).toBeInTheDocument();
    });

    // Open create dialog
    const createButton = screen.getByRole('button', { name: /create claim/i });
    await user.click(createButton);

    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });

    // Add another treatment code
    const addButton = screen.getByRole('button', { name: /add treatment code/i });
    await user.click(addButton);

    // Should now have 2 treatment code inputs
    expect(screen.getByLabelText('Treatment Code 1')).toBeInTheDocument();
    expect(screen.getByLabelText('Treatment Code 2')).toBeInTheDocument();
  });
});
