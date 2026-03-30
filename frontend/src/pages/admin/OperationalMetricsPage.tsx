import { useState, useEffect } from 'react';
import {
  Box,
  Container,
  Typography,
  Paper,
  Grid,
  CircularProgress,
  Alert,
  Card,
  CardContent,
  Chip,
  List,
  ListItem,
  ListItemText,
  Divider,
} from '@mui/material';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  Area,
  AreaChart,
} from 'recharts';
import {
  Warning as WarningIcon,
  Error as ErrorIcon,
  Info as InfoIcon,
} from '@mui/icons-material';
import { adminApi, OperationalMetrics } from '@/api/admin';

const OperationalMetricsPage: React.FC = () => {
  const [metrics, setMetrics] = useState<OperationalMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchMetrics();
  }, []);

  const fetchMetrics = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await adminApi.getOperationalMetrics();
      setMetrics(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load operational metrics');
    } finally {
      setLoading(false);
    }
  };

  const getSeverityColor = (severity: string) => {
    const colors: Record<string, 'error' | 'warning' | 'info' | 'default'> = {
      Critical: 'error',
      High: 'error',
      Medium: 'warning',
      Low: 'info',
    };
    return colors[severity] || 'default';
  };

  const getSeverityIcon = (severity: string) => {
    switch (severity) {
      case 'Critical':
      case 'High':
        return <ErrorIcon fontSize="small" />;
      case 'Medium':
        return <WarningIcon fontSize="small" />;
      default:
        return <InfoIcon fontSize="small" />;
    }
  };

  const getPriorityColor = (priority: string) => {
    const colors: Record<string, 'error' | 'warning' | 'info' | 'default'> = {
      High: 'error',
      Medium: 'warning',
      Low: 'info',
    };
    return colors[priority] || 'default';
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '400px' }}>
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
    return null;
  }

  // Transform data for charts
  const patientInflowData = metrics.patientInflow.predictions.map((pred) => ({
    date: new Date(pred.date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    predicted: pred.predictedValue,
    lower: pred.confidenceIntervalLower,
    upper: pred.confidenceIntervalUpper,
  }));

  const bedOccupancyData = metrics.bedOccupancy.forecasts.map((forecast) => ({
    date: new Date(forecast.date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
    predicted: forecast.predictedValue,
    lower: forecast.confidenceIntervalLower,
    upper: forecast.confidenceIntervalUpper,
  }));

  return (
    <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
      <Typography variant="h4" component="h1" gutterBottom>
        Operational Metrics
      </Typography>

      <Grid container spacing={3}>
        {/* Patient Inflow Predictions */}
        <Grid item xs={12} lg={6}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              Patient Inflow Predictions (7-Day Forecast)
            </Typography>
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={patientInflowData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Area
                  type="monotone"
                  dataKey="upper"
                  stackId="1"
                  stroke="#82ca9d"
                  fill="#82ca9d"
                  fillOpacity={0.2}
                  name="Upper Confidence"
                />
                <Area
                  type="monotone"
                  dataKey="predicted"
                  stackId="2"
                  stroke="#8884d8"
                  fill="#8884d8"
                  fillOpacity={0.6}
                  name="Predicted"
                />
                <Area
                  type="monotone"
                  dataKey="lower"
                  stackId="3"
                  stroke="#ffc658"
                  fill="#ffc658"
                  fillOpacity={0.2}
                  name="Lower Confidence"
                />
              </AreaChart>
            </ResponsiveContainer>
          </Paper>
        </Grid>

        {/* Bed Occupancy Forecasts */}
        <Grid item xs={12} lg={6}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              Bed Occupancy Forecasts (7-Day Forecast)
            </Typography>
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={bedOccupancyData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="predicted"
                  stroke="#8884d8"
                  strokeWidth={2}
                  name="Predicted %"
                />
                <Line
                  type="monotone"
                  dataKey="upper"
                  stroke="#82ca9d"
                  strokeDasharray="5 5"
                  name="Upper Bound"
                />
                <Line
                  type="monotone"
                  dataKey="lower"
                  stroke="#ffc658"
                  strokeDasharray="5 5"
                  name="Lower Bound"
                />
              </LineChart>
            </ResponsiveContainer>
          </Paper>
        </Grid>

        {/* Anomaly Alerts */}
        <Grid item xs={12} lg={6}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              Anomaly Alerts
            </Typography>
            {metrics.anomalies.length === 0 ? (
              <Typography variant="body2" color="text.secondary" sx={{ py: 2 }}>
                No anomalies detected
              </Typography>
            ) : (
              <List>
                {metrics.anomalies.map((anomaly, index) => (
                  <Box key={anomaly.anomalyId}>
                    <ListItem alignItems="flex-start" sx={{ px: 0 }}>
                      <ListItemText
                        primary={
                          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
                            <Chip
                              icon={getSeverityIcon(anomaly.severity)}
                              label={anomaly.severity}
                              color={getSeverityColor(anomaly.severity)}
                              size="small"
                            />
                            <Chip
                              label={anomaly.anomalyType.replace('_', ' ')}
                              size="small"
                              variant="outlined"
                            />
                            <Chip
                              label={anomaly.status}
                              size="small"
                              color={anomaly.status === 'Open' ? 'warning' : 'default'}
                            />
                          </Box>
                        }
                        secondary={
                          <>
                            <Typography variant="body2" component="span" sx={{ display: 'block', mb: 0.5 }}>
                              {anomaly.description}
                            </Typography>
                            <Typography variant="caption" color="text.secondary">
                              Detected: {new Date(anomaly.detectedAt).toLocaleString()}
                            </Typography>
                          </>
                        }
                      />
                    </ListItem>
                    {index < metrics.anomalies.length - 1 && <Divider />}
                  </Box>
                ))}
              </List>
            )}
          </Paper>
        </Grid>

        {/* Bottleneck Identification */}
        <Grid item xs={12} lg={6}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              Operational Bottlenecks
            </Typography>
            {metrics.bottlenecks.length === 0 ? (
              <Typography variant="body2" color="text.secondary" sx={{ py: 2 }}>
                No bottlenecks identified
              </Typography>
            ) : (
              <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                {metrics.bottlenecks.map((bottleneck) => (
                  <Card key={bottleneck.bottleneckId} variant="outlined">
                    <CardContent>
                      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
                        <Typography variant="subtitle1" fontWeight="bold">
                          {bottleneck.area}
                        </Typography>
                        <Chip
                          label={`${bottleneck.priority} Priority`}
                          color={getPriorityColor(bottleneck.priority)}
                          size="small"
                        />
                      </Box>
                      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
                        Impact: {bottleneck.impact}
                      </Typography>
                      <Typography variant="body2" fontWeight="medium" sx={{ mb: 1 }}>
                        Recommendations:
                      </Typography>
                      <List dense sx={{ pl: 2 }}>
                        {bottleneck.recommendations.map((rec, idx) => (
                          <ListItem key={idx} sx={{ py: 0.5, px: 0 }}>
                            <Typography variant="body2">• {rec}</Typography>
                          </ListItem>
                        ))}
                      </List>
                    </CardContent>
                  </Card>
                ))}
              </Box>
            )}
          </Paper>
        </Grid>
      </Grid>
    </Container>
  );
};

export default OperationalMetricsPage;
