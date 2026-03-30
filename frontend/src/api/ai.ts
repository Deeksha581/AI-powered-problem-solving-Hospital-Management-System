import axiosInstance from './axios';

export interface StaffRecommendation {
  recommendationId: string;
  recommendationType: 'nurse_scheduling' | 'doctor_scheduling';
  date: string;
  rationale: string;
  recommendations: {
    nurses?: {
      shift: string;
      recommendedCount: number;
      currentCount: number;
      reason: string;
    }[];
    doctors?: {
      shift: string;
      recommendedCount: number;
      currentCount: number;
      specialty?: string;
      reason: string;
    }[];
  };
  status: 'pending' | 'accepted' | 'modified' | 'rejected';
  createdAt: string;
  aiGenerated: boolean;
}

export interface RecommendationFeedback {
  recommendationId: string;
  rating: number; // 1-5
  feedback?: string;
  accepted: boolean;
}

export interface NLQueryRequest {
  query: string;
}

export interface NLQueryResponse {
  queryId: string;
  query: string;
  response: string;
  data?: any;
  visualizations?: Array<{
    type: 'chart' | 'table' | 'metric';
    data: any;
  }>;
  clarificationNeeded?: boolean;
  clarificationQuestions?: string[];
  timestamp: string;
}

export interface Report {
  reportId: string;
  reportType: 'weekly' | 'monthly';
  generatedAt: string;
  period: {
    startDate: string;
    endDate: string;
  };
  status: 'generating' | 'completed' | 'failed';
  downloadUrl?: string;
  summary?: {
    kpis: any;
    trends: any;
    anomalies: any;
    recommendations: any;
  };
}

export interface GenerateReportRequest {
  reportType: 'weekly' | 'monthly';
  startDate?: string;
  endDate?: string;
}

export const aiApi = {
  // Staff Scheduling Recommendations
  getStaffRecommendations: async (): Promise<StaffRecommendation[]> => {
    const response = await axiosInstance.get('/ai/recommendations/staff');
    return response.data.data;
  },

  acceptRecommendation: async (recommendationId: string, modifications?: any): Promise<void> => {
    await axiosInstance.post(`/ai/recommendations/${recommendationId}/accept`, { modifications });
  },

  rejectRecommendation: async (recommendationId: string, reason?: string): Promise<void> => {
    await axiosInstance.post(`/ai/recommendations/${recommendationId}/reject`, { reason });
  },

  submitRecommendationFeedback: async (feedback: RecommendationFeedback): Promise<void> => {
    await axiosInstance.post('/ai/recommendations/feedback', feedback);
  },

  // Natural Language Query
  submitNLQuery: async (request: NLQueryRequest): Promise<NLQueryResponse> => {
    const response = await axiosInstance.post('/ai/query', request);
    return response.data.data;
  },

  getQueryHistory: async (): Promise<NLQueryResponse[]> => {
    const response = await axiosInstance.get('/ai/query/history');
    return response.data.data;
  },

  // Reports
  getReports: async (): Promise<Report[]> => {
    const response = await axiosInstance.get('/ai/reports');
    return response.data.data;
  },

  generateReport: async (request: GenerateReportRequest): Promise<Report> => {
    const response = await axiosInstance.post('/ai/reports/generate', request);
    return response.data.data;
  },

  downloadReport: async (reportId: string): Promise<Blob> => {
    const response = await axiosInstance.get(`/ai/reports/${reportId}/download`, {
      responseType: 'blob',
    });
    return response.data;
  },

  // AI Disclaimer
  acknowledgeAIDisclaimer: async (): Promise<void> => {
    await axiosInstance.post('/ai/disclaimer/acknowledge');
  },

  getAIDisclaimerStatus: async (): Promise<{ acknowledged: boolean }> => {
    const response = await axiosInstance.get('/ai/disclaimer/status');
    return response.data.data;
  },
};
