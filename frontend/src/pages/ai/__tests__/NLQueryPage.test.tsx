import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../../test/utils';
import NLQueryPage from '../NLQueryPage';
import { aiApi } from '@/api/ai';

vi.mock('@/api/ai');

const mockQueryResponse = {
  queryId: 'query-1',
  query: 'What is the current bed occupancy rate?',
  response: 'The current bed occupancy rate is 75%, with 150 out of 200 beds occupied.',
  data: {
    occupancyRate: 75,
    occupiedBeds: 150,
    totalBeds: 200,
  },
  visualizations: [
    {
      type: 'metric' as const,
      data: {
        metrics: [
          { label: 'Occupancy Rate', value: '75%' },
          { label: 'Occupied Beds', value: '150' },
          { label: 'Total Beds', value: '200' },
        ],
      },
    },
  ],
  clarificationNeeded: false,
  timestamp: '2024-01-15T10:00:00Z',
};

const mockQueryWithClarification = {
  queryId: 'query-2',
  query: 'Show me revenue trends',
  response: 'I need more information to provide accurate revenue trends.',
  clarificationNeeded: true,
  clarificationQuestions: [
    'What time period would you like to see? (e.g., last 7 days, last month)',
    'Would you like to see revenue by department or overall?',
  ],
  timestamp: '2024-01-15T10:05:00Z',
};

const mockQueryHistory = [
  mockQueryResponse,
  {
    queryId: 'query-3',
    query: 'How many patients were admitted this week?',
    response: 'A total of 125 patients were admitted this week.',
    data: {},
    visualizations: [],
    clarificationNeeded: false,
    timestamp: '2024-01-14T15:30:00Z',
  },
];

