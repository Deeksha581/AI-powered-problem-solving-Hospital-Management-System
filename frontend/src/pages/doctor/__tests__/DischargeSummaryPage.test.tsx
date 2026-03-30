import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor, waitForElementToBeRemoved } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '@/test/utils';
import DischargeSummaryPage from '../DischargeSummaryPage';
import { doctorApi } from '@/api/doctor';

// Mock the doctor API
vi.mock('@/api/doctor', () => ({
  doctorApi: {
    requestDischargeSummary: vi.fn(),
  },
}));

// Mock react-router-dom
vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual('react-router-dom');
  return {
    ...actual,
    useParams: () => ({ patientId: 'patient-123' }),
  };
});

const mockDischargeSummary = {
  summaryId: 'summary-1',
  patientId: 'patient-123',
  content: `DISCHARGE SUMMARY

Patient: John Doe
Admission Date: January 10, 2024
Discharge Date: January 15, 2024

DIAGNOSIS: Acute Appendicitis

TREATMENT PROVIDED:
- Emergency appendectomy performed on January 11, 2024
- Post-operative antibiotics administered
- Pain management with prescribed medications

MEDICATIONS PRESCRIBED:
- Amoxicillin 500mg, twice daily for 7 days
- Ibuprofen 400mg as needed for pain

FOLLOW-UP INSTRUCTIONS:
- Follow-up appointment in 2 weeks
- Monitor surgical site for signs of infection
- Return to emergency if fever develops`,
  generatedAt: '2024-01-15T10:00:00Z',
  isAiGenerated: true,
};

