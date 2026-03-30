import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '@/test/utils';
import PatientRecordPage from '../PatientRecordPage';
import { doctorApi } from '@/api/doctor';

// Mock the doctor API
vi.mock('@/api/doctor', () => ({
  doctorApi: {
    getPatientRecord: vi.fn(),
    getTreatmentHistory: vi.fn(),
    getLabReports: vi.fn(),
    updatePatientRecord: vi.fn(),
  },
}));

// Mock react-router-dom
vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual('react-router-dom');
  return {
    ...actual,
    useParams: () => ({ patientId: 'patient-123' }),
  };
});

const mockPatientRecord = {
  patientId: 'patient-123',
  tenantId: 'tenant-123',
  firstName: 'John',
  lastName: 'Doe',
  dateOfBirth: '1980-01-15',
  gender: 'Male',
  contactPhone: '555-0123',
  contactEmail: 'john.doe@example.com',
  address: {
    street: '123 Main St',
    city: 'Springfield',
    state: 'IL',
    zipCode: '62701',
  },
  emergencyContact: {
    name: 'Jane Doe',
    relationship: 'Spouse',
    phone: '555-0124',
  },
  admissionDate: '2024-01-10T08:00:00Z',
  currentBed: 'A-101',
  createdAt: '2024-01-10T08:00:00Z',
  updatedAt: '2024-01-10T08:00:00Z',
};

const mockTreatments = [
  {
    treatmentId: 'treatment-1',
    patientId: 'patient-123',
    doctorId: 'doctor-1',
    treatmentType: 'Surgery',
    diagnosis: 'Appendicitis',
    medications: [
      { name: 'Antibiotic', dosage: '500mg', frequency: 'Twice daily' },
    ],
    procedures: [
      { name: 'Appendectomy', description: 'Surgical removal of appendix' },
    ],
    notes: 'Patient recovering well',
    timestamp: '2024-01-11T10:00:00Z',
  },
];

const mockLabReports = [
  {
    reportId: 'lab-1',
    patientId: 'patient-123',
    testType: 'Complete Blood Count',
    results: {
      'White Blood Cells': {
        value: '12.5',
        unit: 'K/uL',
        normalRange: '4.5-11.0',
        isAbnormal: true,
      },
      'Red Blood Cells': {
        value: '4.8',
        unit: 'M/uL',
        normalRange: '4.5-5.5',
        isAbnormal: false,
      },
    },
    orderedBy: 'doctor-1',
    performedAt: '2024-01-11T09:00:00Z',
  },
];