describe('NLQueryPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display query input and example queries', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);

    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByText('Natural Language Query Interface')).toBeInTheDocument();
    });

    expect(
      screen.getByPlaceholderText('Ask a question about your hospital data...')
    ).toBeInTheDocument();
    expect(screen.getByText('Example queries:')).toBeInTheDocument();
    expect(screen.getByText('What is the current bed occupancy rate?')).toBeInTheDocument();
  });

  it('should submit query when submit button is clicked', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);
    vi.mocked(aiApi.submitNLQuery).mockResolvedValue(mockQueryResponse);

    const user = userEvent.setup();
    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ask a question about your hospital data...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ask a question about your hospital data...');
    await user.type(input, 'What is the current bed occupancy rate?');

    const submitButton = screen.getByRole('button', { name: /Submit Query/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(aiApi.submitNLQuery).toHaveBeenCalledWith({
        query: 'What is the current bed occupancy rate?',
      });
    });
  });

  it('should display query response with visualization', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);
    vi.mocked(aiApi.submitNLQuery).mockResolvedValue(mockQueryResponse);

    const user = userEvent.setup();
    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ask a question about your hospital data...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ask a question about your hospital data...');
    await user.type(input, 'What is the current bed occupancy rate?');

    const submitButton = screen.getByRole('button', { name: /Submit Query/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Your Query:')).toBeInTheDocument();
    });

    expect(screen.getAllByText('What is the current bed occupancy rate?').length).toBeGreaterThan(0);
    expect(screen.getByText('Response:')).toBeInTheDocument();
    expect(
      screen.getByText(/The current bed occupancy rate is 75%/)
    ).toBeInTheDocument();

    // Check for metrics visualization
    expect(screen.getByText('75%')).toBeInTheDocument();
    expect(screen.getByText('Occupancy Rate')).toBeInTheDocument();
  });

  it('should display clarification questions when needed', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);
    vi.mocked(aiApi.submitNLQuery).mockResolvedValue(mockQueryWithClarification);

    const user = userEvent.setup();
    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ask a question about your hospital data...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ask a question about your hospital data...');
    await user.type(input, 'Show me revenue trends');

    const submitButton = screen.getByRole('button', { name: /Submit Query/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Need more information:')).toBeInTheDocument();
    });

    expect(
      screen.getByText(/What time period would you like to see/)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Would you like to see revenue by department/)
    ).toBeInTheDocument();
  });

  it('should populate input when example query is clicked', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);

    const user = userEvent.setup();
    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByText('What is the current bed occupancy rate?')).toBeInTheDocument();
    });

    const exampleChip = screen.getByText('What is the current bed occupancy rate?');
    await user.click(exampleChip);

    const input = screen.getByPlaceholderText('Ask a question about your hospital data...');
    expect(input).toHaveValue('What is the current bed occupancy rate?');
  });

  it('should display query history when show history is clicked', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue(mockQueryHistory);

    const user = userEvent.setup();
    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Show History/i })).toBeInTheDocument();
    });

    const historyButton = screen.getByRole('button', { name: /Show History/i });
    await user.click(historyButton);

    await waitFor(() => {
      expect(screen.getByText('Query History')).toBeInTheDocument();
    });

    expect(screen.getAllByText('What is the current bed occupancy rate?').length).toBeGreaterThan(0);
    expect(screen.getAllByText('How many patients were admitted this week?').length).toBeGreaterThan(0);
  });

  it('should load query from history when clicked', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue(mockQueryHistory);

    const user = userEvent.setup();
    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Show History/i })).toBeInTheDocument();
    });

    // Show history
    const historyButton = screen.getByRole('button', { name: /Show History/i });
    await user.click(historyButton);

    await waitFor(() => {
      expect(screen.getByText('Query History')).toBeInTheDocument();
    });

    // Click on a history item - find the specific ListItemButton (use getAllByText since the query may appear in example chips too)
    const historyTexts = screen.getAllByText('How many patients were admitted this week?');
    const historyItem = historyTexts[historyTexts.length - 1].closest('button');
    
    if (historyItem) {
      await user.click(historyItem);

      // Wait for the query to be displayed first
      await waitFor(() => {
        expect(screen.getByText('Your Query:')).toBeInTheDocument();
      });

      // Then check for the response section
      await waitFor(() => {
        expect(screen.getByText('Response:')).toBeInTheDocument();
      });

      // Finally check that the response text is displayed
      await waitFor(() => {
        const responseText = screen.getByText((content, element) => {
          return element?.textContent?.includes('A total of 125 patients were admitted this week') || false;
        });
        expect(responseText).toBeInTheDocument();
      });
    }
  });

  it('should disable submit button when query is empty', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);

    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Submit Query/i })).toBeInTheDocument();
    });

    const submitButton = screen.getByRole('button', { name: /Submit Query/i });
    expect(submitButton).toBeDisabled();
  });

  it('should show loading state while processing query', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);
    vi.mocked(aiApi.submitNLQuery).mockImplementation(
      () => new Promise((resolve) => setTimeout(() => resolve(mockQueryResponse), 100))
    );

    const user = userEvent.setup();
    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ask a question about your hospital data...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ask a question about your hospital data...');
    await user.type(input, 'Test query');

    const submitButton = screen.getByRole('button', { name: /Submit Query/i });
    await user.click(submitButton);

    // Check for loading state
    expect(screen.getByRole('button', { name: /Processing/i })).toBeInTheDocument();
    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display error message when query fails', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);
    vi.mocked(aiApi.submitNLQuery).mockRejectedValue(new Error('Query processing failed'));

    const user = userEvent.setup();
    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ask a question about your hospital data...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ask a question about your hospital data...');
    await user.type(input, 'Test query');

    const submitButton = screen.getByRole('button', { name: /Submit Query/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Query processing failed')).toBeInTheDocument();
    });
  });

  it('should clear input after successful query submission', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);
    vi.mocked(aiApi.submitNLQuery).mockResolvedValue(mockQueryResponse);

    const user = userEvent.setup();
    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(screen.getByPlaceholderText('Ask a question about your hospital data...')).toBeInTheDocument();
    });

    const input = screen.getByPlaceholderText('Ask a question about your hospital data...');
    await user.type(input, 'What is the current bed occupancy rate?');

    const submitButton = screen.getByRole('button', { name: /Submit Query/i });
    await user.click(submitButton);

    await waitFor(() => {
      expect(input).toHaveValue('');
    });
  });

  it('should display AI info alert', async () => {
    vi.mocked(aiApi.getQueryHistory).mockResolvedValue([]);

    renderWithProviders(<NLQueryPage />);

    await waitFor(() => {
      expect(
        screen.getByText(/Ask questions about your hospital data in plain English/)
      ).toBeInTheDocument();
    });
  });
});
