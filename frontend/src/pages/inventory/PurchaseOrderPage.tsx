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
  Chip,
  IconButton,
  MenuItem,
  Paper,
  Tabs,
  Tab,
} from '@mui/material';
import {
  Add as AddIcon,
  Delete as DeleteIcon,
  Edit as EditIcon,
  TrendingUp as TrendingUpIcon,
} from '@mui/icons-material';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import {
  inventoryApi,
  PurchaseOrder,
  DemandForecast,
  CreatePurchaseOrderRequest,
  UpdatePOStatusRequest,
} from '@/api/inventory';

interface TabPanelProps {
  children?: React.ReactNode;
  index: number;
  value: number;
}

const TabPanel: React.FC<TabPanelProps> = ({ children, value, index }) => (
  <div hidden={value !== index}>
    {value === index && <Box sx={{ pt: 3 }}>{children}</Box>}
  </div>
);

interface POItem {
  itemId: string;
  itemName: string;
  quantity: number;
  unitPrice: number;
}

const PurchaseOrderPage: React.FC = () => {
  const [purchaseOrders, setPurchaseOrders] = useState<PurchaseOrder[]>([]);
  const [demandForecasts, setDemandForecasts] = useState<DemandForecast[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tabValue, setTabValue] = useState(0);

  // Dialogs
  const [createPODialogOpen, setCreatePODialogOpen] = useState(false);
  const [updateStatusDialogOpen, setUpdateStatusDialogOpen] = useState(false);
  const [selectedPO, setSelectedPO] = useState<PurchaseOrder | null>(null);

  // Create PO form
  const [supplierId, setSupplierId] = useState('');
  const [supplierName, setSupplierName] = useState('');
  const [poItems, setPOItems] = useState<POItem[]>([
    { itemId: '', itemName: '', quantity: 0, unitPrice: 0 },
  ]);
  const [expectedDeliveryDate, setExpectedDeliveryDate] = useState('');

  // Update status form
  const [newStatus, setNewStatus] = useState('');
  const [actualDeliveryDate, setActualDeliveryDate] = useState('');

  const fetchPurchaseOrders = useCallback(async () => {
    try {
      setError(null);
      const data = await inventoryApi.getPurchaseOrders();
      // Sort by expected delivery date
      const sorted = data.sort(
        (a, b) =>
          new Date(a.expectedDeliveryDate).getTime() - new Date(b.expectedDeliveryDate).getTime()
      );
      setPurchaseOrders(sorted);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load purchase orders');
    }
  }, []);

  const fetchDemandForecasts = useCallback(async () => {
    try {
      const data = await inventoryApi.getDemandForecasts();
      setDemandForecasts(data);
    } catch (err) {
      console.error('Failed to load demand forecasts:', err);
    }
  }, []);

  useEffect(() => {
    const loadData = async () => {
      setLoading(true);
      await Promise.all([fetchPurchaseOrders(), fetchDemandForecasts()]);
      setLoading(false);
    };
    loadData();
  }, [fetchPurchaseOrders, fetchDemandForecasts]);

  const handleCreatePO = async () => {
    try {
      const poData: CreatePurchaseOrderRequest = {
        supplierId,
        supplierName,
        items: poItems.filter((item) => item.itemId && item.quantity > 0),
        expectedDeliveryDate,
      };
      await inventoryApi.createPurchaseOrder(poData);
      setCreatePODialogOpen(false);
      resetCreatePOForm();
      await fetchPurchaseOrders();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create purchase order');
    }
  };

  const handleUpdateStatus = async () => {
    if (!selectedPO) return;

    try {
      const statusData: UpdatePOStatusRequest = {
        status: newStatus,
        actualDeliveryDate: actualDeliveryDate || undefined,
      };
      await inventoryApi.updatePOStatus(selectedPO.poId, statusData);
      setUpdateStatusDialogOpen(false);
      resetUpdateStatusForm();
      await fetchPurchaseOrders();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update PO status');
    }
  };

  const resetCreatePOForm = () => {
    setSupplierId('');
    setSupplierName('');
    setPOItems([{ itemId: '', itemName: '', quantity: 0, unitPrice: 0 }]);
    setExpectedDeliveryDate('');
  };

  const resetUpdateStatusForm = () => {
    setSelectedPO(null);
    setNewStatus('');
    setActualDeliveryDate('');
  };

  const addPOItemRow = () => {
    setPOItems([...poItems, { itemId: '', itemName: '', quantity: 0, unitPrice: 0 }]);
  };

  const removePOItemRow = (index: number) => {
    setPOItems(poItems.filter((_, i) => i !== index));
  };

  const updatePOItem = (index: number, field: keyof POItem, value: string | number) => {
    const updated = [...poItems];
    updated[index] = { ...updated[index], [field]: value };
    setPOItems(updated);
  };

  const openUpdateStatusDialog = (po: PurchaseOrder) => {
    setSelectedPO(po);
    setNewStatus(po.status);
    setUpdateStatusDialogOpen(true);
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'Created':
        return 'default';
      case 'Sent':
        return 'info';
      case 'Received':
        return 'success';
      case 'Cancelled':
        return 'error';
      default:
        return 'default';
    }
  };

  const calculateTotal = () => {
    return poItems.reduce((sum, item) => sum + item.quantity * item.unitPrice, 0);
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '400px' }}>
        <CircularProgress />
      </Box>
    );
  }

  const pendingPOs = purchaseOrders.filter((po) => po.status !== 'Received' && po.status !== 'Cancelled');

  // Prepare chart data for demand forecasts
  const forecastChartData = demandForecasts.slice(0, 10).map((forecast) => ({
    name: forecast.itemName.length > 15 ? forecast.itemName.substring(0, 15) + '...' : forecast.itemName,
    predicted: forecast.predictedDemand,
    current: forecast.currentStock,
    recommended: forecast.recommendedReorderQuantity,
  }));

  return (
    <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h4" component="h1">
          Purchase Order Management
        </Typography>
        <Button
          variant="contained"
          startIcon={<AddIcon />}
          onClick={() => setCreatePODialogOpen(true)}
        >
          Create Purchase Order
        </Button>
      </Box>

      {error && (
        <Alert severity="error" onClose={() => setError(null)} sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      {/* Tabs */}
      <Box sx={{ borderBottom: 1, borderColor: 'divider', mb: 2 }}>
        <Tabs value={tabValue} onChange={(_, newValue) => setTabValue(newValue)}>
          <Tab label={`Pending Orders (${pendingPOs.length})`} />
          <Tab label="All Orders" />
          <Tab label="Demand Forecasts" />
        </Tabs>
      </Box>

      {/* Pending Orders Tab */}
      <TabPanel value={tabValue} index={0}>
        <Card>
          <CardContent>
            <Typography variant="h6" gutterBottom>
              Pending Purchase Orders
            </Typography>
            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell>PO Number</TableCell>
                    <TableCell>Supplier</TableCell>
                    <TableCell>Items</TableCell>
                    <TableCell>Total Amount</TableCell>
                    <TableCell>Expected Delivery</TableCell>
                    <TableCell>Status</TableCell>
                    <TableCell>Actions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {pendingPOs.map((po) => (
                    <TableRow key={po.poId}>
                      <TableCell>{po.poNumber}</TableCell>
                      <TableCell>{po.supplierName}</TableCell>
                      <TableCell>{po.items.length} items</TableCell>
                      <TableCell>${po.totalAmount.toLocaleString()}</TableCell>
                      <TableCell>{new Date(po.expectedDeliveryDate).toLocaleDateString()}</TableCell>
                      <TableCell>
                        <Chip label={po.status} color={getStatusColor(po.status)} size="small" />
                      </TableCell>
                      <TableCell>
                        <IconButton
                          size="small"
                          onClick={() => openUpdateStatusDialog(po)}
                          title="Update Status"
                          data-testid={`update-status-${po.poId}`}
                        >
                          <EditIcon />
                        </IconButton>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </CardContent>
        </Card>
      </TabPanel>

      {/* All Orders Tab */}
      <TabPanel value={tabValue} index={1}>
        <Card>
          <CardContent>
            <Typography variant="h6" gutterBottom>
              All Purchase Orders
            </Typography>
            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell>PO Number</TableCell>
                    <TableCell>Supplier</TableCell>
                    <TableCell>Items</TableCell>
                    <TableCell>Total Amount</TableCell>
                    <TableCell>Expected Delivery</TableCell>
                    <TableCell>Actual Delivery</TableCell>
                    <TableCell>Status</TableCell>
                    <TableCell>Actions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {purchaseOrders.map((po) => (
                    <TableRow key={po.poId}>
                      <TableCell>{po.poNumber}</TableCell>
                      <TableCell>{po.supplierName}</TableCell>
                      <TableCell>{po.items.length} items</TableCell>
                      <TableCell>${po.totalAmount.toLocaleString()}</TableCell>
                      <TableCell>{new Date(po.expectedDeliveryDate).toLocaleDateString()}</TableCell>
                      <TableCell>
                        {po.actualDeliveryDate
                          ? new Date(po.actualDeliveryDate).toLocaleDateString()
                          : '-'}
                      </TableCell>
                      <TableCell>
                        <Chip label={po.status} color={getStatusColor(po.status)} size="small" />
                      </TableCell>
                      <TableCell>
                        <IconButton
                          size="small"
                          onClick={() => openUpdateStatusDialog(po)}
                          title="Update Status"
                          disabled={po.status === 'Received' || po.status === 'Cancelled'}
                          data-testid={`update-status-all-${po.poId}`}
                        >
                          <EditIcon />
                        </IconButton>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </CardContent>
        </Card>
      </TabPanel>

      {/* Demand Forecasts Tab */}
      <TabPanel value={tabValue} index={2}>
        <Grid container spacing={3}>
          <Grid item xs={12}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
                  <TrendingUpIcon color="primary" />
                  <Typography variant="h6">AI-Powered Demand Forecasts</Typography>
                </Box>
                <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
                  30-day demand predictions with AI-recommended reorder quantities
                </Typography>
                <ResponsiveContainer width="100%" height={400}>
                  <BarChart data={forecastChartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" />
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="current" fill="#8884d8" name="Current Stock" />
                    <Bar dataKey="predicted" fill="#82ca9d" name="Predicted Demand" />
                    <Bar dataKey="recommended" fill="#ffc658" name="Recommended Reorder" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </Grid>

          <Grid item xs={12}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Detailed Forecast Data
                </Typography>
                <TableContainer>
                  <Table>
                    <TableHead>
                      <TableRow>
                        <TableCell>Item Name</TableCell>
                        <TableCell>Current Stock</TableCell>
                        <TableCell>Predicted Demand (30d)</TableCell>
                        <TableCell>Confidence Interval</TableCell>
                        <TableCell>AI Recommended Reorder</TableCell>
                        <TableCell>Generated</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {demandForecasts.map((forecast) => (
                        <TableRow key={forecast.itemId}>
                          <TableCell>{forecast.itemName}</TableCell>
                          <TableCell>{forecast.currentStock}</TableCell>
                          <TableCell>
                            <Typography fontWeight="bold">{forecast.predictedDemand}</Typography>
                          </TableCell>
                          <TableCell>
                            <Typography variant="body2" color="text.secondary">
                              {forecast.confidenceIntervalLower} - {forecast.confidenceIntervalUpper}
                            </Typography>
                          </TableCell>
                          <TableCell>
                            <Chip
                              label={`${forecast.recommendedReorderQuantity} units`}
                              color="primary"
                              size="small"
                            />
                          </TableCell>
                          <TableCell>
                            {new Date(forecast.generatedAt).toLocaleDateString()}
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
      </TabPanel>

      {/* Create PO Dialog */}
      <Dialog open={createPODialogOpen} onClose={() => setCreatePODialogOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>Create Purchase Order</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            <Grid container spacing={2}>
              <Grid item xs={6}>
                <TextField
                  fullWidth
                  label="Supplier ID"
                  value={supplierId}
                  onChange={(e) => setSupplierId(e.target.value)}
                />
              </Grid>
              <Grid item xs={6}>
                <TextField
                  fullWidth
                  label="Supplier Name"
                  value={supplierName}
                  onChange={(e) => setSupplierName(e.target.value)}
                />
              </Grid>
            </Grid>

            <Typography variant="subtitle1" sx={{ mt: 3, mb: 1 }}>
              Items
            </Typography>
            {poItems.map((item, index) => (
              <Box key={index} sx={{ display: 'flex', gap: 1, mb: 2 }}>
                <TextField
                  label="Item ID"
                  value={item.itemId}
                  onChange={(e) => updatePOItem(index, 'itemId', e.target.value)}
                  sx={{ flex: 1 }}
                />
                <TextField
                  label="Item Name"
                  value={item.itemName}
                  onChange={(e) => updatePOItem(index, 'itemName', e.target.value)}
                  sx={{ flex: 2 }}
                />
                <TextField
                  label="Quantity"
                  type="number"
                  value={item.quantity}
                  onChange={(e) => updatePOItem(index, 'quantity', parseInt(e.target.value) || 0)}
                  sx={{ flex: 1 }}
                />
                <TextField
                  label="Unit Price"
                  type="number"
                  value={item.unitPrice}
                  onChange={(e) => updatePOItem(index, 'unitPrice', parseFloat(e.target.value) || 0)}
                  sx={{ flex: 1 }}
                />
                <IconButton onClick={() => removePOItemRow(index)} disabled={poItems.length === 1}>
                  <DeleteIcon />
                </IconButton>
              </Box>
            ))}
            <Button onClick={addPOItemRow} startIcon={<AddIcon />} sx={{ mb: 2 }}>
              Add Item
            </Button>

            <TextField
              fullWidth
              label="Expected Delivery Date"
              type="date"
              value={expectedDeliveryDate}
              onChange={(e) => setExpectedDeliveryDate(e.target.value)}
              InputLabelProps={{ shrink: true }}
              sx={{ mb: 2 }}
            />

            <Paper sx={{ p: 2, backgroundColor: 'grey.100' }}>
              <Typography variant="h6">
                Total Amount: ${calculateTotal().toLocaleString()}
              </Typography>
            </Paper>
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setCreatePODialogOpen(false)}>Cancel</Button>
          <Button onClick={handleCreatePO} variant="contained">
            Create PO
          </Button>
        </DialogActions>
      </Dialog>

      {/* Update Status Dialog */}
      <Dialog open={updateStatusDialogOpen} onClose={() => setUpdateStatusDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Update Purchase Order Status</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            {selectedPO && (
              <Typography variant="body2" sx={{ mb: 2 }}>
                PO: {selectedPO.poNumber} - {selectedPO.supplierName}
              </Typography>
            )}
            <TextField
              fullWidth
              select
              label="Status"
              value={newStatus}
              onChange={(e) => setNewStatus(e.target.value)}
              sx={{ mb: 2 }}
            >
              <MenuItem value="Created">Created</MenuItem>
              <MenuItem value="Sent">Sent</MenuItem>
              <MenuItem value="Received">Received</MenuItem>
              <MenuItem value="Cancelled">Cancelled</MenuItem>
            </TextField>
            {newStatus === 'Received' && (
              <TextField
                fullWidth
                label="Actual Delivery Date"
                type="date"
                value={actualDeliveryDate}
                onChange={(e) => setActualDeliveryDate(e.target.value)}
                InputLabelProps={{ shrink: true }}
              />
            )}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setUpdateStatusDialogOpen(false)}>Cancel</Button>
          <Button onClick={handleUpdateStatus} variant="contained">
            Update Status
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
};

export default PurchaseOrderPage;
