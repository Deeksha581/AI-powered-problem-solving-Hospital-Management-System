import axiosInstance from './axios';

export interface PatientRecord {
  patientId: string;
  tenantId: string;
  firstName: string;
  lastName: string;
  dateOfBirth: string;
  gender: string;
  contactPhone: string;
  contactEmail: string;
  address: {
    street: string;
    city: string;
    state: string;
    zipCode: string;
  };
  emergencyContact: {
    name: string;
    relationship: string;
    phone: string;
  };
  admissionDate: string;
  dischargeDate?: string;
  currentBed?: string;
  createdAt: string;
  updatedAt: string;
}

export interface Treatment {
  treatmentId: string;
  patientId: string;
  doctorId: string;
  treatmentType: string;
  diagnosis: string;
  medications: Array<{
    name: string;
    dosage: string;
    frequency: string;
  }>;
  procedures: Array<{
    name: string;
    description: string;
  }>;
  notes: string;
  timestamp: string;
}

export interface LabReport {
  reportId: string;
  patientId: string;
  testType: string;
  results: Record<string, {
    value: string;
    unit: string;
    normalRange: string;
    isAbnormal: boolean;
  }>;
  orderedBy: string;
  performedAt: string;
  s3DocumentKey?: string;
}

export interface UpdatePatientRequest {
  firstName?: string;
  lastName?: string;
  contactPhone?: string;
  contactEmail?: string;
  address?: {
    street: string;
    city: string;
    state: string;
    zipCode: string;
  };
  emergencyContact?: {
    name: string;
    relationship: string;
    phone: string;
  };
  currentBed?: string;
}

export interface DischargeSummary {
  summaryId: string;
  patientId: string;
  content: string;
  generatedAt: string;
  approvedBy?: string;
  approvedAt?: string;
  isAiGenerated: boolean;
}

export interface ReadmissionMetrics {
  overallRate: number;
  diagnosisCategories: Array<{
    category: string;
    rate: number;
    count: number;
  }>;
  recommendations: string[];
  trend: Array<{
    period: string;
    rate: number;
  }>;
}

export const doctorApi = {
  getPatientRecord: async (patientId: string): Promise<PatientRecord> => {
    const response = await axiosInstance.get(`/patients/${patientId}`);
    return response.data.data;
  },

  updatePatientRecord: async (
    patientId: string,
    updates: UpdatePatientRequest
  ): Promise<PatientRecord> => {
    const response = await axiosInstance.put(`/patients/${patientId}`, updates);
    return response.data.data;
  },

  getTreatmentHistory: async (patientId: string): Promise<Treatment[]> => {
    const response = await axiosInstance.get(`/patients/${patientId}/treatments`);
    return response.data.data;
  },

  getLabReports: async (patientId: string): Promise<LabReport[]> => {
    const response = await axiosInstance.get(`/patients/${patientId}/lab-reports`);
    return response.data.data;
  },

  requestDischargeSummary: async (patientId: string): Promise<DischargeSummary> => {
    const response = await axiosInstance.post(`/patients/${patientId}/discharge-summary`);
    return response.data.data;
  },

  getReadmissionMetrics: async (): Promise<ReadmissionMetrics> => {
    const response = await axiosInstance.get('/ai/readmission-metrics');
    return response.data.data;
  },
};
