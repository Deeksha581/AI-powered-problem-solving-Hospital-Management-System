import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../../test/utils';
import AIRecommendationsPage from '../AIRecommendationsPage';
import { aiApi } from '@/api/ai';

vi.mock('@/api/ai');

const mockRecommendations = [
  {
    recommendationId: 'rec-1',
    recommendationType: 'nurse_scheduling' as const,
    date: '2024-01-15',
    rationale: 'Based on predicted patient inflow increase of 20% next week',
    recommendations: {
      nurses: [
        {
          shift: 'Morning',
          recommendedCount: 15,
          currentCount: 12,
          reason: 'Expected increase in patient admissions',
        },
        {
          shift: 'Evening',
          recommendedCount: 12,
          currentCount: 10,
          reason: 'Higher patient load anticipated',
        },
      ],
    },
    status: 'pending' as const,
    createdAt: '2024-01-10T10:00:00Z',
    aiGenerated: true,
  },
  {
    recommendationId: 'rec-2',
    recommendationType: 'doctor_scheduling' as const,
    date: '2024-01-16',
    rationale: 'Cardiology department showing increased patient volume',
    recommendations: {
      doctors: [
        {
          shift: 'Morning',
          recommendedCount: 5,
          currentCount: 4,
          specialty: 'Cardiology',
          reason: 'Increased cardiology consultations',
        },
      ],
    },
    status: 'accepted' as const,
    createdAt: '2024-01-11T10:00:00Z',
    aiGenerated: true,
  },
];

