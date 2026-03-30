import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../../test/utils';
import ReportsPage from '../ReportsPage';
import { aiApi } from '@/api/ai';

vi.mock('@/api/ai');

const mockReports = [
  {
    reportId: 'report-1',
    reportType: 'weekly' as const,
    generatedAt: '2024-01-15T08:00:00Z',
    period: {
      startDate: '2024-01-08',
      endDate: '2024-01-14',
    },
    status: 'completed' as const,
    downloadUrl: 'https://example.com/reports/report-1.pdf',
    summary: {
      kpis: {},
      trends: {},
      anomalies: {},
      recommendations: {},
    },
  },
  {
    reportId: 'report-2',
    reportType: 'monthly' as const,
    generatedAt: '2024-01-01T08:00:00Z',
    period: {
      startDate: '2023-12-01',
      endDate: '2023-12-31',
    },
    status: 'completed' as const,
    downloadUrl: 'https://example.com/reports/report-2.pdf',
  },
  {
    reportId: 'report-3',
    reportType: 'weekly' as const,
    generatedAt: '2024-01-16T08:00:00Z',
    period: {
      startDate: '2024-01-15',
      endDate: '2024-01-21',
    },
    status: 'generating' as const,
  },
];

describe('ReportsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display reports list', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue(mockReports);

    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByText('Reports')).toBeInTheDocument();
    });

    expect(screen.getAllByText('WEEKLY').length).toBeGreaterThan(0);
    expect(screen.getByText('MONTHLY')).toBeInTheDocument();
    expect(screen.getAllByText('COMPLETED').length).toBeGreaterThan(0);
    expect(screen.getByText('GENERATING')).toBeInTheDocument();
  });

  it('should display report periods correctly', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue(mockReports);

    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      // Check for the presence of date ranges (format may vary by locale)
      const periodCells = screen.getAllByRole('cell');
      const hasPeriodData = periodCells.some(cell => 
        cell.textContent?.includes('2024') && cell.textContent?.includes('-')
      );
      expect(hasPeriodData).toBe(true);
    });
  });

  it('should show download button for completed reports', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue([mockReports[0]]);

    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Download Report/i })).toBeInTheDocument();
    });
  });

  it('should download report when download button is clicked', async () => {
    const mockBlob = new Blob(['PDF content'], { type: 'application/pdf' });
    vi.mocked(aiApi.getReports).mockResolvedValue([mockReports[0]]);
    vi.mocked(aiApi.downloadReport).mockResolvedValue(mockBlob);

    // Mock URL.createObjectURL and related functions
    global.URL.createObjectURL = vi.fn(() => 'blob:mock-url');
    global.URL.revokeObjectURL = vi.fn();

    const user = userEvent.setup();
    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Download Report/i })).toBeInTheDocument();
    });

    const downloadButton = screen.getByRole('button', { name: /Download Report/i });
    await user.click(downloadButton);

    await waitFor(() => {
      expect(aiApi.downloadReport).toHaveBeenCalledWith('report-1');
    });

    expect(global.URL.createObjectURL).toHaveBeenCalledWith(mockBlob);
  });

  it('should show loading spinner for generating reports', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue([mockReports[2]]);

    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByText('GENERATING')).toBeInTheDocument();
    });

    // Should show a progress indicator in the actions column
    const progressBars = screen.getAllByRole('progressbar');
    expect(progressBars.length).toBeGreaterThan(0);
  });

  it('should open generate report dialog when button is clicked', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue(mockReports);

    const user = userEvent.setup();
    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Generate Report/i })).toBeInTheDocument();
    });

    const generateButton = screen.getByRole('button', { name: /Generate Report/i });
    await user.click(generateButton);

    await waitFor(() => {
      expect(screen.getByText('Generate New Report')).toBeInTheDocument();
    });

    expect(screen.getByLabelText('Report Type')).toBeInTheDocument();
  });

  it('should generate weekly report with default settings', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue(mockReports);
    vi.mocked(aiApi.generateReport).mockResolvedValue(mockReports[0]);

    const user = userEvent.setup();
    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Generate Report/i })).toBeInTheDocument();
    });

    // Open dialog
    const generateButton = screen.getByRole('button', { name: /Generate Report/i });
    await user.click(generateButton);

    await waitFor(() => {
      expect(screen.getByText('Generate New Report')).toBeInTheDocument();
    });

    // Submit with default weekly type
    const submitButton = screen.getByRole('button', { name: /^Generate Report$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(aiApi.generateReport).toHaveBeenCalledWith({
        reportType: 'weekly',
      });
    });
  });

  it('should generate monthly report with custom dates', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue(mockReports);
    vi.mocked(aiApi.generateReport).mockResolvedValue(mockReports[1]);

    const user = userEvent.setup();
    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Generate Report/i })).toBeInTheDocument();
    });

    // Open dialog
    const generateButton = screen.getByRole('button', { name: /Generate Report/i });
    await user.click(generateButton);

    await waitFor(() => {
      expect(screen.getByText('Generate New Report')).toBeInTheDocument();
    });

    // Select monthly report type
    const reportTypeSelect = screen.getByLabelText('Report Type');
    await user.click(reportTypeSelect);
    
    const monthlyOption = screen.getByRole('option', { name: /Monthly Report/i });
    await user.click(monthlyOption);

    // Set custom dates
    const startDateInput = screen.getByLabelText(/Start Date/);
    await user.type(startDateInput, '2024-01-01');

    const endDateInput = screen.getByLabelText(/End Date/);
    await user.type(endDateInput, '2024-01-31');

    // Submit
    const submitButton = screen.getByRole('button', { name: /^Generate Report$/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(aiApi.generateReport).toHaveBeenCalledWith({
        reportType: 'monthly',
        startDate: '2024-01-01',
        endDate: '2024-01-31',
      });
    });
  });

  it('should refresh reports list when refresh button is clicked', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue(mockReports);

    const user = userEvent.setup();
    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Refresh/i })).toBeInTheDocument();
    });

    expect(aiApi.getReports).toHaveBeenCalledTimes(1);

    const refreshButton = screen.getByRole('button', { name: /Refresh/i });
    await user.click(refreshButton);

    await waitFor(() => {
      expect(aiApi.getReports).toHaveBeenCalledTimes(2);
    });
  });

  it('should display empty state when no reports', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue([]);

    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(
        screen.getByText(/No reports available. Click "Generate Report" to create a new report./)
      ).toBeInTheDocument();
    });
  });

  it('should display error message when loading fails', async () => {
    vi.mocked(aiApi.getReports).mockRejectedValue(new Error('Failed to load reports'));

    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByText('Failed to load reports')).toBeInTheDocument();
    });
  });

  it('should display error message when download fails', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue([mockReports[0]]);
    vi.mocked(aiApi.downloadReport).mockRejectedValue(new Error('Download failed'));

    const user = userEvent.setup();
    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Download Report/i })).toBeInTheDocument();
    });

    const downloadButton = screen.getByRole('button', { name: /Download Report/i });
    await user.click(downloadButton);

    await waitFor(() => {
      expect(screen.getByText('Download failed')).toBeInTheDocument();
    });
  });

  it('should display info alert about automatic report generation', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue(mockReports);

    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(
        screen.getByText(/Reports are automatically generated weekly/)
      ).toBeInTheDocument();
    });
  });

  it('should display report count', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue(mockReports);

    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByText('Showing 3 reports')).toBeInTheDocument();
    });
  });

  it('should close generate dialog when cancel is clicked', async () => {
    vi.mocked(aiApi.getReports).mockResolvedValue(mockReports);

    const user = userEvent.setup();
    renderWithProviders(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Generate Report/i })).toBeInTheDocument();
    });

    // Open dialog
    const generateButton = screen.getByRole('button', { name: /Generate Report/i });
    await user.click(generateButton);

    await waitFor(() => {
      expect(screen.getByText('Generate New Report')).toBeInTheDocument();
    });

    // Click cancel
    const cancelButton = screen.getByRole('button', { name: /Cancel/i });
    await user.click(cancelButton);

    await waitFor(() => {
      expect(screen.queryByText('Generate New Report')).not.toBeInTheDocument();
    });
  });
});
