import axiosInstance from './axios';

export interface InventoryItem {
  itemId: string;
  tenantId: string;
  itemName: string;
  category: string;
  currentQuantity: number;
  unit: string;
  reorderLevel: number;
  unitPrice: number;
  supplier: string;
  createdAt: string;
  updatedAt: string;
}

export interface StockBatch {
  batchNumber: string;
  itemId: string;
  tenantId: string;
  quantity: number;
  expiryDate?: string;
  receivedDate: string;
  supplier: string;
  purchaseOrderId?: string;
}

export interface StockTransaction {
  transactionId: string;
  itemId: string;
  tenantId: string;
  transactionType: string;
  quantity: number;
  batchNumber?: string;
  department?: string;
  performedBy: string;
  timestamp: string;
  notes?: string;
}

export interface ExpiryAlert {
  alertId: string;
  itemId: string;
  itemName: string;
  batchNumber: string;
  quantity: number;
  expiryDate: string;
  daysUntilExpiry: number;
  isCritical: boolean;
  status: string;
}

export interface PurchaseOrder {
  poId: string;
  poNumber: string;
  tenantId: string;
  supplierId: string;
  supplierName: string;
  items: Array<{
    itemId: string;
    itemName: string;
    quantity: number;
    unitPrice: number;
  }>;
  totalAmount: number;
  status: string;
  expectedDeliveryDate: string;
  actualDeliveryDate?: string;
  createdAt: string;
  createdBy: string;
  s3DocumentKey?: string;
}

export interface DemandForecast {
  itemId: string;
  itemName: string;
  forecastPeriod: string;
  predictedDemand: number;
  confidenceIntervalLower: number;
  confidenceIntervalUpper: number;
  recommendedReorderQuantity: number;
  currentStock: number;
  generatedAt: string;
}

export interface AddStockRequest {
  itemId: string;
  quantity: number;
  batchNumber: string;
  expiryDate?: string;
  supplier: string;
  purchaseOrderId?: string;
}

export interface ConsumeStockRequest {
  itemId: string;
  quantity: number;
  department: string;
  batchNumber?: string;
  notes?: string;
}

export interface CreatePurchaseOrderRequest {
  supplierId: string;
  supplierName: string;
  items: Array<{
    itemId: string;
    itemName: string;
    quantity: number;
    unitPrice: number;
  }>;
  expectedDeliveryDate: string;
}

export interface UpdatePOStatusRequest {
  status: string;
  actualDeliveryDate?: string;
}

export const inventoryApi = {
  getItems: async (): Promise<InventoryItem[]> => {
    const response = await axiosInstance.get('/inventory/items');
    return response.data.data;
  },

  addStock: async (stockData: AddStockRequest): Promise<StockTransaction> => {
    const response = await axiosInstance.post(
      `/inventory/items/${stockData.itemId}/add-stock`,
      stockData
    );
    return response.data.data;
  },

  consumeStock: async (consumeData: ConsumeStockRequest): Promise<StockTransaction> => {
    const response = await axiosInstance.post(
      `/inventory/items/${consumeData.itemId}/consume-stock`,
      consumeData
    );
    return response.data.data;
  },

  getStockHistory: async (itemId: string): Promise<StockTransaction[]> => {
    const response = await axiosInstance.get(`/inventory/items/${itemId}/history`);
    return response.data.data;
  },

  getExpiryAlerts: async (): Promise<ExpiryAlert[]> => {
    const response = await axiosInstance.get('/inventory/alerts/expiry');
    return response.data.data;
  },

  getPurchaseOrders: async (): Promise<PurchaseOrder[]> => {
    const response = await axiosInstance.get('/inventory/purchase-orders');
    return response.data.data;
  },

  createPurchaseOrder: async (poData: CreatePurchaseOrderRequest): Promise<PurchaseOrder> => {
    const response = await axiosInstance.post('/inventory/purchase-orders', poData);
    return response.data.data;
  },

  updatePOStatus: async (
    poId: string,
    statusData: UpdatePOStatusRequest
  ): Promise<PurchaseOrder> => {
    const response = await axiosInstance.put(`/inventory/purchase-orders/${poId}`, statusData);
    return response.data.data;
  },

  getDemandForecasts: async (): Promise<DemandForecast[]> => {
    const response = await axiosInstance.get('/ai/predictions/inventory-demand');
    return response.data.data;
  },
};
