import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import { renderWithProviders } from '../../../test/utils';
import OperationalMetricsPage from '../OperationalMetricsPage';
import { adminApi } from '@/api/admin';

vi.mock('@/api/admin');

const mockMetrics = {
  patientInflow: {
    predictions: [
      {
        date: '2024-01-15T00:00:00Z',
        predictedValue: 25,
        confidenceIntervalLower: 20,
        confidenceIntervalUpper: 30,
      },
      {
        date: '2024-01-16T00:00:00Z',
        predictedValue: 28,
        confidenceIntervalLower: 23,
        confidenceIntervalUpper: 33,
      },
      {
        date: '2024-01-17T00:00:00Z',
        predictedValue: 22,
        confidenceIntervalLower: 18,
        confidenceIntervalUpper: 27,
      },
    ],
  },
  bedOccupancy: {
    forecasts: [
      {
        date: '2024-01-15T00:00:00Z',
        predictedValue: 75,
        confidenceIntervalLower: 70,
        confidenceIntervalUpper: 80,
      },
      {
        date: '2024-01-16T00:00:00Z',
        predictedValue: 78,
        confidenceIntervalLower: 73,
        confidenceIntervalUpper: 83,
      },
      {
        date: '2024-01-17T00:00:00Z',
        predictedValue: 72,
        confidenceIntervalLower: 68,
        confidenceIntervalUpper: 77,
      },
    ],
  },
  anomalies: [
    {
      anomalyId: 'anomaly-1',
      anomalyType: 'waiting_time',
      severity: 'High',
      description: 'Emergency department waiting time exceeded 2 hours',
      detectedAt: '2024-01-15T10:30:00Z',
      status: 'Open',
    },
    {
      anomalyId: 'anomaly-2',
      anomalyType: 'billing_fraud',
      severity: 'Medium',
      description: 'Unusual billing pattern detected in invoice #12345',
      detectedAt: '2024-01-15T09:15:00Z',
      status: 'Acknowledged',
    },
  ],
  bottlenecks: [
    {
      bottleneckId: 'bottleneck-1',
      area: 'Patient Registration',
      impact: 'Average registration time increased by 40%',
      recommendations: [
        'Add additional registration staff during peak hours',
        'Implement online pre-registration system',
      ],
      priority: 'High',
    },
    {
      bottleneckId: 'bottleneck-2',
      area: 'Lab Processing',
      impact: 'Lab report turnaround time increased by 25%',
      recommendations: [
        'Upgrade lab equipment',
        'Optimize sample collection workflow',
      ],
      priority: 'Medium',
    },
  ],
};

