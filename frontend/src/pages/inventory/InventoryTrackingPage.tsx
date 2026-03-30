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
  Tabs,
  Tab,
} from '@mui/material';
import {
  Add as AddIcon,
  Remove as RemoveIcon,
  History as HistoryIcon,
  Search as SearchIcon,
} from '@mui/icons-material';
import {
  inventoryApi,
  InventoryItem,
  AddStockRequest,
  ConsumeStockRequest,
  StockTransaction,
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

const InventoryTrackingPage: React.FC = () => {
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [filteredItems, setFilteredItems] = useState<InventoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tabValue, setTabValue] = useState(0);
  
  // Dialogs
  const [addStockDialogOpen, setAddStockDialogOpen] = useState(false);
  const [consumeStockDialogOpen, setConsumeStockDialogOpen] = useState(false);
  const [historyDialogOpen, setHistoryDialogOpen] = useState(false);
  const [selectedItem, setSelectedItem] = useState<InventoryItem | null>(null);
  const [stockHistory, setStockHistory] = useState<StockTransaction[]>([]);

  // Search and filter
  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('All');

  // Add stock form
  const [addQuantity, setAddQuantity] = useState(0);
  const [batchNumber, setBatchNumber] = useState('');
  const [expiryDate, setExpiryDate] = useState('');
  const [supplier, setSupplier] = useState('');

  // Consume stock form
  const [consumeQuantity, setConsumeQuantity] = useState(0);
  const [department, setDepartment] = useState('');
  const [notes, setNotes] = useState('');

  const fetchItems = useCallback(async () => {
    try {
      setError(null);
      const data = await inventoryApi.getItems();
      setItems(data);
      setFilteredItems(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load inventory items');
    }
  }, []);

  useEffect(() => {
    const loadData = async () => {
      setLoading(true);
      await fetchItems();
      setLoading(false);
    };
    loadData();
  }, [fetchItems]);

  useEffect(() => {
    let filtered = items;

    // Apply search filter
    if (searchQuery) {
      filtered = filtered.filter(
        (item) =>
          item.itemName.toLowerCase().includes(searchQuery.toLowerCase()) ||
          item.itemId.toLowerCase().includes(searchQuery.toLowerCase())
      );
    }

    // Apply category filter
    if (categoryFilter !== 'All') {
      filtered = filtered.filter((item) => item.category === categoryFilter);
    }

    setFilteredItems(filtered);
  }, [searchQuery, categoryFilter, items]);

  const handleAddStock = async () => {
    if (!selectedItem) return;

    try {
      const stockData: AddStockRequest = {
        itemId: selectedItem.itemId,
        quantity: addQuantity,
        batchNumber,
        expiryDate: expiryDate || undefined,
        supplier,
      };
      await inventoryApi.addStock(stockData);
      setAddStockDialogOpen(false);
      resetAddStockForm();
      await fetchItems();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add stock');
    }
  };

  const handleConsumeStock = async () => {
    if (!selectedItem) return;

    try {
      const consumeData: ConsumeStockRequest = {
        itemId: selectedItem.itemId,
        quantity: consumeQuantity,
        department,
        notes: notes || undefined,
      };
      await inventoryApi.consumeStock(consumeData);
      setConsumeStockDialogOpen(false);
      resetConsumeStockForm();
      await fetchItems();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to consume stock');
    }
  };

  const handleViewHistory = async (item: InventoryItem) => {
    try {
      setSelectedItem(item);
      const history = await inventoryApi.getStockHistory(item.itemId);
      setStockHistory(history);
      setHistoryDialogOpen(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load stock history');
    }
  };

  const resetAddStockForm = () => {
    setSelectedItem(null);
    setAddQuantity(0);
    setBatchNumber('');
    setExpiryDate('');
    setSupplier('');
  };

  const resetConsumeStockForm = () => {
    setSelectedItem(null);
    setConsumeQuantity(0);
    setDepartment('');
    setNotes('');
  };

  const openAddStockDialog = (item: InventoryItem) => {
    setSelectedItem(item);
    setSupplier(item.supplier);
    setAddStockDialogOpen(true);
  };

  const openConsumeStockDialog = (item: InventoryItem) => {
    setSelectedItem(item);
    setConsumeStockDialogOpen(true);
  };

  const getStockStatusColor = (item: InventoryItem) => {
    if (item.currentQuantity === 0) return 'error';
    if (item.currentQuantity <= item.reorderLevel) return 'warning';
    return 'success';
  };

  const getStockStatusLabel = (item: InventoryItem) => {
    if (item.currentQuantity === 0) return 'Out of Stock';
    if (item.currentQuantity <= item.reorderLevel) return 'Low Stock';
    return 'In Stock';
  };

  const categories = ['All', ...Array.from(new Set(items.map((item) => item.category)))];

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '400px' }}>
        <CircularProgress />
      </Box>
    );
  }

  const lowStockItems = items.filter((item) => item.currentQuantity <= item.reorderLevel);
  const allItems = filteredItems;

  return (
    <Container maxWidth="xl" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          Inventory Tracking
        </Typography>
      </Box>

      {error && (
        <Alert severity="error" onClose={() => setError(null)} sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      {/* Search and Filter */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <Grid container spacing={2} alignItems="center">
            <Grid item xs={12} md={6}>
              <TextField
                fullWidth
                placeholder="Search by item name or ID..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                InputProps={{
                  startAdornment: <SearchIcon sx={{ mr: 1, color: 'text.secondary' }} />,
                }}
              />
            </Grid>
            <Grid item xs={12} md={3}>
              <TextField
                fullWidth
                select
                label="Category"
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
              >
                {categories.map((cat) => (
                  <MenuItem key={cat} value={cat}>
                    {cat}
                  </MenuItem>
                ))}
              </TextField>
            </Grid>
            <Grid item xs={12} md={3}>
              <Typography variant="body2" color="text.secondary">
                Total Items: {filteredItems.length} | Low Stock: {lowStockItems.length}
              </Typography>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      {/* Tabs */}
      <Box sx={{ borderBottom: 1, borderColor: 'divider', mb: 2 }}>
        <Tabs value={tabValue} onChange={(_, newValue) => setTabValue(newValue)}>
          <Tab label="All Items" />
          <Tab label={`Low Stock (${lowStockItems.length})`} />
        </Tabs>
      </Box>

      {/* All Items Tab */}
      <TabPanel value={tabValue} index={0}>
        <Card>
          <CardContent>
            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell>Item Name</TableCell>
                    <TableCell>Category</TableCell>
                    <TableCell>Current Stock</TableCell>
                    <TableCell>Reorder Level</TableCell>
                    <TableCell>Unit Price</TableCell>
                    <TableCell>Status</TableCell>
                    <TableCell>Actions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {allItems.map((item) => (
                    <TableRow key={item.itemId}>
                      <TableCell>{item.itemName}</TableCell>
                      <TableCell>{item.category}</TableCell>
                      <TableCell>
                        {item.currentQuantity} {item.unit}
                      </TableCell>
                      <TableCell>
                        {item.reorderLevel} {item.unit}
                      </TableCell>
                      <TableCell>${item.unitPrice.toFixed(2)}</TableCell>
                      <TableCell>
                        <Chip
                          label={getStockStatusLabel(item)}
                          color={getStockStatusColor(item)}
                          size="small"
                        />
                      </TableCell>
                      <TableCell>
                        <IconButton
                          size="small"
                          onClick={() => openAddStockDialog(item)}
                          title="Add Stock"
                          color="primary"
                          data-testid={`add-stock-${item.itemId}`}
                        >
                          <AddIcon />
                        </IconButton>
                        <IconButton
                          size="small"
                          onClick={() => openConsumeStockDialog(item)}
                          title="Consume Stock"
                          color="secondary"
                          data-testid={`consume-stock-${item.itemId}`}
                        >
                          <RemoveIcon />
                        </IconButton>
                        <IconButton
                          size="small"
                          onClick={() => handleViewHistory(item)}
                          title="View History"
                          data-testid={`view-history-${item.itemId}`}
                        >
                          <HistoryIcon />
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

      {/* Low Stock Tab */}
      <TabPanel value={tabValue} index={1}>
        <Card>
          <CardContent>
            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell>Item Name</TableCell>
                    <TableCell>Category</TableCell>
                    <TableCell>Current Stock</TableCell>
                    <TableCell>Reorder Level</TableCell>
                    <TableCell>Shortage</TableCell>
                    <TableCell>Actions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {lowStockItems.map((item) => (
                    <TableRow key={item.itemId}>
                      <TableCell>{item.itemName}</TableCell>
                      <TableCell>{item.category}</TableCell>
                      <TableCell>
                        {item.currentQuantity} {item.unit}
                      </TableCell>
                      <TableCell>
                        {item.reorderLevel} {item.unit}
                      </TableCell>
                      <TableCell>
                        <Typography color="error">
                          {item.reorderLevel - item.currentQuantity} {item.unit}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        <IconButton
                          size="small"
                          onClick={() => openAddStockDialog(item)}
                          title="Add Stock"
                          color="primary"
                          data-testid={`add-stock-low-${item.itemId}`}
                        >
                          <AddIcon />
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

      {/* Add Stock Dialog */}
      <Dialog open={addStockDialogOpen} onClose={() => setAddStockDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Add Stock</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            {selectedItem && (
              <Typography variant="body2" sx={{ mb: 2 }}>
                Item: {selectedItem.itemName} (Current: {selectedItem.currentQuantity} {selectedItem.unit})
              </Typography>
            )}
            <TextField
              fullWidth
              label="Quantity"
              type="number"
              value={addQuantity}
              onChange={(e) => setAddQuantity(parseInt(e.target.value) || 0)}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth
              label="Batch Number"
              value={batchNumber}
              onChange={(e) => setBatchNumber(e.target.value)}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth
              label="Expiry Date (Optional)"
              type="date"
              value={expiryDate}
              onChange={(e) => setExpiryDate(e.target.value)}
              InputLabelProps={{ shrink: true }}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth
              label="Supplier"
              value={supplier}
              onChange={(e) => setSupplier(e.target.value)}
            />
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setAddStockDialogOpen(false)}>Cancel</Button>
          <Button onClick={handleAddStock} variant="contained">
            Add Stock
          </Button>
        </DialogActions>
      </Dialog>

      {/* Consume Stock Dialog */}
      <Dialog open={consumeStockDialogOpen} onClose={() => setConsumeStockDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Consume Stock</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            {selectedItem && (
              <Typography variant="body2" sx={{ mb: 2 }}>
                Item: {selectedItem.itemName} (Available: {selectedItem.currentQuantity} {selectedItem.unit})
              </Typography>
            )}
            <TextField
              fullWidth
              label="Quantity"
              type="number"
              value={consumeQuantity}
              onChange={(e) => setConsumeQuantity(parseInt(e.target.value) || 0)}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth
              select
              label="Department"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              sx={{ mb: 2 }}
            >
              <MenuItem value="Emergency">Emergency</MenuItem>
              <MenuItem value="ICU">ICU</MenuItem>
              <MenuItem value="Surgery">Surgery</MenuItem>
              <MenuItem value="Pediatrics">Pediatrics</MenuItem>
              <MenuItem value="Pharmacy">Pharmacy</MenuItem>
              <MenuItem value="General Ward">General Ward</MenuItem>
            </TextField>
            <TextField
              fullWidth
              label="Notes (Optional)"
              multiline
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setConsumeStockDialogOpen(false)}>Cancel</Button>
          <Button onClick={handleConsumeStock} variant="contained">
            Consume Stock
          </Button>
        </DialogActions>
      </Dialog>

      {/* Stock History Dialog */}
      <Dialog open={historyDialogOpen} onClose={() => setHistoryDialogOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>Stock Movement History</DialogTitle>
        <DialogContent>
          {selectedItem && (
            <Typography variant="body2" sx={{ mb: 2 }}>
              Item: {selectedItem.itemName}
            </Typography>
          )}
          <TableContainer>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Date</TableCell>
                  <TableCell>Type</TableCell>
                  <TableCell>Quantity</TableCell>
                  <TableCell>Department</TableCell>
                  <TableCell>Notes</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {stockHistory.map((transaction) => (
                  <TableRow key={transaction.transactionId}>
                    <TableCell>{new Date(transaction.timestamp).toLocaleString()}</TableCell>
                    <TableCell>
                      <Chip
                        label={transaction.transactionType}
                        color={transaction.transactionType === 'Addition' ? 'success' : 'warning'}
                        size="small"
                      />
                    </TableCell>
                    <TableCell>{transaction.quantity}</TableCell>
                    <TableCell>{transaction.department || '-'}</TableCell>
                    <TableCell>{transaction.notes || '-'}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setHistoryDialogOpen(false)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
};

export default InventoryTrackingPage;
