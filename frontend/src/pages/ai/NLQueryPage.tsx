import { useState, useEffect } from 'react';
import {
  Box,
  Container,
  Typography,
  TextField,
  Button,
  Paper,
  CircularProgress,
  Alert,
  Card,
  CardContent,
  Chip,
  Divider,
  List,
  ListItem,
  ListItemButton,
  ListItemText,
  Grid,
} from '@mui/material';
import {
  Send as SendIcon,
  History as HistoryIcon,
  Psychology as AIIcon,
  HelpOutline as QuestionIcon,
} from '@mui/icons-material';
import { aiApi, NLQueryResponse } from '@/api/ai';
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';

const EXAMPLE_QUERIES = [
  'What is the current bed occupancy rate?',
  'Show me revenue trends for the last 30 days',
  'Which inventory items are running low?',
  'How many patients were admitted this week?',
  'What are the top billing issues?',
];

const QueryVisualization: React.FC<{ visualization: any }> = ({ visualization }) => {
  if (visualization.type === 'chart') {
    const chartData = visualization.data;
    
    if (chartData.chartType === 'line') {
      return (
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={chartData.data}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey={chartData.xKey} />
            <YAxis />
            <Tooltip />
            <Legend />
            {chartData.lines?.map((line: any, index: number) => (
              <Line
                key={index}
                type="monotone"
                dataKey={line.dataKey}
                stroke={line.color || '#8884d8'}
                name={line.name}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      );
    }

    if (chartData.chartType === 'bar') {
      return (
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={chartData.data}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey={chartData.xKey} />
            <YAxis />
            <Tooltip />
            <Legend />
            {chartData.bars?.map((bar: any, index: number) => (
              <Bar
                key={index}
                dataKey={bar.dataKey}
                fill={bar.color || '#8884d8'}
                name={bar.name}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      );
    }
  }

  if (visualization.type === 'table') {
    return (
      <Box sx={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr>
              {visualization.data.columns?.map((col: string, index: number) => (
                <th
                  key={index}
                  style={{
                    padding: '12px',
                    textAlign: 'left',
                    borderBottom: '2px solid #ddd',
                    fontWeight: 600,
                  }}
                >
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visualization.data.rows?.map((row: any, rowIndex: number) => (
              <tr key={rowIndex}>
                {visualization.data.columns?.map((col: string, colIndex: number) => (
                  <td
                    key={colIndex}
                    style={{
                      padding: '12px',
                      borderBottom: '1px solid #ddd',
                    }}
                  >
                    {row[col]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </Box>
    );
  }

  if (visualization.type === 'metric') {
    return (
      <Grid container spacing={2}>
        {visualization.data.metrics?.map((metric: any, index: number) => (
          <Grid item xs={12} sm={6} md={4} key={index}>
            <Paper sx={{ p: 2, textAlign: 'center' }}>
              <Typography variant="h4" color="primary">
                {metric.value}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {metric.label}
              </Typography>
            </Paper>
          </Grid>
        ))}
      </Grid>
    );
  }

  return null;
};

const QueryResult: React.FC<{ result: NLQueryResponse }> = ({ result }) => {
  return (
    <Card sx={{ mb: 2 }}>
      <CardContent>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
          <AIIcon color="primary" />
          <Typography variant="subtitle2" color="text.secondary">
            {new Date(result.timestamp).toLocaleString()}
          </Typography>
        </Box>

        <Paper sx={{ p: 2, mb: 2, bgcolor: 'grey.50' }}>
          <Typography variant="body2" fontWeight={600} gutterBottom>
            Your Query:
          </Typography>
          <Typography variant="body1">{result.query}</Typography>
        </Paper>

        <Paper sx={{ p: 2, mb: 2, bgcolor: 'primary.50' }}>
          <Typography variant="body2" fontWeight={600} gutterBottom>
            Response:
          </Typography>
          <Typography variant="body1">{result.response}</Typography>
        </Paper>

        {result.visualizations && result.visualizations.length > 0 && (
          <Box sx={{ mt: 3 }}>
            {result.visualizations.map((viz, index) => (
              <Box key={index} sx={{ mb: 3 }}>
                <QueryVisualization visualization={viz} />
              </Box>
            ))}
          </Box>
        )}

        {result.clarificationNeeded && result.clarificationQuestions && (
          <Alert severity="info" icon={<QuestionIcon />} sx={{ mt: 2 }}>
            <Typography variant="body2" fontWeight={600} gutterBottom>
              Need more information:
            </Typography>
            <ul style={{ margin: 0, paddingLeft: '20px' }}>
              {result.clarificationQuestions.map((question, index) => (
                <li key={index}>
                  <Typography variant="body2">{question}</Typography>
                </li>
              ))}
            </ul>
          </Alert>
        )}
      </CardContent>
    </Card>
  );
};

const NLQueryPage: React.FC = () => {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentResult, setCurrentResult] = useState<NLQueryResponse | null>(null);
  const [queryHistory, setQueryHistory] = useState<NLQueryResponse[]>([]);
  const [showHistory, setShowHistory] = useState(false);

  useEffect(() => {
    fetchQueryHistory();
  }, []);

  const fetchQueryHistory = async () => {
    try {
      const history = await aiApi.getQueryHistory();
      setQueryHistory(history);
    } catch (err) {
      console.error('Failed to load query history:', err);
    }
  };

  const handleSubmitQuery = async () => {
    if (!query.trim()) return;

    setLoading(true);
    setError(null);

    try {
      const result = await aiApi.submitNLQuery({ query: query.trim() });
      setCurrentResult(result);
      setQueryHistory([result, ...queryHistory]);
      setQuery('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to process query');
    } finally {
      setLoading(false);
    }
  };

  const handleExampleQuery = (exampleQuery: string) => {
    setQuery(exampleQuery);
  };

  const handleHistoryClick = (historyItem: NLQueryResponse) => {
    setCurrentResult(historyItem);
    setShowHistory(false);
  };

  return (
    <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          Natural Language Query Interface
        </Typography>
        <Alert severity="info" icon={<AIIcon />} sx={{ mt: 2 }}>
          Ask questions about your hospital data in plain English. The AI will interpret your query
          and provide relevant insights.
        </Alert>
      </Box>

      {error && (
        <Alert severity="error" onClose={() => setError(null)} sx={{ mb: 2 }}>
          {error}
        </Alert>
      )}

      <Paper sx={{ p: 3, mb: 3 }}>
        <TextField
          fullWidth
          multiline
          rows={3}
          placeholder="Ask a question about your hospital data..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyPress={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              handleSubmitQuery();
            }
          }}
          disabled={loading}
        />

        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mt: 2 }}>
          <Button
            variant="outlined"
            startIcon={<HistoryIcon />}
            onClick={() => setShowHistory(!showHistory)}
          >
            {showHistory ? 'Hide History' : 'Show History'}
          </Button>

          <Button
            variant="contained"
            endIcon={loading ? <CircularProgress size={20} /> : <SendIcon />}
            onClick={handleSubmitQuery}
            disabled={loading || !query.trim()}
          >
            {loading ? 'Processing...' : 'Submit Query'}
          </Button>
        </Box>

        <Box sx={{ mt: 2 }}>
          <Typography variant="body2" color="text.secondary" gutterBottom>
            Example queries:
          </Typography>
          <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
            {EXAMPLE_QUERIES.map((example, index) => (
              <Chip
                key={index}
                label={example}
                onClick={() => handleExampleQuery(example)}
                clickable
                size="small"
              />
            ))}
          </Box>
        </Box>
      </Paper>

      {showHistory && queryHistory.length > 0 && (
        <Paper sx={{ mb: 3 }}>
          <Box sx={{ p: 2, borderBottom: '1px solid', borderColor: 'divider' }}>
            <Typography variant="h6">Query History</Typography>
          </Box>
          <List>
            {queryHistory.slice(0, 10).map((item, index) => (
              <ListItem key={item.queryId} disablePadding>
                <ListItemButton onClick={() => handleHistoryClick(item)}>
                  <ListItemText
                    primary={item.query}
                    secondary={new Date(item.timestamp).toLocaleString()}
                  />
                </ListItemButton>
              </ListItem>
            ))}
          </List>
        </Paper>
      )}

      {currentResult && <QueryResult result={currentResult} />}
    </Container>
  );
};

export default NLQueryPage;