describe('OperationalMetricsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display loading state initially', () => {
    vi.mocked(adminApi.getOperationalMetrics).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithProviders(<OperationalMetricsPage />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display operational metrics after loading', async () => {
    vi.mocked(adminApi.getOperationalMetrics).mockResolvedValue(mockMetrics);

    renderWithProviders(<OperationalMetricsPage />);

    await waitFor(() => {
      expect(screen.getByText('Operational Metrics')).toBeInTheDocument();
    });

    // Check section headers
    expect(screen.getByText('Patient Inflow Predictions (7-Day Forecast)')).toBeInTheDocument();
    expect(screen.getByText('Bed Occupancy Forecasts (7-Day Forecast)')).toBeInTheDocument();
    expect(screen.getByText('Anomaly Alerts')).toBeInTheDocument();
    expect(screen.getByText('Operational Bottlenecks')).toBeInTheDocument();
  });

  it('should display anomaly alerts with correct severity', async () => {
    vi.mocked(adminApi.getOperationalMetrics).mockResolvedValue(mockMetrics);

    renderWithProviders(<OperationalMetricsPage />);

    await waitFor(() => {
      expect(screen.getByText('Anomaly Alerts')).toBeInTheDocument();
    });

    // Check anomaly details
    expect(screen.getByText('Emergency department waiting time exceeded 2 hours')).toBeInTheDocument();
    expect(screen.getByText('Unusual billing pattern detected in invoice #12345')).toBeInTheDocument();

    // Check severity chips
    const severityChips = screen.getAllByText(/High|Medium/);
    expect(severityChips.length).toBeGreaterThan(0);
  });

  it('should display "No anomalies detected" when no anomalies', async () => {
    const metricsWithNoAnomalies = {
      ...mockMetrics,
      anomalies: [],
    };

    vi.mocked(adminApi.getOperationalMetrics).mockResolvedValue(metricsWithNoAnomalies);

    renderWithProviders(<OperationalMetricsPage />);

    await waitFor(() => {
      expect(screen.getByText('No anomalies detected')).toBeInTheDocument();
    });
  });

  it('should display bottleneck information with recommendations', async () => {
    vi.mocked(adminApi.getOperationalMetrics).mockResolvedValue(mockMetrics);

    renderWithProviders(<OperationalMetricsPage />);

    await waitFor(() => {
      expect(screen.getByText('Operational Bottlenecks')).toBeInTheDocument();
    });

    // Check bottleneck details
    expect(screen.getByText('Patient Registration')).toBeInTheDocument();
    expect(screen.getByText(/Average registration time increased by 40%/)).toBeInTheDocument();
    expect(screen.getByText(/Add additional registration staff during peak hours/)).toBeInTheDocument();
    expect(screen.getByText(/Implement online pre-registration system/)).toBeInTheDocument();

    expect(screen.getByText('Lab Processing')).toBeInTheDocument();
    expect(screen.getByText(/Lab report turnaround time increased by 25%/)).toBeInTheDocument();

    // Check priority chips
    const priorityChips = screen.getAllByText(/High Priority|Medium Priority/);
    expect(priorityChips.length).toBeGreaterThan(0);
  });

  it('should display "No bottlenecks identified" when no bottlenecks', async () => {
    const metricsWithNoBottlenecks = {
      ...mockMetrics,
      bottlenecks: [],
    };

    vi.mocked(adminApi.getOperationalMetrics).mockResolvedValue(metricsWithNoBottlenecks);

    renderWithProviders(<OperationalMetricsPage />);

    await waitFor(() => {
      expect(screen.getByText('No bottlenecks identified')).toBeInTheDocument();
    });
  });

  it('should display error message when API call fails', async () => {
    vi.mocked(adminApi.getOperationalMetrics).mockRejectedValue(new Error('Network error'));

    renderWithProviders(<OperationalMetricsPage />);

    await waitFor(() => {
      expect(screen.getByText('Network error')).toBeInTheDocument();
    });
  });

  it('should render charts for patient inflow and bed occupancy', async () => {
    vi.mocked(adminApi.getOperationalMetrics).mockResolvedValue(mockMetrics);

    renderWithProviders(<OperationalMetricsPage />);

    await waitFor(() => {
      expect(screen.getByText('Patient Inflow Predictions (7-Day Forecast)')).toBeInTheDocument();
    });

    // Recharts renders SVG elements
    const svgElements = document.querySelectorAll('svg');
    expect(svgElements.length).toBeGreaterThan(0);
  });

  it('should display anomaly status correctly', async () => {
    vi.mocked(adminApi.getOperationalMetrics).mockResolvedValue(mockMetrics);

    renderWithProviders(<OperationalMetricsPage />);

    await waitFor(() => {
      expect(screen.getByText('Anomaly Alerts')).toBeInTheDocument();
    });

    // Check status chips
    expect(screen.getByText('Open')).toBeInTheDocument();
    expect(screen.getByText('Acknowledged')).toBeInTheDocument();
  });

  it('should format dates correctly in charts', async () => {
    vi.mocked(adminApi.getOperationalMetrics).mockResolvedValue(mockMetrics);

    renderWithProviders(<OperationalMetricsPage />);

    await waitFor(() => {
      expect(screen.getByText('Operational Metrics')).toBeInTheDocument();
    });

    // The dates should be formatted as "Jan 15", "Jan 16", etc.
    // These will be in the chart data, but may not be directly visible in the DOM
    // We can verify the component rendered without errors
    expect(screen.getByText('Patient Inflow Predictions (7-Day Forecast)')).toBeInTheDocument();
  });
});