describe('AIRecommendationsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display AI disclaimer dialog on first access', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: false });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue(mockRecommendations);

    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByText('AI-Generated Recommendations')).toBeInTheDocument();
    });

    expect(screen.getByText(/should be reviewed by qualified personnel/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /I Understand/i })).toBeInTheDocument();
  });

  it('should acknowledge disclaimer and load recommendations', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: false });
    vi.mocked(aiApi.acknowledgeAIDisclaimer).mockResolvedValue();
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue(mockRecommendations);

    const user = userEvent.setup();
    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByText('AI-Generated Recommendations')).toBeInTheDocument();
    });

    const acknowledgeButton = screen.getByRole('button', { name: /I Understand/i });
    await user.click(acknowledgeButton);

    await waitFor(() => {
      expect(aiApi.acknowledgeAIDisclaimer).toHaveBeenCalled();
      expect(aiApi.getStaffRecommendations).toHaveBeenCalled();
    });
  });

  it('should display recommendations after disclaimer is acknowledged', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue(mockRecommendations);

    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByText('AI Staff Scheduling Recommendations')).toBeInTheDocument();
    });

    expect(screen.getByText('Nurse Scheduling Recommendation')).toBeInTheDocument();
    expect(screen.getByText('Doctor Scheduling Recommendation')).toBeInTheDocument();
    expect(screen.getByText(/Based on predicted patient inflow increase/)).toBeInTheDocument();
  });

  it('should display nurse scheduling details', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue(mockRecommendations);

    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByText('Nurse - Morning Shift')).toBeInTheDocument();
    });

    expect(screen.getByText(/Recommended: 15 \(Current: 12\)/)).toBeInTheDocument();
    expect(screen.getByText('Expected increase in patient admissions')).toBeInTheDocument();
    expect(screen.getByText('Nurse - Evening Shift')).toBeInTheDocument();
  });

  it('should display doctor scheduling details with specialty', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue(mockRecommendations);

    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByText(/Doctor - Morning Shift \(Cardiology\)/)).toBeInTheDocument();
    });

    expect(screen.getByText(/Recommended: 5 \(Current: 4\)/)).toBeInTheDocument();
  });

  it('should show accept and reject buttons for pending recommendations', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue([mockRecommendations[0]]);

    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Accept/i })).toBeInTheDocument();
    });

    expect(screen.getByRole('button', { name: /Reject/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Provide Feedback/i })).toBeInTheDocument();
  });

  it('should accept recommendation when accept button is clicked', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue([mockRecommendations[0]]);
    vi.mocked(aiApi.acceptRecommendation).mockResolvedValue();

    const user = userEvent.setup();
    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Accept/i })).toBeInTheDocument();
    });

    const acceptButton = screen.getByRole('button', { name: /Accept/i });
    await user.click(acceptButton);

    await waitFor(() => {
      expect(aiApi.acceptRecommendation).toHaveBeenCalledWith('rec-1');
    });
  });

  it('should reject recommendation when reject button is clicked', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue([mockRecommendations[0]]);
    vi.mocked(aiApi.rejectRecommendation).mockResolvedValue();

    const user = userEvent.setup();
    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Reject/i })).toBeInTheDocument();
    });

    const rejectButton = screen.getByRole('button', { name: /Reject/i });
    await user.click(rejectButton);

    await waitFor(() => {
      expect(aiApi.rejectRecommendation).toHaveBeenCalledWith('rec-1');
    });
  });

  it('should display feedback form when feedback button is clicked', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue([mockRecommendations[0]]);

    const user = userEvent.setup();
    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Provide Feedback/i })).toBeInTheDocument();
    });

    const feedbackButton = screen.getByRole('button', { name: /Provide Feedback/i });
    await user.click(feedbackButton);

    await waitFor(() => {
      expect(screen.getByText('Rate this recommendation:')).toBeInTheDocument();
    });

    expect(screen.getByLabelText(/Additional Feedback/)).toBeInTheDocument();
  });

  it('should submit feedback with rating and text', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue([mockRecommendations[0]]);
    vi.mocked(aiApi.submitRecommendationFeedback).mockResolvedValue();

    const user = userEvent.setup();
    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Provide Feedback/i })).toBeInTheDocument();
    });

    // Open feedback form
    const feedbackButton = screen.getByRole('button', { name: /Provide Feedback/i });
    await user.click(feedbackButton);

    await waitFor(() => {
      expect(screen.getByText('Rate this recommendation:')).toBeInTheDocument();
    });

    // Set rating (click on 4th star) - use fireEvent for MUI Rating
    const stars = screen.getAllByRole('radio');
    fireEvent.click(stars[3]); // 4 stars

    // Wait for rating to update
    await waitFor(() => {
      expect(stars[3]).toBeChecked();
    });

    // Add feedback text
    const feedbackInput = screen.getByLabelText(/Additional Feedback/);
    await user.clear(feedbackInput);
    await user.type(feedbackInput, 'Very helpful recommendation');

    // Wait for submit button to be enabled and visible
    await waitFor(() => {
      const submitButton = screen.getByRole('button', { name: /Submit Feedback/i });
      expect(submitButton).toBeEnabled();
    }, { timeout: 3000 });

    // Submit feedback
    const submitButton = screen.getByRole('button', { name: /Submit Feedback/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(aiApi.submitRecommendationFeedback).toHaveBeenCalledWith({
        recommendationId: 'rec-1',
        rating: 4,
        feedback: 'Very helpful recommendation',
        accepted: false,
      });
    }, { timeout: 3000 });
  }, 10000);

  it('should display status chip for accepted recommendations', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue([mockRecommendations[1]]);

    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByText('ACCEPTED')).toBeInTheDocument();
    });

    // Should not show accept/reject buttons for accepted recommendations
    expect(screen.queryByRole('button', { name: /Accept/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Reject/i })).not.toBeInTheDocument();
  });

  it('should display empty state when no recommendations', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue([]);

    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByText('No recommendations available at this time.')).toBeInTheDocument();
    });
  });

  it('should display error message when API call fails', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockRejectedValue(new Error('Network error'));

    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByText('Network error')).toBeInTheDocument();
    });
  });

  it('should display AI-generated badge on all recommendations', async () => {
    vi.mocked(aiApi.getAIDisclaimerStatus).mockResolvedValue({ acknowledged: true });
    vi.mocked(aiApi.getStaffRecommendations).mockResolvedValue(mockRecommendations);

    renderWithProviders(<AIRecommendationsPage />);

    await waitFor(() => {
      expect(screen.getByText('AI Staff Scheduling Recommendations')).toBeInTheDocument();
    });

    // Check for AI info alert
    expect(screen.getByText(/These recommendations are AI-generated/)).toBeInTheDocument();
  });
});
