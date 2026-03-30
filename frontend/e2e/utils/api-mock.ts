/**
 * API mocking utilities for E2E tests
 */

import { Page } from '@playwright/test';
import { mockApiResponses, testPatients, testInvoices } from '../fixtures/test-data';

export class ApiMock {
  constructor(private page: Page) {}

  /**
   * Setup all API mocks for testing
   */
  async setupAllMocks() {
    await this.setupAuthMocks();
    await this.setupDashboardMocks();
    await this.setupPatientMocks();
    await this.setupBillingMocks();
    await this.setupInventoryMocks();
    await this.setupAIMocks();
  }

  /**
   * Setup authentication API mocks
   */
  async setupAuthMocks() {
    await this.page.route('**/api/v1/auth/login', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockApiResponses.login)
      });
    });

    await this.page.route('**/api/v1/auth/refresh', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockApiResponses.login)
      });
    });

    await this.page.route('**/api/v1/auth/logout', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ success: true })
      });
    });
  }

  /**
   * Setup dashboard API mocks
   */
  async setupDashboardMocks() {
    await this.page.route('**/api/v1/admin/dashboard/kpis', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockApiResponses.dashboard)
      });
    });
  }

  /**
   * Setup patient management API mocks
   */
  async setupPatientMocks() {
    await this.page.route('**/api/v1/patients', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockApiResponses.patients)
      });
    });

    await this.page.route('**/api/v1/patients/*', async route => {
      const url = route.request().url();
      const patientId = url.split('/').pop();
      
      const patient = Object.values(testPatients).find(p => p.id === patientId);
      
      if (patient) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              ...patient,
              treatments: [
                {
                  id: 'treat-001',
                  date: '2024-01-15',
                  diagnosis: 'Hypertension',
                  medications: ['Lisinopril 10mg'],
                  doctor: 'Dr. Smith'
                }
              ],
              labReports: [
                {
                  id: 'lab-001',
                  date: '2024-01-14',
                  type: 'Blood Panel',
                  results: {
                    'Hemoglobin': { value: 14.2, unit: 'g/dL', normal: true },
                    'Glucose': { value: 95, unit: 'mg/dL', normal: true }
                  }
                }
              ]
            }
          })
        });
      } else {
        await route.fulfill({
          status: 404,
          contentType: 'application/json',
          body: JSON.stringify({
            success: false,
            error: { code: 'NOT_FOUND', message: 'Patient not found' }
          })
        });
      }
    });
  }

  /**
   * Setup billing API mocks
   */
  async setupBillingMocks() {
    await this.page.route('**/api/v1/billing/invoices', async route => {
      if (route.request().method() === 'GET') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: [
              {
                id: 'inv-001',
                invoiceNumber: 'INV-2024-001',
                patientId: 'PAT-001',
                patientName: 'John Doe',
                ...testInvoices.invoice1,
                status: 'Pending',
                dueDate: '2024-02-15',
                createdAt: '2024-01-15'
              }
            ]
          })
        });
      } else if (route.request().method() === 'POST') {
        await route.fulfill({
          status: 201,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              id: 'inv-002',
              invoiceNumber: 'INV-2024-002',
              ...JSON.parse(route.request().postData() || '{}'),
              status: 'Pending',
              createdAt: new Date().toISOString()
            }
          })
        });
      }
    });

    await this.page.route('**/api/v1/billing/payments', async route => {
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            id: 'pay-001',
            ...JSON.parse(route.request().postData() || '{}'),
            timestamp: new Date().toISOString()
          }
        })
      });
    });
  }

  /**
   * Setup inventory API mocks
   */
  async setupInventoryMocks() {
    await this.page.route('**/api/v1/inventory/items', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: [
            {
              id: 'item-001',
              name: 'Aspirin 100mg',
              category: 'Medicine',
              currentQuantity: 500,
              unit: 'tablets',
              reorderLevel: 100,
              unitPrice: 0.25
            },
            {
              id: 'item-002',
              name: 'Surgical Gloves',
              category: 'Supply',
              currentQuantity: 50,
              unit: 'pairs',
              reorderLevel: 200,
              unitPrice: 0.50,
              isLowStock: true
            }
          ]
        })
      });
    });

    await this.page.route('**/api/v1/inventory/alerts/expiry', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: [
            {
              id: 'exp-001',
              itemName: 'Insulin Vials',
              batchNumber: 'BATCH-001',
              expiryDate: '2024-02-01',
              quantity: 25,
              daysUntilExpiry: 15,
              severity: 'Critical'
            }
          ]
        })
      });
    });
  }

  /**
   * Setup AI features API mocks
   */
  async setupAIMocks() {
    await this.page.route('**/api/v1/ai/recommendations', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockApiResponses.aiRecommendations)
      });
    });

    await this.page.route('**/api/v1/ai/query', async route => {
      const query = JSON.parse(route.request().postData() || '{}').query;
      
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            query,
            response: `Based on your query "${query}", here are the insights: The current metrics show positive trends across all key indicators.`,
            confidence: 0.92,
            sources: ['Dashboard KPIs', 'Patient Records', 'Billing Data']
          }
        })
      });
    });

    await this.page.route('**/api/v1/ai/predictions/patient-inflow', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            predictions: [
              { date: '2024-01-16', predicted: 45, confidence: 0.85 },
              { date: '2024-01-17', predicted: 52, confidence: 0.82 },
              { date: '2024-01-18', predicted: 38, confidence: 0.88 }
            ],
            modelVersion: 'v1.2.0',
            generatedAt: new Date().toISOString()
          }
        })
      });
    });
  }
}