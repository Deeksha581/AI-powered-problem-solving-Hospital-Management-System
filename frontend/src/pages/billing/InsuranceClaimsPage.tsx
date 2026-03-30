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
  Button,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Chip,
  MenuItem,
  Tabs,
  Tab,
  IconButton,
} from '@mui/material';
import {
  Add as AddIcon,
  Warning as WarningIcon,
  Delete as DeleteIcon,
} from '@mui/icons-material';
import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip } from 'recharts';
import { billingApi, InsuranceClaim, CreateClaimRequest, FraudAlert } from '@/api/billing';

const CLAIM_STATUSES = ['All', 'Submitted', 'Under_Review', 'Approved', 'Rejected'];
const STATUS_COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042'];

const InsuranceClaimsPage: React.FC = () => {
  const [claims, setClaims] = useState<InsuranceClaim[]>([]);
  const [fraudAlerts, setFraudAlerts] = useState<FraudAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [statusDialogOpen, setStatusDialogOpen] = useState(false);
  const [selectedClaim, setSelectedClaim] = useState<InsuranceClaim | null>(null);
  const [statusFilter, setStatusFilter] = useState('All');

  // Create claim form state
  const [patientId, setPatientId] = useState('');
  const [invoiceId, setInvoiceId] = useState('');
  const [insuranceProvider, setInsuranceProvider] = useState('');
  const [policyNumber, setPolicyNumber] = useState('');
  const [claimAmount, setClaimAmount] = useState(0);
  const [treatmentCodes, setTreatmentCodes] = useState<string[]>(['']);

  // Update status form state
  const [newStatus, setNewStatus] = useState('');

  const fetchClaims = useCallback(async () => {
    try {
      setError(null);
      const data = await billingApi.getClaims();
      setClaims(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load claims');
    }
  }, []);

  const fetchFraudAlerts = useCallback(async () => {
    try {
      const data = await billingApi.getFraudAlerts();
      setFraudAlerts(data);
    } catch (err) {
      console.error('Failed to load fraud alerts:', err);
    }
  }, []);

  useEffect(() => {
    const loadData = async () => {
      setLoading(true);
      await Promise.all([fetchClaims(), fetchFraudAlerts()]);
      setLoading(false);
    };
    loadData();
  }, [fetchClaims, fetchFraudAlerts]);

  const handleCreateClaim = async () => {
    try {
      const claimData: CreateClaimRequest = {
        patientId,
        invoiceId,
        insuranceProvider,
        policyNumber,
        claimAmount,
        treatmentCodes: treatmentCodes.filter(code => code.trim() !== ''),
      };
      await billingApi.createClaim(claimData);
      setCreateDialogOpen(false);
      resetCreateForm();
      await fetchClaims();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create claim');
    }
  };

  const handleUpdateStatus = async () => {
    if (!selectedClaim) return;

    try {
      await billingApi.updateClaimStatus(selectedClaim.claimId, { status: newStatus });
      setStatusDialogOpen(false);
      setSelectedClaim(null);
      setNewStatus('');
      await fetchClaims();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update claim status');
    }
  };

  const resetCreateForm = () => {
    setPatientId('');
    setInvoiceId('');
    setInsuranceProvider('');
    setPolicyNumber('');
    setClaimAmount(0);
    setTreatmentCodes(['']);
  };

  const addTreatmentCodeRow = () => {
    setTreatmentCodes([...treatmentCodes, '']);
  };

  const removeTreatmentCodeRow = (index: number) => {
    setTreatmentCodes(treatmentCodes.filter((_, i) => i !== index));
  };

  const updateTreatmentCode = (index: number, value: string) => {
    const updated = [...treatmentCodes];
    updated[index] = value;
    setTreatmentCodes(updated);
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'Approved':
        return 'success';
      case 'Submitted':
        return 'info';
      case 'Under_Review':
        return 'warning';
      case 'Rejected':
        return 'error';
      default:
        return 'default';
    }
  };

  const openStatusDialog = (claim: InsuranceClaim) => {
    setSelectedClaim(claim);
    setNewStatus(claim.status);
    setStatusDialogOpen(true);
  };

  const filteredClaims = statusFilter === 'All'
    ? claims
    : claims.filter(claim => claim.status === statusFilter);

  // Calculate approval rate
  const totalClaims = claims.length;
  const approvedClaims = claims.filter(c => c.status === 'Approved').length;
  const approvalRate = totalClaims > 0 ? ((approvedClaims / totalClaims) * 100).toFixed(1) : '0';

  // Prepare data for pie chart
  const statusCounts = CLAIM_STATUSES.slice(1).map(status => ({
    name: status,
    value: claims.filter(c => c.status === status).length,
  }));

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '400px' }}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h4" component="h1">
          Insurance Claims
        </Typography>
        <Button
          variant="contained"
          startIcon={<AddIcon />}
          onClick={() => setCreateDialogOpen(true)}
        >
          Create Claim
        </Button>
      </Box>

      {error && (
        <Alert severity="error" onClose={() => setError(null)} sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      <Grid container spacing={3}>
        {/* Metrics Cards */}
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Total Claims
              </Typography>
              <Typography variant="h3">{totalClaims}</Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Approval Rate
              </Typography>
              <Typography variant="h3">{approvalRate}%</Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} md={4}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Fraud Alerts
              </Typography>
              <Typography variant="h3" color="error">
                {fraudAlerts.length}
              </Typography>
            </CardContent>
          </Card>
        </Grid>

        {/* Status Distribution Chart */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Claims by Status
              </Typography>
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie
                    data={statusCounts}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, value }) => `${name}: ${value}`}
                    outerRadius={80}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {statusCounts.map((_, index) => (
                      <Cell key={`cell-${index}`} fill={STATUS_COLORS[index % STATUS_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Fraud Alerts */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Fraud Detection Alerts
              </Typography>
              {fraudAlerts.length === 0 ? (
                <Typography variant="body2" color="text.secondary">
                  No fraud alerts detected
                </Typography>
              ) : (
                <Box sx={{ maxHeight: 300, overflow: 'auto' }}>
                  {fraudAlerts.map((alert) => (
                    <Alert
                      key={alert.alertId}
                      severity={alert.requiresSupervisorApproval ? 'error' : 'warning'}
                      icon={<WarningIcon />}
                      sx={{ mb: 1 }}
                    >
                      <Typography variant="body2" fontWeight="bold">
                        Anomaly Score: {alert.anomalyScore.toFixed(2)}
                      </Typography>
                      <Typography variant="body2">{alert.reason}</Typography>
                      <Typography variant="caption" color="text.secondary">
                        Detected: {new Date(alert.detectedAt).toLocaleString()}
                      </Typography>
                      {alert.requiresSupervisorApproval && (
                        <Chip label="Requires Supervisor Approval" color="error" size="small" sx={{ mt: 1 }} />
                      )}
                    </Alert>
                  ))}
                </Box>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Claims List */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Box sx={{ borderBottom: 1, borderColor: 'divider', mb: 2 }}>
                <Tabs value={statusFilter} onChange={(_, value) => setStatusFilter(value)}>
                  {CLAIM_STATUSES.map((status) => (
                    <Tab key={status} label={status} value={status} />
                  ))}
                </Tabs>
              </Box>
              <TableContainer>
                <Table>
                  <TableHead>
                    <TableRow>
                      <TableCell>Claim #</TableCell>
                      <TableCell>Patient ID</TableCell>
                      <TableCell>Insurance Provider</TableCell>
                      <TableCell>Amount</TableCell>
                      <TableCell>Status</TableCell>
                      <TableCell>Submitted</TableCell>
                      <TableCell>Actions</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {filteredClaims.map((claim) => (
                      <TableRow key={claim.claimId}>
                        <TableCell>{claim.claimNumber}</TableCell>
                        <TableCell>{claim.patientId}</TableCell>
                        <TableCell>{claim.insuranceProvider}</TableCell>
                        <TableCell>${claim.claimAmount.toLocaleString()}</TableCell>
                        <TableCell>
                          <Chip label={claim.status} color={getStatusColor(claim.status)} size="small" />
                        </TableCell>
                        <TableCell>{new Date(claim.submittedAt).toLocaleDateString()}</TableCell>
                        <TableCell>
                          <Button
                            size="small"
                            variant="outlined"
                            onClick={() => openStatusDialog(claim)}
                          >
                            Update Status
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Create Claim Dialog */}
      <Dialog open={createDialogOpen} onClose={() => setCreateDialogOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>Create Insurance Claim</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            <TextField
              fullWidth
              label="Patient ID"
              value={patientId}
              onChange={(e) => setPatientId(e.target.value)}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth
              label="Invoice ID"
              value={invoiceId}
              onChange={(e) => setInvoiceId(e.target.value)}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth
              label="Insurance Provider"
              value={insuranceProvider}
              onChange={(e) => setInsuranceProvider(e.target.value)}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth
              label="Policy Number"
              value={policyNumber}
              onChange={(e) => setPolicyNumber(e.target.value)}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth
              label="Claim Amount"
              type="number"
              value={claimAmount}
              onChange={(e) => setClaimAmount(parseFloat(e.target.value) || 0)}
              sx={{ mb: 2 }}
            />
            <Typography variant="subtitle1" gutterBottom>
              Treatment Codes
            </Typography>
            {treatmentCodes.map((code, index) => (
              <Box key={index} sx={{ display: 'flex', gap: 1, mb: 2 }}>
                <TextField
                  fullWidth
                  label={`Treatment Code ${index + 1}`}
                  value={code}
                  onChange={(e) => updateTreatmentCode(index, e.target.value)}
                />
                <IconButton onClick={() => removeTreatmentCodeRow(index)} disabled={treatmentCodes.length === 1}>
                  <DeleteIcon />
                </IconButton>
              </Box>
            ))}
            <Button onClick={addTreatmentCodeRow} startIcon={<AddIcon />}>
              Add Treatment Code
            </Button>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreateDialogOpen(false)}>Cancel</Button>
          <Button onClick={handleCreateClaim} variant="contained">
            Create Claim
          </Button>
        </DialogActions>
      </Dialog>

      {/* Update Status Dialog */}
      <Dialog open={statusDialogOpen} onClose={() => setStatusDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Update Claim Status</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            {selectedClaim && (
              <Typography variant="body2" sx={{ mb: 2 }}>
                Claim: {selectedClaim.claimNumber} - ${selectedClaim.claimAmount.toLocaleString()}
              </Typography>
            )}
            <TextField
              fullWidth
              select
              label="New Status"
              value={newStatus}
              onChange={(e) => setNewStatus(e.target.value)}
            >
              <MenuItem value="Submitted">Submitted</MenuItem>
              <MenuItem value="Under_Review">Under Review</MenuItem>
              <MenuItem value="Approved">Approved</MenuItem>
              <MenuItem value="Rejected">Rejected</MenuItem>
            </TextField>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setStatusDialogOpen(false)}>Cancel</Button>
          <Button onClick={handleUpdateStatus} variant="contained">
            Update Status
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
};

export default InsuranceClaimsPage;
