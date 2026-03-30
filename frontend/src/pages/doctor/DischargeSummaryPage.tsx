import { useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  Box,
  Container,
  Paper,
  Typography,
  CircularProgress,
  Alert,
  Button,
  TextField,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Chip,
  Divider,
} from '@mui/material';
import {
  AutoAwesome as AIIcon,
  Edit as EditIcon,
  Check as ApproveIcon,
  Warning as WarningIcon,
} from '@mui/icons-material';
import { doctorApi, DischargeSummary } from '@/api/doctor';

const DischargeSummaryPage: React.FC = () => {
  const { patientId } = useParams<{ patientId: string }>();
  const [summary, setSummary] = useState<DischargeSummary | null>(null);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [disclaimerOpen, setDisclaimerOpen] = useState(false);
  const [disclaimerAcknowledged, setDisclaimerAcknowledged] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [editedContent, setEditedContent] = useState('');
  const [approving, setApproving] = useState(false);

  const handleRequestSummary = () => {
    setDisclaimerOpen(true);
  };

  const handleDisclaimerAccept = async () => {
    setDisclaimerOpen(false);
    setDisclaimerAcknowledged(true);
    await generateSummary();
  };

  const generateSummary = async () => {
    if (!patientId) return;

    try {
      setGenerating(true);
      setError(null);
      const summaryData = await doctorApi.requestDischargeSummary(patientId);
      setSummary(summaryData);
      setEditedContent(summaryData.content);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate discharge summary');
    } finally {
      setGenerating(false);
    }
  };

  const handleEdit = () => {
    setEditMode(true);
  };

  const handleCancelEdit = () => {
    setEditMode(false);
    if (summary) {
      setEditedContent(summary.content);
    }
  };

  const handleSaveEdit = () => {
    if (summary) {
      setSummary({
        ...summary,
        content: editedContent,
      });
    }
    setEditMode(false);
  };

  const handleApprove = async () => {
    if (!summary) return;

    try {
      setApproving(true);
      // In a real implementation, this would call an API to approve and finalize the summary
      // For now, we'll just update the local state
      setSummary({
        ...summary,
        content: editedContent,
        approvedAt: new Date().toISOString(),
      });
      setError(null);
      setEditMode(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to approve discharge summary');
    } finally {
      setApproving(false);
    }
  };

  return (
    <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          {summary ? 'Patient Discharge Summary' : 'Discharge Summary'}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Patient ID: {patientId}
        </Typography>
      </Box>

      {error && (
        <Alert severity="error" onClose={() => setError(null)} sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      {!summary && !generating && (
        <Paper sx={{ p: 4, textAlign: 'center' }}>
          <AIIcon sx={{ fontSize: 64, color: 'primary.main', mb: 2 }} />
          <Typography variant="h6" gutterBottom>
            Generate AI-Powered Discharge Summary
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
            Create a comprehensive discharge summary based on patient records, treatment history,
            and lab reports using AI assistance.
          </Typography>
          <Button
            variant="contained"
            size="large"
            startIcon={<AIIcon />}
            onClick={handleRequestSummary}
          >
            Generate Discharge Summary
          </Button>
        </Paper>
      )}

      {generating && (
        <Paper sx={{ p: 4, textAlign: 'center' }}>
          <CircularProgress sx={{ mb: 2 }} />
          <Typography variant="h6" gutterBottom>
            Generating Discharge Summary...
          </Typography>
          <Typography variant="body2" color="text.secondary">
            AI is analyzing patient records and creating a comprehensive summary. This may take a
            few moments.
          </Typography>
        </Paper>
      )}

      {summary && (
        <Paper sx={{ p: 3 }}>
          <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
              {summary.isAiGenerated && (
                <Chip
                  icon={<AIIcon />}
                  label="AI Generated"
                  color="primary"
                  size="small"
                  variant="outlined"
                />
              )}
              {summary.approvedAt && (
                <Chip
                  icon={<ApproveIcon />}
                  label="Approved"
                  color="success"
                  size="small"
                />
              )}
            </Box>
            <Box sx={{ display: 'flex', gap: 1 }}>
              {!summary.approvedAt && !editMode && (
                <Button
                  variant="outlined"
                  startIcon={<EditIcon />}
                  onClick={handleEdit}
                >
                  Edit
                </Button>
              )}
              {editMode && (
                <>
                  <Button onClick={handleCancelEdit}>Cancel</Button>
                  <Button
                    variant="outlined"
                    onClick={handleSaveEdit}
                  >
                    Save Changes
                  </Button>
                </>
              )}
              {!summary.approvedAt && (
                <Button
                  variant="contained"
                  startIcon={<ApproveIcon />}
                  onClick={handleApprove}
                  disabled={approving || editMode}
                >
                  {approving ? 'Approving...' : 'Approve & Finalize'}
                </Button>
              )}
            </Box>
          </Box>

          <Divider sx={{ mb: 2 }} />

          {summary.isAiGenerated && !disclaimerAcknowledged && (
            <Alert severity="warning" icon={<WarningIcon />} sx={{ mb: 2 }}>
              <Typography variant="body2" fontWeight="bold" gutterBottom>
                AI-Generated Content Disclaimer
              </Typography>
              <Typography variant="body2">
                This discharge summary was generated using artificial intelligence. Please review
                carefully and make any necessary edits before approving. AI provides operational
                assistance only and requires human oversight.
              </Typography>
            </Alert>
          )}

          <Box sx={{ mt: 2 }}>
            {editMode ? (
              <TextField
                fullWidth
                multiline
                rows={20}
                value={editedContent}
                onChange={(e) => setEditedContent(e.target.value)}
                variant="outlined"
              />
            ) : (
              <Box
                sx={{
                  p: 2,
                  bgcolor: 'background.default',
                  borderRadius: 1,
                  whiteSpace: 'pre-wrap',
                  fontFamily: 'monospace',
                  fontSize: '0.9rem',
                  lineHeight: 1.6,
                }}
              >
                {editedContent || summary.content}
              </Box>
            )}
          </Box>

          <Box sx={{ mt: 3, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Typography variant="caption" color="text.secondary">
              Generated: {new Date(summary.generatedAt).toLocaleString()}
            </Typography>
            {summary.approvedAt && (
              <Typography variant="caption" color="text.secondary">
                Approved: {new Date(summary.approvedAt).toLocaleString()}
              </Typography>
            )}
          </Box>
        </Paper>
      )}

      {/* AI Disclaimer Dialog */}
      <Dialog open={disclaimerOpen} onClose={() => setDisclaimerOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <WarningIcon color="warning" />
          AI Disclaimer
        </DialogTitle>
        <DialogContent>
          <Typography variant="body1" paragraph>
            You are about to use AI-powered discharge summary generation. Please acknowledge the
            following:
          </Typography>
          <Box component="ul" sx={{ pl: 2 }}>
            <Typography component="li" variant="body2" paragraph>
              AI provides operational recommendations only, not medical diagnosis
            </Typography>
            <Typography component="li" variant="body2" paragraph>
              The generated summary must be reviewed and edited by a qualified physician
            </Typography>
            <Typography component="li" variant="body2" paragraph>
              You are responsible for the accuracy and completeness of the final approved summary
            </Typography>
            <Typography component="li" variant="body2" paragraph>
              AI-generated content requires human oversight and approval before use
            </Typography>
          </Box>
          <Alert severity="info" sx={{ mt: 2 }}>
            By proceeding, you acknowledge that you understand these limitations and will review
            the AI-generated content carefully.
          </Alert>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDisclaimerOpen(false)}>Cancel</Button>
          <Button onClick={handleDisclaimerAccept} variant="contained" autoFocus>
            I Understand, Proceed
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
};

export default DischargeSummaryPage;
