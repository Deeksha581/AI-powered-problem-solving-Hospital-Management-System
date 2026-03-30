/**
 * End-to-End Tests: Patient Record Management Flow
 * 
 * Tests the complete patient management workflow including:
 * - Viewing patient records
 * - Updating patient information
 * - Accessing treatment history
 * - Viewing lab reports
 * - Generating discharge summaries
 */

import { test, expect } from '@playwright/test';
import { AuthHelper } from './utils/auth-helper';
import { ApiMock } from './utils/api-mock';
import { testPatients } from './fixtures/test-data';

test.describe('Patient Record Management Flow', () => {
  let authHelper: AuthHelper;
  let apiMock: ApiMock;

  test.beforeEach(async ({ page }) => {
    authHelper = new AuthHelper(page);
    apiMock = new ApiMock(page);
    
    // Setup API mocks
    await apiMock.setupAllMocks();
    
    // Login as doctor
    await authHelper.login('doctor');
  });

  test('should display patient list and allow search', async ({ page }) => {
    await page.goto('/doctor/patients');

    // Verify patient list is displayed
    await expect(page.locator('[data-testid="patient-list"]')).toBeVisible();
    await expect(page.locator('[data-testid="patient-card"]')).toHaveCount(2);

    // Verify patient information is displayed
    await expect(page.locator('[data-testid="patient-name"]').first()).toContainText('John Doe');
    await expect(page.locator('[data-testid="patient-id"]').first()).toContainText('PAT-001');

    // Test search functionality
    await page.fill('[data-testid="patient-search"]', 'Jane');
    await expect(page.locator('[data-testid="patient-card"]')).toHaveCount(1);
    await expect(page.locator('[data-testid="patient-name"]')).toContainText('Jane Smith');

    // Clear search
    await page.fill('[data-testid="patient-search"]', '');
    await expect(page.locator('[data-testid="patient-card"]')).toHaveCount(2);
  });

  test('should view detailed patient record', async ({ page }) => {
    await page.goto('/doctor/patients');

    // Click on first patient
    await page.click('[data-testid="patient-card"]');

    // Verify patient details page
    await expect(page).toHaveURL(/\/doctor\/patients\/PAT-001/);
    await expect(page.locator('[data-testid="patient-header"]')).toBeVisible();
    await expect(page.locator('[data-testid="patient-name"]')).toContainText('John Doe');
    await expect(page.locator('[data-testid="patient-dob"]')).toContainText('1985-06-15');
    await expect(page.locator('[data-testid="patient-gender"]')).toContainText('Male');

    // Verify contact information
    await expect(page.locator('[data-testid="patient-phone"]')).toContainText('+1-555-0123');
    await expect(page.locator('[data-testid="patient-email"]')).toContainText('john.doe@email.com');

    // Verify address information
    await expect(page.locator('[data-testid="patient-address"]')).toContainText('123 Main St');
    await expect(page.locator('[data-testid="patient-city"]')).toContainText('Anytown, CA 12345');
  });

  test('should update patient information', async ({ page }) => {
    await page.goto('/doctor/patients/PAT-001');

    // Click edit button
    await page.click('[data-testid="edit-patient-button"]');

    // Verify edit form is displayed
    await expect(page.locator('[data-testid="patient-edit-form"]')).toBeVisible();

    // Update phone number
    await page.fill('[data-testid="phone-input"]', '+1-555-9999');

    // Update address
    await page.fill('[data-testid="street-input"]', '456 New Street');

    // Mock update API call
    await page.route('**/api/v1/patients/PAT-001', async route => {
      if (route.request().method() === 'PUT') {
        const updatedData = JSON.parse(route.request().postData() || '{}');
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              ...testPatients.patient1,
              ...updatedData,
              updatedAt: new Date().toISOString()
            }
          })
        });
      }
    });

    // Save changes
    await page.click('[data-testid="save-patient-button"]');

    // Verify success message
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="success-message"]')).toContainText('Patient information updated successfully');

    // Verify updated information is displayed
    await expect(page.locator('[data-testid="patient-phone"]')).toContainText('+1-555-9999');
    await expect(page.locator('[data-testid="patient-address"]')).toContainText('456 New Street');
  });

  test('should view treatment history', async ({ page }) => {
    await page.goto('/doctor/patients/PAT-001');

    // Click on treatments tab
    await page.click('[data-testid="treatments-tab"]');

    // Verify treatments section is displayed
    await expect(page.locator('[data-testid="treatments-section"]')).toBeVisible();
    await expect(page.locator('[data-testid="treatment-item"]')).toHaveCount(1);

    // Verify treatment details
    await expect(page.locator('[data-testid="treatment-date"]')).toContainText('2024-01-15');
    await expect(page.locator('[data-testid="treatment-diagnosis"]')).toContainText('Hypertension');
    await expect(page.locator('[data-testid="treatment-medications"]')).toContainText('Lisinopril 10mg');
    await expect(page.locator('[data-testid="treatment-doctor"]')).toContainText('Dr. Smith');

    // Test adding new treatment
    await page.click('[data-testid="add-treatment-button"]');
    await expect(page.locator('[data-testid="treatment-form"]')).toBeVisible();

    // Fill treatment form
    await page.fill('[data-testid="diagnosis-input"]', 'Diabetes Type 2');
    await page.fill('[data-testid="medications-input"]', 'Metformin 500mg');
    await page.fill('[data-testid="notes-input"]', 'Patient responding well to treatment');

    // Mock add treatment API
    await page.route('**/api/v1/patients/PAT-001/treatments', async route => {
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            id: 'treat-002',
            patientId: 'PAT-001',
            date: new Date().toISOString().split('T')[0],
            diagnosis: 'Diabetes Type 2',
            medications: ['Metformin 500mg'],
            notes: 'Patient responding well to treatment',
            doctor: 'Dr. Test Doctor'
          }
        })
      });
    });

    // Save treatment
    await page.click('[data-testid="save-treatment-button"]');

    // Verify success and new treatment appears
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="treatment-item"]')).toHaveCount(2);
  });

  test('should view lab reports', async ({ page }) => {
    await page.goto('/doctor/patients/PAT-001');

    // Click on lab reports tab
    await page.click('[data-testid="lab-reports-tab"]');

    // Verify lab reports section is displayed
    await expect(page.locator('[data-testid="lab-reports-section"]')).toBeVisible();
    await expect(page.locator('[data-testid="lab-report-item"]')).toHaveCount(1);

    // Verify lab report details
    await expect(page.locator('[data-testid="lab-report-date"]')).toContainText('2024-01-14');
    await expect(page.locator('[data-testid="lab-report-type"]')).toContainText('Blood Panel');

    // Click to view detailed results
    await page.click('[data-testid="view-lab-results-button"]');
    await expect(page.locator('[data-testid="lab-results-modal"]')).toBeVisible();

    // Verify lab results
    await expect(page.locator('[data-testid="lab-result-hemoglobin"]')).toContainText('14.2 g/dL');
    await expect(page.locator('[data-testid="lab-result-glucose"]')).toContainText('95 mg/dL');

    // Verify normal values are marked
    await expect(page.locator('[data-testid="lab-result-hemoglobin"] [data-testid="normal-indicator"]')).toBeVisible();
    await expect(page.locator('[data-testid="lab-result-glucose"] [data-testid="normal-indicator"]')).toBeVisible();

    // Close modal
    await page.click('[data-testid="close-modal-button"]');
    await expect(page.locator('[data-testid="lab-results-modal"]')).not.toBeVisible();
  });

  test('should generate discharge summary', async ({ page }) => {
    await page.goto('/doctor/patients/PAT-001');

    // Click generate discharge summary button
    await page.click('[data-testid="generate-discharge-summary-button"]');

    // Mock AI discharge summary generation
    await page.route('**/api/v1/patients/PAT-001/discharge-summary', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            summary: `DISCHARGE SUMMARY

Patient: John Doe (PAT-001)
Admission Date: 2024-01-10
Discharge Date: 2024-01-15

DIAGNOSIS:
Primary: Hypertension
Secondary: None

TREATMENT PROVIDED:
- Blood pressure monitoring
- Medication management
- Lifestyle counseling

MEDICATIONS PRESCRIBED:
- Lisinopril 10mg daily

FOLLOW-UP INSTRUCTIONS:
- Return in 2 weeks for blood pressure check
- Continue prescribed medications
- Monitor blood pressure at home

DISCHARGE CONDITION: Stable

Generated by AI Assistant - Please review and edit as needed.`,
            generatedAt: new Date().toISOString(),
            aiGenerated: true
          }
        })
      });
    });

    // Verify discharge summary modal appears
    await expect(page.locator('[data-testid="discharge-summary-modal"]')).toBeVisible();
    await expect(page.locator('[data-testid="ai-disclaimer"]')).toBeVisible();
    await expect(page.locator('[data-testid="ai-disclaimer"]')).toContainText('AI-generated content requires doctor review');

    // Verify summary content
    await expect(page.locator('[data-testid="discharge-summary-content"]')).toContainText('John Doe (PAT-001)');
    await expect(page.locator('[data-testid="discharge-summary-content"]')).toContainText('Hypertension');
    await expect(page.locator('[data-testid="discharge-summary-content"]')).toContainText('Lisinopril 10mg');

    // Edit summary
    await page.click('[data-testid="edit-summary-button"]');
    await page.fill('[data-testid="summary-editor"]', 'Updated discharge summary content');

    // Save summary
    await page.click('[data-testid="save-summary-button"]');

    // Verify success message
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="success-message"]')).toContainText('Discharge summary saved successfully');
  });

  test('should handle patient record access permissions', async ({ page }) => {
    // Logout and login as billing staff
    await authHelper.logout();
    await authHelper.login('billing');

    // Try to access patient record
    await page.goto('/doctor/patients/PAT-001');

    // Should be redirected or show access denied
    await expect(page.locator('[data-testid="access-denied"]')).toBeVisible();
    await expect(page.locator('[data-testid="access-denied"]')).toContainText('You do not have permission to access patient records');
  });
});