describe('DischargeSummaryPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display generate button initially', () => {
    renderWithProviders(<DischargeSummaryPage />);

    expect(screen.getByText('Generate AI-Powered Discharge Summary')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /generate discharge summary/i })).toBeInTheDocument();
  });

  it('should show AI disclaimer before generation', async () => {
    const user = userEvent.setup();
    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText('AI Disclaimer')).toBeInTheDocument();
    expect(screen.getByText(/AI provides operational recommendations only/)).toBeInTheDocument();
  });

  it('should generate discharge summary after disclaimer acknowledgment', async () => {
    const user = userEvent.setup();
    vi.mocked(doctorApi.requestDischargeSummary).mockResolvedValue(mockDischargeSummary);

    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    const proceedButton = screen.getByRole('button', { name: /i understand, proceed/i });
    await user.click(proceedButton);

    await waitFor(() => {
      expect(screen.getByText('AI Generated')).toBeInTheDocument();
    });

    expect(screen.getByText(/John Doe/)).toBeInTheDocument();
  });

  it('should display AI badge for AI-generated summaries', async () => {
    const user = userEvent.setup();
    vi.mocked(doctorApi.requestDischargeSummary).mockResolvedValue(mockDischargeSummary);

    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    const proceedButton = screen.getByRole('button', { name: /i understand, proceed/i });
    await user.click(proceedButton);

    await waitFor(() => {
      expect(screen.getByText('AI Generated')).toBeInTheDocument();
    });
  });

  it('should enable editing of discharge summary', async () => {
    const user = userEvent.setup();
    vi.mocked(doctorApi.requestDischargeSummary).mockResolvedValue(mockDischargeSummary);

    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    const disclaimerDialog = screen.getByRole('dialog');
    const proceedButton = screen.getByRole('button', { name: /i understand, proceed/i });
    await user.click(proceedButton);

    // Wait for disclaimer dialog to be removed
    await waitForElementToBeRemoved(disclaimerDialog);

    await waitFor(() => {
      expect(screen.getByText('AI Generated')).toBeInTheDocument();
    });

    const editButton = screen.getByRole('button', { name: /edit/i });
    await user.click(editButton);

    const textField = screen.getByRole('textbox');
    expect(textField).toBeInTheDocument();
    expect(textField).toHaveValue(mockDischargeSummary.content);
  });

  it('should save edited discharge summary', async () => {
    const user = userEvent.setup();
    vi.mocked(doctorApi.requestDischargeSummary).mockResolvedValue(mockDischargeSummary);

    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    const disclaimerDialog = screen.getByRole('dialog');
    const proceedButton = screen.getByRole('button', { name: /i understand, proceed/i });
    await user.click(proceedButton);

    // Wait for disclaimer dialog to be removed
    await waitForElementToBeRemoved(disclaimerDialog);

    await waitFor(() => {
      expect(screen.getByText('AI Generated')).toBeInTheDocument();
    });

    const editButton = screen.getByRole('button', { name: /edit/i });
    await user.click(editButton);

    const textField = screen.getByRole('textbox');
    await user.clear(textField);
    await user.type(textField, 'Updated discharge summary content');

    const saveButton = screen.getByRole('button', { name: /save changes/i });
    await user.click(saveButton);

    // Wait for edit mode to close
    await waitFor(() => {
      expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
    });

    // Check that the updated content is displayed
    expect(screen.getByText('Updated discharge summary content')).toBeInTheDocument();
  });

  it('should approve and finalize discharge summary', async () => {
    const user = userEvent.setup();
    vi.mocked(doctorApi.requestDischargeSummary).mockResolvedValue(mockDischargeSummary);

    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    const disclaimerDialog = screen.getByRole('dialog');
    const proceedButton = screen.getByRole('button', { name: /i understand, proceed/i });
    await user.click(proceedButton);

    // Wait for disclaimer dialog to be removed
    await waitForElementToBeRemoved(disclaimerDialog);

    await waitFor(() => {
      expect(screen.getByText('AI Generated')).toBeInTheDocument();
    });

    const approveButton = screen.getByRole('button', { name: /approve & finalize/i });
    await user.click(approveButton);

    await waitFor(() => {
      expect(screen.getByText('Approved')).toBeInTheDocument();
    });
  });

  it('should display loading state during generation', async () => {
    const user = userEvent.setup();
    vi.mocked(doctorApi.requestDischargeSummary).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    const proceedButton = screen.getByRole('button', { name: /i understand, proceed/i });
    await user.click(proceedButton);

    await waitFor(() => {
      expect(screen.getByText('Generating Discharge Summary...')).toBeInTheDocument();
      expect(screen.getByRole('progressbar')).toBeInTheDocument();
    });
  });

  it('should display error message when generation fails', async () => {
    const user = userEvent.setup();
    vi.mocked(doctorApi.requestDischargeSummary).mockRejectedValue(
      new Error('Failed to generate discharge summary')
    );

    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    const proceedButton = screen.getByRole('button', { name: /i understand, proceed/i });
    await user.click(proceedButton);

    await waitFor(() => {
      expect(screen.getByText(/Failed to generate discharge summary/)).toBeInTheDocument();
    });
  });

  it('should cancel disclaimer dialog', async () => {
    const user = userEvent.setup();
    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    expect(screen.getByRole('dialog')).toBeInTheDocument();

    const cancelButton = screen.getByRole('button', { name: /cancel/i });
    await user.click(cancelButton);

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });

    expect(doctorApi.requestDischargeSummary).not.toHaveBeenCalled();
  });

  it('should cancel editing without saving changes', async () => {
    const user = userEvent.setup();
    vi.mocked(doctorApi.requestDischargeSummary).mockResolvedValue(mockDischargeSummary);

    renderWithProviders(<DischargeSummaryPage />);

    const generateButton = screen.getByRole('button', { name: /generate discharge summary/i });
    await user.click(generateButton);

    const disclaimerDialog = screen.getByRole('dialog');
    const proceedButton = screen.getByRole('button', { name: /i understand, proceed/i });
    await user.click(proceedButton);

    // Wait for disclaimer dialog to be removed
    await waitForElementToBeRemoved(disclaimerDialog);

    await waitFor(() => {
      expect(screen.getByText('AI Generated')).toBeInTheDocument();
    });

    const editButton = screen.getByRole('button', { name: /edit/i });
    await user.click(editButton);

    const textField = screen.getByRole('textbox');
    await user.clear(textField);
    await user.type(textField, 'This should not be saved');

    const cancelButton = screen.getByRole('button', { name: /cancel/i });
    await user.click(cancelButton);

    await waitFor(() => {
      expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
    });

    // Original content should still be displayed - check for a unique part of the original content
    expect(screen.getByText(/John Doe/)).toBeInTheDocument();
    expect(screen.queryByText('This should not be saved')).not.toBeInTheDocument();
  });
});