describe('PatientRecordPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display loading state initially', () => {
    vi.mocked(doctorApi.getPatientRecord).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );
    vi.mocked(doctorApi.getTreatmentHistory).mockImplementation(
      () => new Promise(() => {})
    );
    vi.mocked(doctorApi.getLabReports).mockImplementation(
      () => new Promise(() => {})
    );

    renderWithProviders(<PatientRecordPage />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display patient demographic information', async () => {
    vi.mocked(doctorApi.getPatientRecord).mockResolvedValue(mockPatientRecord);
    vi.mocked(doctorApi.getTreatmentHistory).mockResolvedValue(mockTreatments);
    vi.mocked(doctorApi.getLabReports).mockResolvedValue(mockLabReports);

    renderWithProviders(<PatientRecordPage />);

    await waitFor(() => {
      expect(screen.getByText('Patient Information')).toBeInTheDocument();
    });

    expect(screen.getByText(/John Doe/)).toBeInTheDocument();
    expect(screen.getByText('Male')).toBeInTheDocument();
    expect(screen.getByText('555-0123')).toBeInTheDocument();
    expect(screen.getByText('john.doe@example.com')).toBeInTheDocument();
    expect(screen.getByText('A-101')).toBeInTheDocument();
  });

  it('should display treatment history', async () => {
    vi.mocked(doctorApi.getPatientRecord).mockResolvedValue(mockPatientRecord);
    vi.mocked(doctorApi.getTreatmentHistory).mockResolvedValue(mockTreatments);
    vi.mocked(doctorApi.getLabReports).mockResolvedValue(mockLabReports);

    renderWithProviders(<PatientRecordPage />);

    await waitFor(() => {
      expect(screen.getByText('Treatment History')).toBeInTheDocument();
    });

    expect(screen.getByText('Surgery')).toBeInTheDocument();
    expect(screen.getByText(/Diagnosis: Appendicitis/)).toBeInTheDocument();
    expect(screen.getByText(/Antibiotic/)).toBeInTheDocument();
    expect(screen.getByText(/Appendectomy/)).toBeInTheDocument();
  });

  it('should display lab reports with abnormal values highlighted', async () => {
    vi.mocked(doctorApi.getPatientRecord).mockResolvedValue(mockPatientRecord);
    vi.mocked(doctorApi.getTreatmentHistory).mockResolvedValue(mockTreatments);
    vi.mocked(doctorApi.getLabReports).mockResolvedValue(mockLabReports);

    renderWithProviders(<PatientRecordPage />);

    await waitFor(() => {
      expect(screen.getByText('Lab Reports')).toBeInTheDocument();
    });

    expect(screen.getByText('Complete Blood Count')).toBeInTheDocument();
    expect(screen.getByText('White Blood Cells')).toBeInTheDocument();
    expect(screen.getByText('Abnormal')).toBeInTheDocument();
  });

  it('should open edit dialog when edit button is clicked', async () => {
    const user = userEvent.setup();
    vi.mocked(doctorApi.getPatientRecord).mockResolvedValue(mockPatientRecord);
    vi.mocked(doctorApi.getTreatmentHistory).mockResolvedValue(mockTreatments);
    vi.mocked(doctorApi.getLabReports).mockResolvedValue(mockLabReports);

    renderWithProviders(<PatientRecordPage />);

    await waitFor(() => {
      expect(screen.getByText(/John Doe/)).toBeInTheDocument();
    });

    const editButton = screen.getByRole('button', { name: /edit record/i });
    await user.click(editButton);

    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText('Edit Patient Record')).toBeInTheDocument();
  });

  it('should save patient record updates', async () => {
    const user = userEvent.setup();
    const updatedPatient = { ...mockPatientRecord, contactPhone: '555-9999' };
    vi.mocked(doctorApi.getPatientRecord).mockResolvedValue(mockPatientRecord);
    vi.mocked(doctorApi.getTreatmentHistory).mockResolvedValue(mockTreatments);
    vi.mocked(doctorApi.getLabReports).mockResolvedValue(mockLabReports);
    vi.mocked(doctorApi.updatePatientRecord).mockResolvedValue(updatedPatient);

    renderWithProviders(<PatientRecordPage />);

    await waitFor(() => {
      expect(screen.getByText(/John Doe/)).toBeInTheDocument();
    });

    const editButton = screen.getByRole('button', { name: /edit record/i });
    await user.click(editButton);

    const phoneInput = screen.getByLabelText('Contact Phone');
    await user.clear(phoneInput);
    await user.type(phoneInput, '555-9999');

    const saveButton = screen.getByRole('button', { name: /save/i });
    await user.click(saveButton);

    await waitFor(() => {
      expect(doctorApi.updatePatientRecord).toHaveBeenCalledWith(
        'patient-123',
        expect.objectContaining({
          contactPhone: '555-9999',
        })
      );
    });
  });

  it('should display error message when data fetch fails', async () => {
    vi.mocked(doctorApi.getPatientRecord).mockRejectedValue(
      new Error('Failed to load patient data')
    );
    vi.mocked(doctorApi.getTreatmentHistory).mockResolvedValue([]);
    vi.mocked(doctorApi.getLabReports).mockResolvedValue([]);

    renderWithProviders(<PatientRecordPage />);

    await waitFor(() => {
      expect(screen.getByText(/Failed to load patient data/)).toBeInTheDocument();
    });
  });

  it('should display message when no treatment history is available', async () => {
    vi.mocked(doctorApi.getPatientRecord).mockResolvedValue(mockPatientRecord);
    vi.mocked(doctorApi.getTreatmentHistory).mockResolvedValue([]);
    vi.mocked(doctorApi.getLabReports).mockResolvedValue(mockLabReports);

    renderWithProviders(<PatientRecordPage />);

    await waitFor(() => {
      expect(screen.getByText('Treatment History')).toBeInTheDocument();
    });

    expect(screen.getByText('No treatment records available')).toBeInTheDocument();
  });

  it('should display message when no lab reports are available', async () => {
    vi.mocked(doctorApi.getPatientRecord).mockResolvedValue(mockPatientRecord);
    vi.mocked(doctorApi.getTreatmentHistory).mockResolvedValue(mockTreatments);
    vi.mocked(doctorApi.getLabReports).mockResolvedValue([]);

    renderWithProviders(<PatientRecordPage />);

    await waitFor(() => {
      expect(screen.getByText('Lab Reports')).toBeInTheDocument();
    });

    expect(screen.getByText('No lab reports available')).toBeInTheDocument();
  });
});
