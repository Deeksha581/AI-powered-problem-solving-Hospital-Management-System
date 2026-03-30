import axiosInstance from './axios';

export interface KPIData {
  bedOccupancy: {
    percentage: number;
    occupied: number;
    total: number;
  };
  patientCount: {
    total: number;
    admissions: number;
    discharges: number;
  };
  pendingBilling: {
    amount: number;
    invoiceCount: number;
  };
  criticalInventory: {
    itemCount: number;
    items: Array<{
      itemId: string;
      itemName: string;
      currentQuantity: number;
      reorderLevel: number;
    }>;
  };
}

export interface User {
  userId: string;
  email: string;
  firstName: string;
  lastName: string;
  role: string;
  isActive: boolean;
  createdAt: string;
}

export interface CreateUserRequest {
  email: string;
  firstName: string;
  lastName: string;
  role: string;
}

export interface UpdateUserRoleRequest {
  role: string;
}

export interface OperationalMetrics {
  patientInflow: {
    predictions: Array<{
      date: string;
      predictedValue: number;
      confidenceIntervalLower: number;
      confidenceIntervalUpper: number;
    }>;
  };
  bedOccupancy: {
    forecasts: Array<{
      date: string;
      predictedValue: number;
      confidenceIntervalLower: number;
      confidenceIntervalUpper: number;
    }>;
  };
  anomalies: Array<{
    anomalyId: string;
    anomalyType: string;
    severity: string;
    description: string;
    detectedAt: string;
    status: string;
  }>;
  bottlenecks: Array<{
    bottleneckId: string;
    area: string;
    impact: string;
    recommendations: string[];
    priority: string;
  }>;
}

export const adminApi = {
  getDashboardKPIs: async (): Promise<KPIData> => {
    const response = await axiosInstance.get('/admin/dashboard/kpis');
    return response.data.data;
  },

  getUsers: async (): Promise<User[]> => {
    const response = await axiosInstance.get('/admin/users');
    return response.data.data;
  },

  createUser: async (userData: CreateUserRequest): Promise<User> => {
    const response = await axiosInstance.post('/admin/users', userData);
    return response.data.data;
  },

  updateUserRole: async (userId: string, roleData: UpdateUserRoleRequest): Promise<User> => {
    const response = await axiosInstance.put(`/admin/users/${userId}`, roleData);
    return response.data.data;
  },

  deactivateUser: async (userId: string): Promise<void> => {
    await axiosInstance.delete(`/admin/users/${userId}`);
  },

  getOperationalMetrics: async (): Promise<OperationalMetrics> => {
    const response = await axiosInstance.get('/admin/metrics');
    return response.data.data;
  },
};
