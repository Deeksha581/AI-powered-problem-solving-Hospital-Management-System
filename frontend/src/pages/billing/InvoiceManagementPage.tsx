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
  IconButton,
  MenuItem,
} from '@mui/material';
import {
  Add as AddIcon,
  Payment as PaymentIcon,
  Download as DownloadIcon,
  Delete as DeleteIcon,
} from '@mui/icons-material';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { billingApi, Invoice, GenerateInvoiceRequest, RecordPaymentRequest, RevenueData } from '@/api/billing';

interface ServiceItem {
  serviceName: string;
  quantity: number;
  unitPrice: number;
}

const InvoiceManagementPage: React.FC = () => {
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [revenueData, setRevenueData] = useState<RevenueData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [generateDialogOpen, setGenerateDialogOpen] = useState(false);
  const [paymentDialogOpen, setPaymentDialogOpen] = useState(false);
  const [selectedInvoice, setSelectedInvoice] = useState<Invoice | null>(null);

  // Generate invoice form state
  const [patientId, setPatientId] = useState('');
  const [services, setServices] = useState<ServiceItem[]>([
    { serviceName: '', quantity: 1, unitPrice: 0 },
  ]);
  const [discount, setDiscount] = useState(0);

  // Payment form state
  const [paymentAmount, setPaymentAmount] = useState(0);
  const [paymentMethod, setPaymentMethod] = useState('Cash');
  const [transactionId, setTransactionId] = useState('');

  // Date range for revenue
  const [startDate, setStartDate] = useState(() => {
    const date = new Date();
    date.setDate(date.getDate() - 30);
    return date.toISOString().split('T')[0];
  });
  const [endDate, setEndDate] = useState(() => new Date().toISOString().split('T')[0]);

  const fetchInvoices = useCallback(async () => {
    try {
      setError(null);
      const data = await billingApi.getInvoices();
      // Sort by due date
      const sorted = data.sort((a, b) => new Date(a.dueDate).getTime() - new Date(b.dueDate).getTime());
      setInvoices(sorted);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load invoices');
    }
  }, []);

  const fetchRevenue = useCallback(async () => {
    try {
      const data = await billingApi.getRevenue(startDate, endDate);
      setRevenueData(data);
    } catch (err) {
      console.error('Failed to load revenue data:', err);
    }
  }, [startDate, endDate]);

  useEffect(() => {
    const loadData = async () => {
      setLoading(true);
      await Promise.all([fetchInvoices(), fetchRevenue()]);
      setLoading(false);
    };
    loadData();
  }, [fetchInvoices, fetchRevenue]);

  const handleGenerateInvoice = async () => {
    try {
      const invoiceData: GenerateInvoiceRequest = {
        patientId,
        services: services.filter(s => s.serviceName && s.quantity > 0 && s.unitPrice > 0),
        discount: discount > 0 ? discount : undefined,
      };
      await billingApi.generateInvoice(invoiceData);
      setGenerateDialogOpen(false);
      resetGenerateForm();
      await fetchInvoices();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate invoice');
    }
  };

  const handleRecordPayment = async () => {
    if (!selectedInvoice) return;

    try {
      const paymentData: RecordPaymentRequest = {
        invoiceId: selectedInvoice.invoiceId,
        amount: paymentAmount,
        paymentMethod,
        transactionId: transactionId || undefined,
      };
      await billingApi.recordPayment(paymentData);
      setPaymentDialogOpen(false);
      resetPaymentForm();
      await fetchInvoices();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to record payment');
    }
  };

  const resetGenerateForm = () => {
    setPatientId('');
    setServices([{ serviceName: '', quantity: 1, unitPrice: 0 }]);
    setDiscount(0);
  };

  const resetPaymentForm = () => {
    setSelectedInvoice(null);
    setPaymentAmount(0);
    setPaymentMethod('Cash');
    setTransactionId('');
  };

  const addServiceRow = () => {
    setServices([...services, { serviceName: '', quantity: 1, unitPrice: 0 }]);
  };

  const removeServiceRow = (index: number) => {
    setServices(services.filter((_, i) => i !== index));
  };

  const updateService = (index: number, field: keyof ServiceItem, value: string | number) => {
    const updated = [...services];
    updated[index] = { ...updated[index], [field]: value };
    setServices(updated);
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'Paid':
        return 'success';
      case 'Pending':
        return 'warning';
      case 'Overdue':
        return 'error';
      default:
        return 'default';
    }
  };

  const handleDownloadInvoice = (invoice: Invoice) => {
    // In a real implementation, this would download the PDF from S3
    console.log('Download invoice:', invoice.invoiceNumber);
  };

  const openPaymentDialog = (invoice: Invoice) => {
    setSelectedInvoice(invoice);
    setPaymentAmount(invoice.totalAmount);
    setPaymentDialogOpen(true);
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '400px' }}>
        <CircularProgress />
      </Box>
    );
  }

  const outstandingInvoices = invoices.filter(inv => inv.status !== 'Paid');

  return (
    <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h4" component="h1">
          Invoice Management
        </Typography>
        <Button
          variant="contained"
          startIcon={<AddIcon />}
          onClick={() => setGenerateDialogOpen(true)}
        >
          Generate Invoice
        </Button>
      </Box>

      {error && (
        <Alert severity="error" onClose={() => setError(null)} sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      <Grid container spacing={3}>
        {/* Revenue Chart */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Box sx={{ mb: 2, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <Typography variant="h6">Revenue Overview</Typography>
                <Box sx={{ display: 'flex', gap: 2 }}>
                  <TextField
                    label="Start Date"
                    type="date"
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    InputLabelProps={{ shrink: true }}
                    size="small"
                  />
                  <TextField
                    label="End Date"
                    type="date"
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    InputLabelProps={{ shrink: true }}
                    size="small"
                  />
                  <Button variant="outlined" onClick={fetchRevenue}>
                    Update
                  </Button>
                </Box>
              </Box>
              {revenueData && (
                <>
                  <Typography variant="h4" sx={{ mb: 2 }}>
                    ${revenueData.totalRevenue.toLocaleString()}
                  </Typography>
                  <ResponsiveContainer width="100%" height={300}>
                    <LineChart data={revenueData.revenueByDay}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="date" />
                      <YAxis />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="amount" stroke="#8884d8" name="Revenue" />
                    </LineChart>
                  </ResponsiveContainer>
                </>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Outstanding Invoices */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                Outstanding Invoices ({outstandingInvoices.length})
              </Typography>
              <TableContainer>
                <Table>
                  <TableHead>
                    <TableRow>
                      <TableCell>Invoice #</TableCell>
                      <TableCell>Patient ID</TableCell>
                      <TableCell>Amount</TableCell>
                      <TableCell>Due Date</TableCell>
                      <TableCell>Status</TableCell>
                      <TableCell>Actions</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {outstandingInvoices.map((invoice) => (
                      <TableRow key={invoice.invoiceId}>
                        <TableCell>{invoice.invoiceNumber}</TableCell>
                        <TableCell>{invoice.patientId}</TableCell>
                        <TableCell>${invoice.totalAmount.toLocaleString()}</TableCell>
                        <TableCell>{new Date(invoice.dueDate).toLocaleDateString()}</TableCell>
                        <TableCell>
                          <Chip label={invoice.status} color={getStatusColor(invoice.status)} size="small" />
                        </TableCell>
                        <TableCell>
                          <IconButton
                            size="small"
                            onClick={() => openPaymentDialog(invoice)}
                            title="Record Payment"
                          >
                            <PaymentIcon />
                          </IconButton>
                          <IconButton
                            size="small"
                            onClick={() => handleDownloadInvoice(invoice)}
                            title="Download PDF"
                          >
                            <DownloadIcon />
                          </IconButton>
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

      {/* Generate Invoice Dialog */}
      <Dialog open={generateDialogOpen} onClose={() => setGenerateDialogOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>Generate Invoice</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            <TextField
              fullWidth
              label="Patient ID"
              value={patientId}
              onChange={(e) => setPatientId(e.target.value)}
              sx={{ mb: 2 }}
            />
            <Typography variant="subtitle1" gutterBottom>
              Services
            </Typography>
            {services.map((service, index) => (
              <Box key={index} sx={{ display: 'flex', gap: 1, mb: 2 }}>
                <TextField
                  label="Service Name"
                  value={service.serviceName}
                  onChange={(e) => updateService(index, 'serviceName', e.target.value)}
                  sx={{ flex: 2 }}
                />
                <TextField
                  label="Quantity"
                  type="number"
                  value={service.quantity}
                  onChange={(e) => updateService(index, 'quantity', parseInt(e.target.value) || 0)}
                  sx={{ flex: 1 }}
                />
                <TextField
                  label="Unit Price"
                  type="number"
                  value={service.unitPrice}
                  onChange={(e) => updateService(index, 'unitPrice', parseFloat(e.target.value) || 0)}
                  sx={{ flex: 1 }}
                />
                <IconButton onClick={() => removeServiceRow(index)} disabled={services.length === 1}>
                  <DeleteIcon />
                </IconButton>
              </Box>
            ))}
            <Button onClick={addServiceRow} startIcon={<AddIcon />} sx={{ mb: 2 }}>
              Add Service
            </Button>
            <TextField
              fullWidth
              label="Discount"
              type="number"
              value={discount}
              onChange={(e) => setDiscount(parseFloat(e.target.value) || 0)}
            />
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setGenerateDialogOpen(false)}>Cancel</Button>
          <Button onClick={handleGenerateInvoice} variant="contained">
            Generate
          </Button>
        </DialogActions>
      </Dialog>

      {/* Record Payment Dialog */}
      <Dialog open={paymentDialogOpen} onClose={() => setPaymentDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Record Payment</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            {selectedInvoice && (
              <Typography variant="body2" sx={{ mb: 2 }}>
                Invoice: {selectedInvoice.invoiceNumber} - ${selectedInvoice.totalAmount.toLocaleString()}
              </Typography>
            )}
            <TextField
              fullWidth
              label="Payment Amount"
              type="number"
              value={paymentAmount}
              onChange={(e) => setPaymentAmount(parseFloat(e.target.value) || 0)}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth
              select
              label="Payment Method"
              value={paymentMethod}
              onChange={(e) => setPaymentMethod(e.target.value)}
              sx={{ mb: 2 }}
            >
              <MenuItem value="Cash">Cash</MenuItem>
              <MenuItem value="Card">Card</MenuItem>
              <MenuItem value="Insurance">Insurance</MenuItem>
              <MenuItem value="Online">Online</MenuItem>
            </TextField>
            <TextField
              fullWidth
              label="Transaction ID (Optional)"
              value={transactionId}
              onChange={(e) => setTransactionId(e.target.value)}
            />
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setPaymentDialogOpen(false)}>Cancel</Button>
          <Button onClick={handleRecordPayment} variant="contained">
            Record Payment
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
};

export default InvoiceManagementPage;
