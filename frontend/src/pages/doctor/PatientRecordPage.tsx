import { useState, useEffect, useCallback } from 'react';
import { useParams } from 'react-router-dom';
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
  Edit as EditIcon,
  Save as SaveIcon,
  Cancel as CancelIcon,
  LocalHospital as TreatmentIcon,
  Science as LabIcon,
} from '@mui/icons-material';
import { doctorApi, PatientRecord, Treatment, LabReport, UpdatePatientRequest } from '@/api/doctor';

const PatientRecordPage: React.FC = () => {
  const { patientId } = useParams<{ patientId: string }>();
  const [patient, setPatient] = useState<PatientRecord | null>(null);
  const [treatments, setTreatments] = useState<Treatment[]>([]);
  const [labReports, setLabReports] = useState<LabReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [editForm, setEditForm] = useState<UpdatePatientRequest>({});

  const fetchPatientData = useCallback(async () => {
    if (!patientId) return;

    try {
      setLoading(true);
      setError(null);
      const [patientData, treatmentData, labData] = await Promise.all([
        doctorApi.getPatientRecord(patientId),
        doctorApi.getTreatmentHistory(patientId),
        doctorApi.getLabReports(patientId),
      ]);
      setPatient(patientData);
      setTreatments(treatmentData);
      setLabReports(labData);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load patient data');
    } finally {
      setLoading(false);
    }
  }, [patientId]);

  useEffect(() => {
    if (patientId) {
      fetchPatientData();
    }
  }, [patientId, fetchPatientData]);

  const handleEditClick = () => {
    if (patient) {
      setEditForm({
        firstName: patient.firstName,
        lastName: patient.lastName,
        contactPhone: patient.contactPhone,
        contactEmail: patient.contactEmail,
        address: { ...patient.address },
        emergencyContact: { ...patient.emergencyContact },
        currentBed: patient.currentBed,
      });
      setEditDialogOpen(true);
    }
  };

  const handleSaveEdit = async () => {
    if (!patientId) return;

    try {
      setSaving(true);
      const updatedPatient = await doctorApi.updatePatientRecord(patientId, editForm);
      setPatient(updatedPatient);
      setEditDialogOpen(false);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update patient record');
    } finally {
      setSaving(false);
    }
  };

  const handleCancelEdit = () => {
    setEditDialogOpen(false);
    setEditForm({});
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    });
  };

  const formatDateTime = (dateString: string) => {
    return new Date(dateString).toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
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

  if (!patient) {
    return (
      <Container maxWidth="lg" sx={{ mt: 4 }}>
        <Alert severity="warning">Patient not found</Alert>
      </Container>
    );
  }

  return (
    <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
      <Box sx={{ mb: 4, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h4" component="h1">
          Patient Record
        </Typography>
        <Button
          variant="contained"
          startIcon={<EditIcon />}
          onClick={handleEditClick}
        >
          Edit Record
        </Button>
      </Box>

      {/* Patient Demographics */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          Patient Information
        </Typography>
        <Grid container spacing={3}>
          <Grid item xs={12} sm={6}>
            <Typography variant="body2" color="text.secondary">
              Name
            </Typography>
            <Typography variant="body1">
              {patient.firstName} {patient.lastName}
            </Typography>
          </Grid>
          <Grid item xs={12} sm={6}>
            <Typography variant="body2" color="text.secondary">
              Date of Birth
            </Typography>
            <Typography variant="body1">{formatDate(patient.dateOfBirth)}</Typography>
          </Grid>
          <Grid item xs={12} sm={6}>
            <Typography variant="body2" color="text.secondary">
              Gender
            </Typography>
            <Typography variant="body1">{patient.gender}</Typography>
          </Grid>
          <Grid item xs={12} sm={6}>
            <Typography variant="body2" color="text.secondary">
              Contact Phone
            </Typography>
            <Typography variant="body1">{patient.contactPhone}</Typography>
          </Grid>
          <Grid item xs={12} sm={6}>
            <Typography variant="body2" color="text.secondary">
              Email
            </Typography>
            <Typography variant="body1">{patient.contactEmail}</Typography>
          </Grid>
          <Grid item xs={12} sm={6}>
            <Typography variant="body2" color="text.secondary">
              Current Bed
            </Typography>
            <Typography variant="body1">{patient.currentBed || 'Not assigned'}</Typography>
          </Grid>
          <Grid item xs={12}>
            <Typography variant="body2" color="text.secondary">
              Address
            </Typography>
            <Typography variant="body1">
              {patient.address.street}, {patient.address.city}, {patient.address.state}{' '}
              {patient.address.zipCode}
            </Typography>
          </Grid>
          <Grid item xs={12}>
            <Typography variant="body2" color="text.secondary">
              Emergency Contact
            </Typography>
            <Typography variant="body1">
              {patient.emergencyContact.name} ({patient.emergencyContact.relationship}) -{' '}
              {patient.emergencyContact.phone}
            </Typography>
          </Grid>
          <Grid item xs={12} sm={6}>
            <Typography variant="body2" color="text.secondary">
              Admission Date
            </Typography>
            <Typography variant="body1">{formatDate(patient.admissionDate)}</Typography>
          </Grid>
          {patient.dischargeDate && (
            <Grid item xs={12} sm={6}>
              <Typography variant="body2" color="text.secondary">
                Discharge Date
              </Typography>
              <Typography variant="body1">{formatDate(patient.dischargeDate)}</Typography>
            </Grid>
          )}
        </Grid>
      </Paper>

      {/* Treatment History */}
      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          Treatment History
        </Typography>
        {treatments.length === 0 ? (
          <Typography variant="body2" color="text.secondary">
            No treatment records available
          </Typography>
        ) : (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            {treatments.map((treatment) => (
              <Card key={treatment.treatmentId} variant="outlined">
                <CardContent>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 2 }}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <TreatmentIcon color="primary" />
                      <Typography variant="subtitle1" fontWeight="bold">
                        {treatment.treatmentType}
                      </Typography>
                    </Box>
                    <Typography variant="body2" color="text.secondary">
                      {formatDateTime(treatment.timestamp)}
                    </Typography>
                  </Box>
                  <Typography variant="body2" color="text.secondary" gutterBottom>
                    Diagnosis: {treatment.diagnosis}
                  </Typography>
                  {treatment.medications.length > 0 && (
                    <Box sx={{ mt: 2 }}>
                      <Typography variant="body2" fontWeight="bold" gutterBottom>
                        Medications:
                      </Typography>
                      {treatment.medications.map((med, idx) => (
                        <Typography key={idx} variant="body2">
                          • {med.name} - {med.dosage} ({med.frequency})
                        </Typography>
                      ))}
                    </Box>
                  )}
                  {treatment.procedures.length > 0 && (
                    <Box sx={{ mt: 2 }}>
                      <Typography variant="body2" fontWeight="bold" gutterBottom>
                        Procedures:
                      </Typography>
                      {treatment.procedures.map((proc, idx) => (
                        <Typography key={idx} variant="body2">
                          • {proc.name}: {proc.description}
                        </Typography>
                      ))}
                    </Box>
                  )}
                  {treatment.notes && (
                    <Box sx={{ mt: 2 }}>
                      <Typography variant="body2" fontWeight="bold" gutterBottom>
                        Notes:
                      </Typography>
                      <Typography variant="body2">{treatment.notes}</Typography>
                    </Box>
                  )}
                </CardContent>
              </Card>
            ))}
          </Box>
        )}
      </Paper>

      {/* Lab Reports */}
      <Paper sx={{ p: 3 }}>
        <Typography variant="h6" gutterBottom>
          Lab Reports
        </Typography>
        {labReports.length === 0 ? (
          <Typography variant="body2" color="text.secondary">
            No lab reports available
          </Typography>
        ) : (
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            {labReports.map((report) => (
              <Card key={report.reportId} variant="outlined">
                <CardContent>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 2 }}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                      <LabIcon color="primary" />
                      <Typography variant="subtitle1" fontWeight="bold">
                        {report.testType}
                      </Typography>
                    </Box>
                    <Typography variant="body2" color="text.secondary">
                      {formatDateTime(report.performedAt)}
                    </Typography>
                  </Box>
                  <Divider sx={{ mb: 2 }} />
                  <Grid container spacing={2}>
                    {Object.entries(report.results).map(([testName, result]) => (
                      <Grid item xs={12} sm={6} md={4} key={testName}>
                        <Box
                          sx={{
                            p: 1.5,
                            borderRadius: 1,
                            bgcolor: result.isAbnormal ? 'error.light' : 'background.default',
                            border: result.isAbnormal ? '1px solid' : 'none',
                            borderColor: result.isAbnormal ? 'error.main' : 'transparent',
                          }}
                        >
                          <Typography variant="body2" fontWeight="bold">
                            {testName}
                          </Typography>
                          <Typography variant="h6">
                            {result.value} {result.unit}
                          </Typography>
                          <Typography variant="caption" color="text.secondary">
                            Normal: {result.normalRange}
                          </Typography>
                          {result.isAbnormal && (
                            <Chip
                              label="Abnormal"
                              color="error"
                              size="small"
                              sx={{ mt: 0.5 }}
                            />
                          )}
                        </Box>
                      </Grid>
                    ))}
                  </Grid>
                </CardContent>
              </Card>
            ))}
          </Box>
        )}
      </Paper>

      {/* Edit Dialog */}
      <Dialog open={editDialogOpen} onClose={handleCancelEdit} maxWidth="md" fullWidth>
        <DialogTitle>Edit Patient Record</DialogTitle>
        <DialogContent>
          <Grid container spacing={2} sx={{ mt: 1 }}>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="First Name"
                value={editForm.firstName || ''}
                onChange={(e) => setEditForm({ ...editForm, firstName: e.target.value })}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="Last Name"
                value={editForm.lastName || ''}
                onChange={(e) => setEditForm({ ...editForm, lastName: e.target.value })}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="Contact Phone"
                value={editForm.contactPhone || ''}
                onChange={(e) => setEditForm({ ...editForm, contactPhone: e.target.value })}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="Contact Email"
                type="email"
                value={editForm.contactEmail || ''}
                onChange={(e) => setEditForm({ ...editForm, contactEmail: e.target.value })}
              />
            </Grid>
            <Grid item xs={12} sm={6}>
              <TextField
                fullWidth
                label="Current Bed"
                value={editForm.currentBed || ''}
                onChange={(e) => setEditForm({ ...editForm, currentBed: e.target.value })}
              />
            </Grid>
            <Grid item xs={12}>
              <Typography variant="subtitle2" gutterBottom>
                Address
              </Typography>
            </Grid>
            <Grid item xs={12}>
              <TextField
                fullWidth
                label="Street"
                value={editForm.address?.street || ''}
                onChange={(e) =>
                  setEditForm({
                    ...editForm,
                    address: { ...editForm.address!, street: e.target.value },
                  })
                }
              />
            </Grid>
            <Grid item xs={12} sm={4}>
              <TextField
                fullWidth
                label="City"
                value={editForm.address?.city || ''}
                onChange={(e) =>
                  setEditForm({
                    ...editForm,
                    address: { ...editForm.address!, city: e.target.value },
                  })
                }
              />
            </Grid>
            <Grid item xs={12} sm={4}>
              <TextField
                fullWidth
                label="State"
                value={editForm.address?.state || ''}
                onChange={(e) =>
                  setEditForm({
                    ...editForm,
                    address: { ...editForm.address!, state: e.target.value },
                  })
                }
              />
            </Grid>
            <Grid item xs={12} sm={4}>
              <TextField
                fullWidth
                label="Zip Code"
                value={editForm.address?.zipCode || ''}
                onChange={(e) =>
                  setEditForm({
                    ...editForm,
                    address: { ...editForm.address!, zipCode: e.target.value },
                  })
                }
              />
            </Grid>
            <Grid item xs={12}>
              <Typography variant="subtitle2" gutterBottom>
                Emergency Contact
              </Typography>
            </Grid>
            <Grid item xs={12} sm={4}>
              <TextField
                fullWidth
                label="Name"
                value={editForm.emergencyContact?.name || ''}
                onChange={(e) =>
                  setEditForm({
                    ...editForm,
                    emergencyContact: { ...editForm.emergencyContact!, name: e.target.value },
                  })
                }
              />
            </Grid>
            <Grid item xs={12} sm={4}>
              <TextField
                fullWidth
                label="Relationship"
                value={editForm.emergencyContact?.relationship || ''}
                onChange={(e) =>
                  setEditForm({
                    ...editForm,
                    emergencyContact: {
                      ...editForm.emergencyContact!,
                      relationship: e.target.value,
                    },
                  })
                }
              />
            </Grid>
            <Grid item xs={12} sm={4}>
              <TextField
                fullWidth
                label="Phone"
                value={editForm.emergencyContact?.phone || ''}
                onChange={(e) =>
                  setEditForm({
                    ...editForm,
                    emergencyContact: { ...editForm.emergencyContact!, phone: e.target.value },
                  })
                }
              />
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button onClick={handleCancelEdit} startIcon={<CancelIcon />}>
            Cancel
          </Button>
          <Button
            onClick={handleSaveEdit}
            variant="contained"
            startIcon={<SaveIcon />}
            disabled={saving}
          >
            {saving ? 'Saving...' : 'Save'}
          </Button>
        </DialogActions>
      </Dialog>
    </Container>
  );
};

export default PatientRecordPage;
