import { useState, useEffect, useCallback } from 'react';
import {
  Box,
  Container,
  Grid,
  Card,
  CardContent,
  Typography,
  CircularProgress,
  Alert,
  Paper,
} from '@mui/material';
import {
  Hotel as BedIcon,
  People as PeopleIcon,
  AttachMoney as MoneyIcon,
  Warning as WarningIcon,
} from '@mui/icons-material';
import { adminApi, KPIData } from '@/api/admin';

const AUTO_REFRESH_INTERVAL = 5 * 60 * 1000; // 5 minutes in milliseconds

interface KPICardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: React.ReactNode;
  color: string;
}

const KPICard: React.FC<KPICardProps> = ({ title, value, subtitle, icon, color }) => {
  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
          <Box
            sx={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              width: 48,
              height: 48,
              borderRadius: 2,
              bgcolor: `${color}.light`,
              color: `${color}.main`,
              mr: 2,
            }}
          >
            {icon}
          </Box>
          <Typography variant="h6" component="div" color="text.secondary">
            {title}
          </Typography>
        </Box>
        <Typography variant="h3" component="div" sx={{ mb: 1 }}>
          {value}
        </Typography>
        {subtitle && (
          <Typography variant="body2" color="text.secondary">
            {subtitle}
          </Typography>
        )}
      </CardContent>
    </Card>
  );
};

const AdminDashboardPage: React.FC = () => {
  const [kpiData, setKpiData] = useState<KPIData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefresh, setLastRefresh] = useState<Date>(new Date());

  const fetchKPIData = useCallback(async () => {
    try {
      setError(null);
      const data = await adminApi.getDashboardKPIs();
      setKpiData(data);
      setLastRefresh(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load KPI data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchKPIData();

    // Set up auto-refresh every 5 minutes
    const intervalId = setInterval(() => {
      fetchKPIData();
    }, AUTO_REFRESH_INTERVAL);

    return () => clearInterval(intervalId);
  }, [fetchKPIData]);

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

  if (!kpiData) {
    return null;
  }

  return (
    <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          Admin Dashboard
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Last updated: {lastRefresh.toLocaleTimeString()} (Auto-refreshes every 5 minutes)
        </Typography>
      </Box>

      <Grid container spacing={3}>
        {/* Bed Occupancy KPI */}
        <Grid item xs={12} sm={6} md={3}>
          <KPICard
            title="Bed Occupancy"
            value={`${kpiData.bedOccupancy.percentage}%`}
            subtitle={`${kpiData.bedOccupancy.occupied} of ${kpiData.bedOccupancy.total} beds`}
            icon={<BedIcon />}
            color="primary"
          />
        </Grid>

        {/* Patient Count KPI */}
        <Grid item xs={12} sm={6} md={3}>
          <KPICard
            title="Patient Count"
            value={kpiData.patientCount.total}
            subtitle={`${kpiData.patientCount.admissions} admissions, ${kpiData.patientCount.discharges} discharges`}
            icon={<PeopleIcon />}
            color="success"
          />
        </Grid>

        {/* Pending Billing KPI */}
        <Grid item xs={12} sm={6} md={3}>
          <KPICard
            title="Pending Billing"
            value={`$${kpiData.pendingBilling.amount.toLocaleString('en-US')}`}
            subtitle={`${kpiData.pendingBilling.invoiceCount} invoices`}
            icon={<MoneyIcon />}
            color="warning"
          />
        </Grid>

        {/* Critical Inventory KPI */}
        <Grid item xs={12} sm={6} md={3}>
          <KPICard
            title="Critical Inventory"
            value={kpiData.criticalInventory.itemCount}
            subtitle="Items below reorder level"
            icon={<WarningIcon />}
            color="error"
          />
        </Grid>

        {/* Critical Inventory Details */}
        {kpiData.criticalInventory.itemCount > 0 && (
          <Grid item xs={12}>
            <Paper sx={{ p: 2 }}>
              <Typography variant="h6" gutterBottom>
                Critical Inventory Items
              </Typography>
              <Box sx={{ mt: 2 }}>
                {kpiData.criticalInventory.items.map((item) => (
                  <Box
                    key={item.itemId}
                    sx={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      py: 1,
                      borderBottom: '1px solid',
                      borderColor: 'divider',
                      '&:last-child': { borderBottom: 'none' },
                    }}
                  >
                    <Typography variant="body1">{item.itemName}</Typography>
                    <Typography variant="body2" color="error">
                      {item.currentQuantity} / {item.reorderLevel} (reorder level)
                    </Typography>
                  </Box>
                ))}
              </Box>
            </Paper>
          </Grid>
        )}
      </Grid>
    </Container>
  );
};

export default AdminDashboardPage;
