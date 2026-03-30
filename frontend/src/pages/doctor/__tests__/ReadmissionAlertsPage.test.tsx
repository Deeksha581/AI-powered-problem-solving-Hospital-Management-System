import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import { renderWithProviders } from '@/test/utils';
import ReadmissionAlertsPage from '../ReadmissionAlertsPage';
import { doctorApi } from '@/api/doctor';

// Mock the doctor API
vi.mock('@/api/doctor', () => ({
  doctorApi: {
    getReadmissionMetrics: vi.fn(),
  },
}));

const mockReadmissionMetrics = {
  overallRate: 18.5,
  diagnosisCategories: [
    {
      category: 'Heart Failure',
      rate: 22.3,
      count: 45,
    },
    {
      category: 'Pneumonia',
      rate: 16.8,
      count: 32,
    },
    {
      category: 'COPD',
      rate: 19.5,
      count: 28,
    },
    {
      category: 'Diabetes',
      rate: 8.2,
      count: 12,
    },
  ],
  recommendations: [
    'Implement enhanced discharge planning for heart failure patients with follow-up calls within 48 hours',
    'Provide patient education materials on medication adherence and symptom monitoring',
    'Coordinate with primary care physicians for timely post-discharge appointments',
    'Consider home health services for high-risk patients during transition period',
  ],
  trend: [
    { period: 'Week 1', rate: 20.5 },
    { period: 'Week 2', rate: 19.2 },
    { period: 'Week 3', rate: 18.8 },
    { period: 'Week 4', rate: 18.5 },
  ],
};

const mockLowReadmissionMetrics = {
  overallRate: 8.5,
  diagnosisCategories: [
    {
      category: 'Appendicitis',
      rate: 5.2,
      count: 3,
    },
    {
      category: 'Fractures',
      rate: 7.8,
      count: 5,
    },
  ],
  recommendations: [
    'Continue current discharge planning protocols',
    'Maintain patient education standards',
  ],
  trend: [
    { period: 'Week 1', rate: 9.0 },
    { period: 'Week 2', rate: 8.8 },
    { period: 'Week 3', rate: 8.6 },
    { period: 'Week 4', rate: 8.5 },
  ],
};

describe('ReadmissionAlertsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display loading state initially', () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithProviders(<ReadmissionAlertsPage />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display overall readmission rate', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Overall Readmission Rate')).toBeInTheDocument();
    });

    expect(screen.getByText('18.5%')).toBeInTheDocument();
  });

  it('should display high readmission alert when rate exceeds threshold', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('High Readmission Alert')).toBeInTheDocument();
    });

    expect(screen.getByText(/3 diagnosis categories have readmission rates exceeding/)).toBeInTheDocument();
  });

  it('should not display alert when all rates are below threshold', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockLowReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Overall Readmission Rate')).toBeInTheDocument();
    });

    expect(screen.queryByText('High Readmission Alert')).not.toBeInTheDocument();
  });

  it('should display diagnosis categories with readmission rates', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Readmission Rates by Diagnosis Category')).toBeInTheDocument();
    });

    expect(screen.getByText('Heart Failure')).toBeInTheDocument();
    expect(screen.getByText('22.3%')).toBeInTheDocument();
    expect(screen.getByText('45 readmissions')).toBeInTheDocument();

    expect(screen.getByText('Pneumonia')).toBeInTheDocument();
    expect(screen.getByText('16.8%')).toBeInTheDocument();

    expect(screen.getByText('COPD')).toBeInTheDocument();
    expect(screen.getByText('19.5%')).toBeInTheDocument();
  });

  it('should highlight high-risk categories', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Heart Failure')).toBeInTheDocument();
    });

    // High Risk chips should be present for categories above threshold
    const highRiskChips = screen.getAllByText('High Risk');
    expect(highRiskChips.length).toBeGreaterThan(0);
  });

  it('should display AI recommendations', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('AI Recommendations for Reducing Readmissions')).toBeInTheDocument();
    });

    expect(screen.getByText(/Implement enhanced discharge planning/)).toBeInTheDocument();
    expect(screen.getByText(/Provide patient education materials/)).toBeInTheDocument();
    expect(screen.getByText(/Coordinate with primary care physicians/)).toBeInTheDocument();
  });

  it('should display AI disclaimer', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('AI Recommendations for Reducing Readmissions')).toBeInTheDocument();
    });

    expect(screen.getByText(/AI provides operational recommendations only/)).toBeInTheDocument();
  });

  it('should display readmission rate trend chart', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('Readmission Rate Trend')).toBeInTheDocument();
    });

    // Recharts renders SVG elements
    const charts = document.querySelectorAll('svg');
    expect(charts.length).toBeGreaterThan(0);
  });

  it('should display error message when data fetch fails', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockRejectedValue(
      new Error('Failed to load readmission metrics')
    );

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText(/Failed to load readmission metrics/)).toBeInTheDocument();
    });
  });

  it('should display appropriate status for low readmission rates', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockLowReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('8.5%')).toBeInTheDocument();
    });

    expect(screen.getByText('Within Target')).toBeInTheDocument();
  });

  it('should display appropriate status for high readmission rates', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('18.5%')).toBeInTheDocument();
    });

    expect(screen.getByText('Above Threshold')).toBeInTheDocument();
  });

  it('should display AI Generated badge', async () => {
    vi.mocked(doctorApi.getReadmissionMetrics).mockResolvedValue(mockReadmissionMetrics);

    renderWithProviders(<ReadmissionAlertsPage />);

    await waitFor(() => {
      expect(screen.getByText('AI Recommendations for Reducing Readmissions')).toBeInTheDocument();
    });

    expect(screen.getByText('AI Generated')).toBeInTheDocument();
  });
});
