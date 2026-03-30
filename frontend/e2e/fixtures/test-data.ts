/**
 * Test data fixtures for end-to-end tests
 */

export const testUsers = {
  admin: {
    email: 'admin@hospital-test.com',
    password: 'TestPassword123!',
    role: 'Administrator',
    firstName: 'Test',
    lastName: 'Admin'
  },
  doctor: {
    email: 'doctor@hospital-test.com',
    password: 'TestPassword123!',
    role: 'Doctor',
    firstName: 'Dr. Test',
    lastName: 'Doctor'
  },
  billing: {
    email: 'billing@hospital-test.com',
    password: 'TestPassword123!',
    role: 'Billing_Staff',
    firstName: 'Test',
    lastName: 'Billing'
  },
  inventory: {
    email: 'inventory@hospital-test.com',
    password: 'TestPassword123!',
    role: 'Inventory_Manager',
    firstName: 'Test',
    lastName: 'Inventory'
  }
};

export const testPatients = {
  patient1: {
    id: 'PAT-001',
    firstName: 'John',
    lastName: 'Doe',
    dateOfBirth: '1985-06-15',
    gender: 'Male',
    phone: '+1-555-0123',
    email: 'john.doe@email.com',
    address: {
      street: '123 Main St',
      city: 'Anytown',
      state: 'CA',
      zipCode: '12345'
    }
  },
  patient2: {
    id: 'PAT-002',
    firstName: 'Jane',
    lastName: 'Smith',
    dateOfBirth: '1990-03-22',
    gender: 'Female',
    phone: '+1-555-0124',
    email: 'jane.smith@email.com',
    address: {
      street: '456 Oak Ave',
      city: 'Somewhere',
      state: 'NY',
      zipCode: '67890'
    }
  }
};

export const testInvoices = {
  invoice1: {
    patientId: 'PAT-001',
    services: [
      {
        name: 'Consultation',
        quantity: 1,
        unitPrice: 150.00,
        total: 150.00
      },
      {
        name: 'Blood Test',
        quantity: 1,
        unitPrice: 75.00,
        total: 75.00
      }
    ],
    subtotal: 225.00,
    tax: 22.50,
    total: 247.50
  }
};

export const testInventoryItems = {
  medicine1: {
    name: 'Aspirin 100mg',
    category: 'Medicine',
    currentQuantity: 500,
    unit: 'tablets',
    reorderLevel: 100,
    unitPrice: 0.25,
    supplier: 'PharmaCorp'
  },
  supply1: {
    name: 'Surgical Gloves',
    category: 'Supply',
    currentQuantity: 1000,
    unit: 'pairs',
    reorderLevel: 200,
    unitPrice: 0.50,
    supplier: 'MedSupply Inc'
  }
};

export const testAIQueries = [
  'What is the current bed occupancy rate?',
  'How many patients were admitted today?',
  'Show me the revenue for this month',
  'Which medicines are expiring soon?',
  'What are the top 5 diagnoses this week?'
];

export const mockApiResponses = {
  login: {
    success: true,
    data: {
      token: 'mock-jwt-token',
      user: {
        id: 'user-123',
        email: 'test@hospital.com',
        role: 'Administrator',
        firstName: 'Test',
        lastName: 'User'
      }
    }
  },
  dashboard: {
    success: true,
    data: {
      bedOccupancy: 75.5,
      totalPatients: 142,
      pendingBilling: 25000.00,
      criticalInventory: 5
    }
  },
  patients: {
    success: true,
    data: [testPatients.patient1, testPatients.patient2]
  },
  aiRecommendations: {
    success: true,
    data: [
      {
        id: 'rec-001',
        type: 'staffing',
        title: 'Increase nursing staff for night shift',
        description: 'Based on patient inflow predictions, consider adding 2 more nurses for the night shift.',
        priority: 'High',
        confidence: 0.85,
        createdAt: '2024-01-15T10:00:00Z'
      }
    ]
  }
};