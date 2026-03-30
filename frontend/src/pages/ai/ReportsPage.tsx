import { useState, useEffect } from 'react';
import {
  Box,
  Container,
  Typography,
  Button,
  Paper,
  CircularProgress,
  Alert,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Chip,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  TextField,
  IconButton,
  Tooltip,
} from '@mui/material';
import {
  Download as DownloadIcon,
  Add as AddIcon,
  Refresh as RefreshIcon,
  Description as ReportIcon,
} from '@mui/icons-material';
import { aiApi, Report, GenerateReportRequest } from '@/api/ai';

const GenerateReportDialog: React.FC<{
  open: boolean;
  onClose: () => void;
  onGenerate: (request: GenerateReportRequest) => void;
}> = ({ open, onClose, onGenerate }) => {
  const [reportType, setReportType] = useState<'weekly' | 'monthly'>('weekly');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const handleGenerate = () => {
    const request: GenerateReportRequest = {
      reportType,
      ...(startDate && { startDate }),
      ...(endDate && { endDate }),
    };
    onGenerate(request);
    onClose();
    // Reset form
    setReportType('weekly');
    setStartDate('');
    setEndDate('');
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Generate New Report</DialogTitle>
      <DialogContent>
        <Box sx={{ pt: 2 }}>
          <FormControl fullWidth sx={{ mb: 3 }}>
            <InputLabel id="report-type-label">Report Type</InputLabel>
            <Select
              labelId="report-type-label"
              id="report-type-select"
              value={reportType}
              label="Report Type"
              onChange={(e) => setReportType(e.target.value as 'weekly' | 'monthly')}
            >
              <MenuItem value="weekly">Weekly Report</MenuItem>
              <MenuItem value="monthly">Monthly Report</MenuItem>
            </Select>
          </FormControl>

          <TextField
            fullWidth
            type="date"
            label="Start Date (Optional)"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            InputLabelProps={{ shrink: true }}
            sx={{ mb: 2 }}
          />

          <TextField
            fullWidth
            type="date"
            label="End Date (Optional)"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            InputLabelProps={{ shrink: true }}
          />

          <Alert severity="info" sx={{ mt: 2 }}>
            If dates are not specified, the report will cover the most recent period based on the
            report type.
          </Alert>
        </Box>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button onClick={handleGenerate} variant="contained">
          Generate Report
        </Button>
      </DialogActions>
    </Dialog>
  );
};

const ReportsPage: React.FC = () => {
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [generateDialogOpen, setGenerateDialogOpen] = useState(false);
  const [downloadingReportId, setDownloadingReportId] = useState<string | null>(null);

  useEffect(() => {
    fetchReports();
  }, []);

  const fetchReports = async () => {
    try {
      setError(null);
      const data = await aiApi.getReports();
      setReports(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load reports');
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateReport = async (request: GenerateReportRequest) => {
    try {
      setError(null);
      await aiApi.generateReport(request);
      // Refresh the reports list
      await fetchReports();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate report');
    }
  };

  const handleDownloadReport = async (reportId: string, reportType: string) => {
    try {
      setDownloadingReportId(reportId);
      setError(null);
      
      const blob = await aiApi.downloadReport(reportId);
      
      // Create a download link
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${reportType}_report_${reportId}.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to download report');
    } finally {
      setDownloadingReportId(null);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'success';
      case 'generating':
        return 'warning';
      case 'failed':
        return 'error';
      default:
        return 'default';
    }
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString();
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

  return (
    <>
      <GenerateReportDialog
        open={generateDialogOpen}
        onClose={() => setGenerateDialogOpen(false)}
        onGenerate={handleGenerateReport}
      />

      <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
        <Box sx={{ mb: 4, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Box>
            <Typography variant="h4" component="h1" gutterBottom>
              Reports
            </Typography>
            <Typography variant="body2" color="text.secondary">
              View and download weekly and monthly hospital reports
            </Typography>
          </Box>
          <Box sx={{ display: 'flex', gap: 2 }}>
            <Button
              variant="outlined"
              startIcon={<RefreshIcon />}
              onClick={fetchReports}
            >
              Refresh
            </Button>
            <Button
              variant="contained"
              startIcon={<AddIcon />}
              onClick={() => setGenerateDialogOpen(true)}
            >
              Generate Report
            </Button>
          </Box>
        </Box>

        {error && (
          <Alert severity="error" onClose={() => setError(null)} sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}

        <Alert severity="info" icon={<ReportIcon />} sx={{ mb: 3 }}>
          Reports are automatically generated weekly (every Monday at 8 AM) and monthly (first day
          of the month at 8 AM). You can also manually generate reports for specific periods.
        </Alert>

        {reports.length === 0 ? (
          <Paper sx={{ p: 4, textAlign: 'center' }}>
            <Typography variant="body1" color="text.secondary">
              No reports available. Click "Generate Report" to create a new report.
            </Typography>
          </Paper>
        ) : (
          <TableContainer component={Paper}>
            <Table>
              <TableHead>
                <TableRow>
                  <TableCell>Report Type</TableCell>
                  <TableCell>Period</TableCell>
                  <TableCell>Generated At</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell align="right">Actions</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {reports.map((report) => (
                  <TableRow key={report.reportId}>
                    <TableCell>
                      <Chip
                        label={report.reportType.toUpperCase()}
                        size="small"
                        color={report.reportType === 'weekly' ? 'primary' : 'secondary'}
                      />
                    </TableCell>
                    <TableCell>
                      {formatDate(report.period.startDate)} - {formatDate(report.period.endDate)}
                    </TableCell>
                    <TableCell>{new Date(report.generatedAt).toLocaleString()}</TableCell>
                    <TableCell>
                      <Chip
                        label={report.status.toUpperCase()}
                        size="small"
                        color={getStatusColor(report.status) as any}
                      />
                    </TableCell>
                    <TableCell align="right">
                      {report.status === 'completed' && (
                        <Tooltip title="Download Report">
                          <IconButton
                            color="primary"
                            onClick={() => handleDownloadReport(report.reportId, report.reportType)}
                            disabled={downloadingReportId === report.reportId}
                          >
                            {downloadingReportId === report.reportId ? (
                              <CircularProgress size={24} />
                            ) : (
                              <DownloadIcon />
                            )}
                          </IconButton>
                        </Tooltip>
                      )}
                      {report.status === 'generating' && (
                        <CircularProgress size={24} />
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        )}

        {reports.length > 0 && (
          <Box sx={{ mt: 3 }}>
            <Typography variant="body2" color="text.secondary">
              Showing {reports.length} report{reports.length !== 1 ? 's' : ''}
            </Typography>
          </Box>
        )}
      </Container>
    </>
  );
};

export default ReportsPage;
