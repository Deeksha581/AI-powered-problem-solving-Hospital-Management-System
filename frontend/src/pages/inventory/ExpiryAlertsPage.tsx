import { useState, useEffect, useCallback } from 'react';
import {
  Box,
  Container,
  Card,
  CardContent,
  Typography,
  CircularProgress,
  Alert,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Chip,
  Switch,
  FormControlLabel,
  FormGroup,
  Paper,
} from '@mui/material';
import {
  Warning as WarningIcon,
  Error as ErrorIcon,
} from '@mui/icons-material';
import { inventoryApi, ExpiryAlert } from '@/api/inventory';

const ExpiryAlertsPage: React.FC = () => {
  const [alerts, setAlerts] = useState<ExpiryAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [emailNotifications, setEmailNotifications] = useState(true);
  const [criticalOnly, setCriticalOnly] = useState(false);

  const fetchAlerts = useCallback(async () => {
    try {
      setError(null);
      const data = await inventoryApi.getExpiryAlerts();
      // Sort by expiry date (earliest first)
      const sorted = data.sort(
        (a, b) => new Date(a.expiryDate).getTime() - new Date(b.expiryDate).getTime()
      );
      setAlerts(sorted);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load expiry alerts');
    }
  }, []);

  useEffect(() => {
    const loadData = async () => {
      setLoading(true);
      await fetchAlerts();
      setLoading(false);
    };
    loadData();
  }, [fetchAlerts]);

  const handleEmailNotificationToggle = () => {
    setEmailNotifications(!emailNotifications);
    // In a real implementation, this would save the preference to the backend
    console.log('Email notifications:', !emailNotifications);
  };

  const handleCriticalOnlyToggle = () => {
    setCriticalOnly(!criticalOnly);
    // In a real implementation, this would save the preference to the backend
    console.log('Critical only notifications:', !criticalOnly);
  };

  const getAlertSeverityColor = (alert: ExpiryAlert) => {
    if (alert.isCritical) return 'error';
    return 'warning';
  };

  const getAlertIcon = (alert: ExpiryAlert) => {
    if (alert.isCritical) {
      return <ErrorIcon color="error" />;
    }
    return <WarningIcon color="warning" />;
  };

  const formatExpiryDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString();
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '400px' }}>
        <CircularProgress />
      </Box>
    );
  }

  const criticalAlerts = alerts.filter((alert) => alert.isCritical);
  const warningAlerts = alerts.filter((alert) => !alert.isCritical);

  return (
    <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          Medicine Expiry Alerts
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Medicines expiring within 30 days
        </Typography>
      </Box>

      {error && (
        <Alert severity="error" onClose={() => setError(null)} sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      {/* Summary Cards */}
      <Box sx={{ display: 'flex', gap: 2, mb: 3 }}>
        <Card sx={{ flex: 1 }} data-testid="critical-alerts-card">
          <CardContent>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <ErrorIcon color="error" />
              <Box>
                <Typography variant="h4" data-testid="critical-count">{criticalAlerts.length}</Typography>
                <Typography variant="body2" color="text.secondary">
                  Critical Alerts (≤7 days)
                </Typography>
              </Box>
            </Box>
          </CardContent>
        </Card>
        <Card sx={{ flex: 1 }} data-testid="warning-alerts-card">
          <CardContent>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              <WarningIcon color="warning" />
              <Box>
                <Typography variant="h4" data-testid="warning-count">{warningAlerts.length}</Typography>
                <Typography variant="body2" color="text.secondary">
                  Warning Alerts (8-30 days)
                </Typography>
              </Box>
            </Box>
          </CardContent>
        </Card>
        <Card sx={{ flex: 1 }} data-testid="total-alerts-card">
          <CardContent>
            <Typography variant="h4" data-testid="total-count">{alerts.length}</Typography>
            <Typography variant="body2" color="text.secondary">
              Total Alerts
            </Typography>
          </CardContent>
        </Card>
      </Box>

      {/* Email Notification Preferences */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Typography variant="h6" gutterBottom>
            Email Notification Preferences
          </Typography>
          <FormGroup>
            <FormControlLabel
              control={
                <Switch
                  checked={emailNotifications}
                  onChange={handleEmailNotificationToggle}
                />
              }
              label="Enable email notifications for expiry alerts"
            />
            <FormControlLabel
              control={
                <Switch
                  checked={criticalOnly}
                  onChange={handleCriticalOnlyToggle}
                  disabled={!emailNotifications}
                />
              }
              label="Send emails for critical alerts only (≤7 days)"
            />
          </FormGroup>
        </CardContent>
      </Card>

      {/* Critical Alerts Section */}
      {criticalAlerts.length > 0 && (
        <Card sx={{ mb: 3 }}>
          <CardContent>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
              <ErrorIcon color="error" />
              <Typography variant="h6" color="error">
                Critical Alerts - Expiring Within 7 Days
              </Typography>
            </Box>
            <TableContainer component={Paper} variant="outlined">
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell>Item Name</TableCell>
                    <TableCell>Batch Number</TableCell>
                    <TableCell>Quantity</TableCell>
                    <TableCell>Expiry Date</TableCell>
                    <TableCell>Days Until Expiry</TableCell>
                    <TableCell>Status</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {criticalAlerts.map((alert) => (
                    <TableRow key={alert.alertId} sx={{ backgroundColor: 'error.light', opacity: 0.1 }}>
                      <TableCell>
                        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                          {getAlertIcon(alert)}
                          <Typography fontWeight="bold">{alert.itemName}</Typography>
                        </Box>
                      </TableCell>
                      <TableCell>{alert.batchNumber}</TableCell>
                      <TableCell>{alert.quantity}</TableCell>
                      <TableCell>
                        <Typography color="error" fontWeight="bold">
                          {formatExpiryDate(alert.expiryDate)}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        <Chip
                          label={`${alert.daysUntilExpiry} days`}
                          color="error"
                          size="small"
                        />
                      </TableCell>
                      <TableCell>
                        <Chip
                          label={alert.status}
                          color={getAlertSeverityColor(alert)}
                          size="small"
                        />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </CardContent>
        </Card>
      )}

      {/* Warning Alerts Section */}
      {warningAlerts.length > 0 && (
        <Card>
          <CardContent>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
              <WarningIcon color="warning" />
              <Typography variant="h6" color="warning.main">
                Warning Alerts - Expiring Within 8-30 Days
              </Typography>
            </Box>
            <TableContainer component={Paper} variant="outlined">
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell>Item Name</TableCell>
                    <TableCell>Batch Number</TableCell>
                    <TableCell>Quantity</TableCell>
                    <TableCell>Expiry Date</TableCell>
                    <TableCell>Days Until Expiry</TableCell>
                    <TableCell>Status</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {warningAlerts.map((alert) => (
                    <TableRow key={alert.alertId}>
                      <TableCell>
                        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                          {getAlertIcon(alert)}
                          {alert.itemName}
                        </Box>
                      </TableCell>
                      <TableCell>{alert.batchNumber}</TableCell>
                      <TableCell>{alert.quantity}</TableCell>
                      <TableCell>{formatExpiryDate(alert.expiryDate)}</TableCell>
                      <TableCell>
                        <Chip
                          label={`${alert.daysUntilExpiry} days`}
                          color="warning"
                          size="small"
                        />
                      </TableCell>
                      <TableCell>
                        <Chip
                          label={alert.status}
                          color={getAlertSeverityColor(alert)}
                          size="small"
                        />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </CardContent>
        </Card>
      )}

      {/* No Alerts Message */}
      {alerts.length === 0 && (
        <Card>
          <CardContent>
            <Box sx={{ textAlign: 'center', py: 4 }}>
              <Typography variant="h6" color="text.secondary">
                No expiry alerts at this time
              </Typography>
              <Typography variant="body2" color="text.secondary">
                All medicines are within safe expiry periods
              </Typography>
            </Box>
          </CardContent>
        </Card>
      )}
    </Container>
  );
};

export default ExpiryAlertsPage;
