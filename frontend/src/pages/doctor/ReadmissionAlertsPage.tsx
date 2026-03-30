import { useState, useEffect, useCallback } from 'react';
import {
  Box,
  Container,
  Paper,
  Typography,
  CircularProgress,
  Alert,
  Grid,
  Card,
  CardContent,
  Chip,
  List,
  ListItem,
  ListItemIcon,
  ListItemText,
  Divider,
} from '@mui/material';
import {
  Warning as WarningIcon,
  CheckCircle as CheckIcon,
  Lightbulb as RecommendationIcon,
  AutoAwesome as AIIcon,
} from '@mui/icons-material';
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
  Cell,
} from 'recharts';
import { doctorApi, ReadmissionMetrics } from '@/api/doctor';

const ALERT_THRESHOLD = 15; // 15% readmission rate threshold

const ReadmissionAlertsPage: React.FC = () => {
  const [metrics, setMetrics] = useState<ReadmissionMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchReadmissionMetrics = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await doctorApi.getReadmissionMetrics();
      setMetrics(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load readmission metrics');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchReadmissionMetrics();
  }, [fetchReadmissionMetrics]);

  const getStatusColor = (rate: number): 'success' | 'warning' | 'error' => {
    if (rate < 10) return 'success';
    if (rate < ALERT_THRESHOLD) return 'warning';
    return 'error';
  };

  const getStatusIcon = (rate: number) => {
    if (rate < 10) return <CheckIcon />;
    if (rate < ALERT_THRESHOLD) return <WarningIcon />;
    return <WarningIcon />;
  };

  if (loading) {
    return (
      <Box
        sx={{
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          minHeight: '400px',
        }}
      >
        <CircularProgress />
      </Box>
    );
  }

  if (error) {
    return (
      <Container maxWidth="lg" sx={{ mt: 4 }}>
        <Alert severity="error" onClose={() => setError(null)}>
          {error}
        </Alert>
      </Container>
    );
  }

  if (!metrics) {
    return (
      <Container maxWidth="lg" sx={{ mt: 4 }}>
        <Alert severity="warning">No readmission metrics available</Alert>
      </Container>
    );
  }

  const highRiskCategories = metrics.diagnosisCategories.filter(
    (cat) => cat.rate >= ALERT_THRESHOLD
  );

  const chartData = metrics.diagnosisCategories.map((cat) => ({
    category: cat.category,
    rate: cat.rate,
    count: cat.count,
  }));

  return (
    <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          Readmission Rate Monitoring
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Track and analyze patient readmission rates to improve discharge planning
        </Typography>
      </Box>

      {/* Overall Readmission Rate */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Grid container spacing={3} alignItems="center">
          <Grid item xs={12} md={4}>
            <Box sx={{ textAlign: 'center' }}>
              <Typography variant="h6" color="text.secondary" gutterBottom>
                Overall Readmission Rate
              </Typography>
              <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 1 }}>
                <Typography
                  variant="h2"
                  component="div"
                  color={
                    metrics.overallRate < 10
                      ? 'success.main'
                      : metrics.overallRate < ALERT_THRESHOLD
                      ? 'warning.main'
                      : 'error.main'
                  }
                >
                  {metrics.overallRate.toFixed(1)}%
                </Typography>
                {getStatusIcon(metrics.overallRate)}
              </Box>
              <Chip
                label={
                  metrics.overallRate < ALERT_THRESHOLD
                    ? 'Within Target'
                    : 'Above Threshold'
                }
                color={getStatusColor(metrics.overallRate)}
                sx={{ mt: 1 }}
              />
            </Box>
          </Grid>
          <Grid item xs={12} md={8}>
            <Typography variant="subtitle1" gutterBottom>
              Readmission Rate Trend
            </Typography>
            <ResponsiveContainer width="100%" height={200}>
              <LineChart data={metrics.trend}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="period" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="rate"
                  stroke="#1976d2"
                  strokeWidth={2}
                  name="Readmission Rate (%)"
                />
              </LineChart>
            </ResponsiveContainer>
          </Grid>
        </Grid>
      </Paper>

      {/* High Risk Alert */}
      {highRiskCategories.length > 0 && (
        <Alert severity="error" icon={<WarningIcon />} sx={{ mb: 3 }}>
          <Typography variant="body1" fontWeight="bold" gutterBottom>
            High Readmission Alert
          </Typography>
          <Typography variant="body2">
            {highRiskCategories.length} diagnosis{' '}
            {highRiskCategories.length === 1 ? 'category has' : 'categories have'} readmission
            rates exceeding the {ALERT_THRESHOLD}% threshold. Review AI recommendations below to
            reduce readmissions.
          </Typography>
        </Alert>
      )}

      {/* Diagnosis Categories with High Readmission Rates */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          Readmission Rates by Diagnosis Category
        </Typography>
        <ResponsiveContainer width="100%" height={400}>
          <BarChart data={chartData} layout="vertical">
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis type="number" />
            <YAxis dataKey="category" type="category" width={150} />
            <Tooltip />
            <Legend />
            <Bar dataKey="rate" name="Readmission Rate (%)">
              {chartData.map((entry, index) => (
                <Cell
                  key={`cell-${index}`}
                  fill={
                    entry.rate >= ALERT_THRESHOLD
                      ? '#d32f2f'
                      : entry.rate >= 10
                      ? '#ed6c02'
                      : '#2e7d32'
                  }
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>

        <Divider sx={{ my: 3 }} />

        <Grid container spacing={2}>
          {metrics.diagnosisCategories.map((category) => (
            <Grid item xs={12} sm={6} md={4} key={category.category}>
              <Card
                variant="outlined"
                sx={{
                  borderColor:
                    category.rate >= ALERT_THRESHOLD
                      ? 'error.main'
                      : category.rate >= 10
                      ? 'warning.main'
                      : 'success.main',
                  borderWidth: 2,
                }}
              >
                <CardContent>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
                    <Typography variant="subtitle2" fontWeight="bold">
                      {category.category}
                    </Typography>
                    <Chip
                      label={`${category.rate.toFixed(1)}%`}
                      color={getStatusColor(category.rate)}
                      size="small"
                    />
                  </Box>
                  <Typography variant="body2" color="text.secondary">
                    {category.count} readmissions
                  </Typography>
                  {category.rate >= ALERT_THRESHOLD && (
                    <Box sx={{ mt: 1 }}>
                      <Chip
                        icon={<WarningIcon />}
                        label="High Risk"
                        color="error"
                        size="small"
                        variant="outlined"
                      />
                    </Box>
                  )}
                </CardContent>
              </Card>
            </Grid>
          ))}
        </Grid>
      </Paper>

      {/* AI Recommendations */}
      <Paper sx={{ p: 3 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
          <AIIcon color="primary" />
          <Typography variant="h6">AI Recommendations for Reducing Readmissions</Typography>
          <Chip label="AI Generated" color="primary" size="small" variant="outlined" />
        </Box>

        <Alert severity="info" icon={<RecommendationIcon />} sx={{ mb: 2 }}>
          <Typography variant="body2">
            These recommendations are generated by AI based on analysis of readmission patterns.
            Please review and implement as appropriate for your clinical practice.
          </Typography>
        </Alert>

        <List>
          {metrics.recommendations.map((recommendation, index) => (
            <ListItem key={index} alignItems="flex-start">
              <ListItemIcon>
                <RecommendationIcon color="primary" />
              </ListItemIcon>
              <ListItemText
                primary={
                  <Typography variant="body1" fontWeight="medium">
                    Recommendation {index + 1}
                  </Typography>
                }
                secondary={
                  <Typography variant="body2" color="text.secondary">
                    {recommendation}
                  </Typography>
                }
              />
            </ListItem>
          ))}
        </List>

        <Divider sx={{ my: 2 }} />

        <Alert severity="warning" icon={<WarningIcon />}>
          <Typography variant="body2" fontWeight="bold" gutterBottom>
            AI Disclaimer
          </Typography>
          <Typography variant="body2">
            AI provides operational recommendations only, not medical diagnosis. All
            recommendations should be reviewed by qualified healthcare professionals before
            implementation.
          </Typography>
        </Alert>
      </Paper>
    </Container>
  );
};

export default ReadmissionAlertsPage;
