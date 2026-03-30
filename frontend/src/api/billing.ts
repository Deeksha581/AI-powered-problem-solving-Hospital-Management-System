import axiosInstance from './axios';

export interface Invoice {
  invoiceId: string;
  invoiceNumber: string;
  tenantId: string;
  patientId: string;
  services: Array<{
    serviceName: string;
    quantity: number;
    unitPrice: number;
    total: number;
  }>;
  subtotal: number;
  tax: number;
  discount: number;
  totalAmount: number;
  status: string;
  dueDate: string;
  createdAt: string;
  s3DocumentKey: string;
}

export interface Payment {
  paymentId: string;
  invoiceId: string;
  tenantId: string;
  amount: number;
  paymentMethod: string;
  transactionId?: string;
  timestamp: string;
  recordedBy: string;
}

export interface InsuranceClaim {
  claimId: string;
  claimNumber: string;
  tenantId: string;
  patientId: string;
  invoiceId: string;
  insuranceProvider: string;
  policyNumber: string;
  claimAmount: number;
  status: string;
  treatmentCodes: string[];
  submittedAt: string;
  updatedAt: string;
  supportingDocuments: string[];
}

export interface RevenueData {
  totalRevenue: number;
  periodStart: string;
  periodEnd: string;
  revenueByDay: Array<{
    date: string;
    amount: number;
  }>;
  revenueByService: Array<{
    serviceName: string;
    amount: number;
  }>;
}

export interface FraudAlert {
  alertId: string;
  anomalyId: string;
  transactionId: string;
  transactionType: string;
  anomalyScore: number;
  reason: string;
  detectedAt: string;
  status: string;
  requiresSupervisorApproval: boolean;
}

export interface GenerateInvoiceRequest {
  patientId: string;
  services: Array<{
    serviceName: string;
    quantity: number;
    unitPrice: number;
  }>;
  discount?: number;
}

export interface RecordPaymentRequest {
  invoiceId: string;
  amount: number;
  paymentMethod: string;
  transactionId?: string;
}

export interface CreateClaimRequest {
  patientId: string;
  invoiceId: string;
  insuranceProvider: string;
  policyNumber: string;
  claimAmount: number;
  treatmentCodes: string[];
  supportingDocuments?: string[];
}

export interface UpdateClaimStatusRequest {
  status: string;
}

export const billingApi = {
  getInvoices: async (): Promise<Invoice[]> => {
    const response = await axiosInstance.get('/billing/invoices');
    return response.data.data;
  },

  generateInvoice: async (invoiceData: GenerateInvoiceRequest): Promise<Invoice> => {
    const response = await axiosInstance.post('/billing/invoices', invoiceData);
    return response.data.data;
  },

  recordPayment: async (paymentData: RecordPaymentRequest): Promise<Payment> => {
    const response = await axiosInstance.post('/billing/payments', paymentData);
    return response.data.data;
  },

  getRevenue: async (startDate: string, endDate: string): Promise<RevenueData> => {
    const response = await axiosInstance.get('/billing/revenue', {
      params: { startDate, endDate },
    });
    return response.data.data;
  },

  getClaims: async (): Promise<InsuranceClaim[]> => {
    const response = await axiosInstance.get('/billing/claims');
    return response.data.data;
  },

  createClaim: async (claimData: CreateClaimRequest): Promise<InsuranceClaim> => {
    const response = await axiosInstance.post('/billing/claims', claimData);
    return response.data.data;
  },

  updateClaimStatus: async (
    claimId: string,
    statusData: UpdateClaimStatusRequest
  ): Promise<InsuranceClaim> => {
    const response = await axiosInstance.put(`/billing/claims/${claimId}`, statusData);
    return response.data.data;
  },

  getFraudAlerts: async (): Promise<FraudAlert[]> => {
    const response = await axiosInstance.get('/ai/anomalies/billing-fraud');
    return response.data.data;
  },
};
