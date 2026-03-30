/**
 * End-to-End Tests: AI Recommendation Acceptance Flow
 * 
 * Tests the complete AI recommendation workflow including:
 * - Viewing AI recommendations
 * - Accepting/rejecting recommendations
 * - Natural language queries
 * - AI-generated reports
 * - Disclaimer acknowledgment
 */

import { test, expect } from '@playwright/test';
import { AuthHelper } from './utils/auth-helper';
import { ApiMock } from './utils/api-mock';
import { testAIQueries } from './fixtures/test-data';

test.describe('AI Recommendation Acceptance Flow', () => {
  let authHelper: AuthHelper;
  let apiMock: ApiMock;

  test.beforeEach(async ({ page }) => {
    authHelper = new AuthHelper(page);
    apiMock = new ApiMock(page);
    
    // Setup API mocks
    await apiMock.setupAllMocks();
    
    // Login as admin
    await authHelper.login('admin');
  });

  test('should display AI disclaimer on first access', async ({ page }) => {
    // Mock first-time AI access
    await page.route('**/api/v1/ai/disclaimer-status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: { acknowledged: false }
        })
      });
    });

    await page.goto('/ai/recommendations');

    // Verify disclaimer modal is displayed
    await expect(page.locator('[data-testid="ai-disclaimer-modal"]')).toBeVisible();
    await expect(page.locator('[data-testid="disclaimer-title"]')).toContainText('AI Recommendations Disclaimer');
    await expect(page.locator('[data-testid="disclaimer-content"]')).toContainText('AI provides operational recommendations only');
    await expect(page.locator('[data-testid="disclaimer-content"]')).toContainText('not medical diagnosis');
    await expect(page.locator('[data-testid="disclaimer-content"]')).toContainText('human oversight');

    // Verify acknowledgment is required
    await expect(page.locator('[data-testid="acknowledge-button"]')).toBeDisabled();
    
    // Check acknowledgment checkbox
    await page.check('[data-testid="acknowledge-checkbox"]');
    await expect(page.locator('[data-testid="acknowledge-button"]')).toBeEnabled();

    // Mock disclaimer acknowledgment
    await page.route('**/api/v1/ai/disclaimer-acknowledge', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ success: true })
      });
    });

    // Acknowledge disclaimer
    await page.click('[data-testid="acknowledge-button"]');

    // Verify modal closes and recommendations page loads
    await expect(page.locator('[data-testid="ai-disclaimer-modal"]')).not.toBeVisible();
    await expect(page.locator('[data-testid="recommendations-list"]')).toBeVisible();
  });

  test('should display AI recommendations list', async ({ page }) => {
    // Mock acknowledged disclaimer
    await page.route('**/api/v1/ai/disclaimer-status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: { acknowledged: true }
        })
      });
    });

    await page.goto('/ai/recommendations');

    // Verify recommendations list is displayed
    await expect(page.locator('[data-testid="recommendations-list"]')).toBeVisible();
    await expect(page.locator('[data-testid="recommendation-item"]')).toHaveCount(1);

    // Verify recommendation details
    await expect(page.locator('[data-testid="recommendation-title"]')).toContainText('Increase nursing staff for night shift');
    await expect(page.locator('[data-testid="recommendation-description"]')).toContainText('Based on patient inflow predictions');
    await expect(page.locator('[data-testid="recommendation-priority"]')).toContainText('High');
    await expect(page.locator('[data-testid="recommendation-confidence"]')).toContainText('85%');

    // Verify AI badge is displayed
    await expect(page.locator('[data-testid="ai-generated-badge"]')).toBeVisible();
    await expect(page.locator('[data-testid="ai-generated-badge"]')).toContainText('AI Generated');

    // Test filtering by priority
    await page.selectOption('[data-testid="priority-filter"]', 'High');
    await expect(page.locator('[data-testid="recommendation-item"]')).toHaveCount(1);

    await page.selectOption('[data-testid="priority-filter"]', 'Low');
    await expect(page.locator('[data-testid="recommendation-item"]')).toHaveCount(0);
    await expect(page.locator('[data-testid="no-recommendations-message"]')).toBeVisible();
  });

  test('should accept AI recommendation', async ({ page }) => {
    await page.goto('/ai/recommendations');

    // Click on recommendation to view details
    await page.click('[data-testid="recommendation-item"]');

    // Verify recommendation details modal
    await expect(page.locator('[data-testid="recommendation-modal"]')).toBeVisible();
    await expect(page.locator('[data-testid="recommendation-details"]')).toBeVisible();

    // Verify AI disclaimer in modal
    await expect(page.locator('[data-testid="modal-ai-disclaimer"]')).toBeVisible();
    await expect(page.locator('[data-testid="modal-ai-disclaimer"]')).toContainText('This recommendation requires human review');

    // Accept recommendation
    await page.fill('[data-testid="acceptance-notes"]', 'Approved - will implement in next shift schedule');
    
    // Mock recommendation acceptance
    await page.route('**/api/v1/ai/recommendations/rec-001/accept', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            id: 'rec-001',
            status: 'Accepted',
            acceptedBy: 'user-123',
            acceptedAt: new Date().toISOString(),
            notes: 'Approved - will implement in next shift schedule'
          }
        })
      });
    });

    await page.click('[data-testid="accept-recommendation-button"]');

    // Verify success message
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="success-message"]')).toContainText('Recommendation accepted successfully');

    // Verify recommendation status updated
    await expect(page.locator('[data-testid="recommendation-status"]')).toContainText('Accepted');
    await expect(page.locator('[data-testid="acceptance-notes"]')).toContainText('Approved - will implement in next shift schedule');
  });

  test('should reject AI recommendation', async ({ page }) => {
    await page.goto('/ai/recommendations');

    // Click on recommendation
    await page.click('[data-testid="recommendation-item"]');

    // Reject recommendation
    await page.fill('[data-testid="rejection-reason"]', 'Current staffing levels are adequate based on recent analysis');
    
    // Mock recommendation rejection
    await page.route('**/api/v1/ai/recommendations/rec-001/reject', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            id: 'rec-001',
            status: 'Rejected',
            rejectedBy: 'user-123',
            rejectedAt: new Date().toISOString(),
            rejectionReason: 'Current staffing levels are adequate based on recent analysis'
          }
        })
      });
    });

    await page.click('[data-testid="reject-recommendation-button"]');

    // Verify success message
    await expect(page.locator('[data-testid="success-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="success-message"]')).toContainText('Recommendation rejected');

    // Verify recommendation status updated
    await expect(page.locator('[data-testid="recommendation-status"]')).toContainText('Rejected');
  });

  test('should provide feedback on AI recommendation quality', async ({ page }) => {
    await page.goto('/ai/recommendations');
    await page.click('[data-testid="recommendation-item"]');

    // Accept recommendation first
    await page.click('[data-testid="accept-recommendation-button"]');

    // Provide feedback
    await page.click('[data-testid="provide-feedback-button"]');
    await expect(page.locator('[data-testid="feedback-form"]')).toBeVisible();

    // Rate recommendation
    await page.click('[data-testid="rating-4"]'); // 4 out of 5 stars
    await page.fill('[data-testid="feedback-comments"]', 'Good recommendation, helped optimize staffing');

    // Mock feedback submission
    await page.route('**/api/v1/ai/recommendations/rec-001/feedback', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ success: true })
      });
    });

    await page.click('[data-testid="submit-feedback-button"]');

    // Verify success
    await expect(page.locator('[data-testid="success-message"]')).toContainText('Feedback submitted successfully');
    await expect(page.locator('[data-testid="feedback-submitted"]')).toBeVisible();
  });

  test('should handle natural language queries', async ({ page }) => {
    await page.goto('/ai/query');

    // Verify NL query interface
    await expect(page.locator('[data-testid="query-interface"]')).toBeVisible();
    await expect(page.locator('[data-testid="ai-disclaimer-banner"]')).toBeVisible();

    // Test sample queries
    await expect(page.locator('[data-testid="sample-queries"]')).toBeVisible();
    await expect(page.locator('[data-testid="sample-query"]')).toHaveCount(5);

    // Click on sample query
    await page.click('[data-testid="sample-query"]');
    await expect(page.locator('[data-testid="query-input"]')).toHaveValue('What is the current bed occupancy rate?');

    // Submit query
    await page.click('[data-testid="submit-query-button"]');

    // Verify loading state
    await expect(page.locator('[data-testid="query-loading"]')).toBeVisible();

    // Verify response
    await expect(page.locator('[data-testid="query-response"]')).toBeVisible();
    await expect(page.locator('[data-testid="ai-response-badge"]')).toBeVisible();
    await expect(page.locator('[data-testid="response-content"]')).toContainText('Based on your query');
    await expect(page.locator('[data-testid="confidence-score"]')).toContainText('92%');

    // Verify sources
    await expect(page.locator('[data-testid="response-sources"]')).toBeVisible();
    await expect(page.locator('[data-testid="source-item"]')).toHaveCount(3);

    // Test custom query
    await page.fill('[data-testid="query-input"]', 'How many patients were discharged this week?');
    await page.click('[data-testid="submit-query-button"]');

    // Verify new response
    await expect(page.locator('[data-testid="query-response"]')).toBeVisible();
    await expect(page.locator('[data-testid="response-content"]')).toContainText('How many patients were discharged this week?');
  });

  test('should display AI-generated reports', async ({ page }) => {
    await page.goto('/ai/reports');

    // Verify reports interface
    await expect(page.locator('[data-testid="reports-interface"]')).toBeVisible();
    await expect(page.locator('[data-testid="ai-disclaimer-banner"]')).toBeVisible();

    // Generate weekly report
    await page.click('[data-testid="generate-weekly-report-button"]');

    // Mock report generation
    await page.route('**/api/v1/ai/reports/weekly', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            reportId: 'report-001',
            title: 'Weekly Operational Report',
            generatedAt: new Date().toISOString(),
            content: {
              summary: 'Hospital operations showed positive trends this week with 15% increase in patient satisfaction.',
              kpis: {
                bedOccupancy: 78.5,
                patientSatisfaction: 4.2,
                averageWaitTime: 25
              },
              recommendations: [
                'Consider increasing evening shift staffing',
                'Review discharge process efficiency'
              ],
              anomalies: [
                'Unusual spike in emergency admissions on Tuesday'
              ]
            },
            aiGenerated: true
          }
        })
      });
    });

    // Verify loading state
    await expect(page.locator('[data-testid="report-loading"]')).toBeVisible();

    // Verify generated report
    await expect(page.locator('[data-testid="generated-report"]')).toBeVisible();
    await expect(page.locator('[data-testid="ai-generated-badge"]')).toBeVisible();
    await expect(page.locator('[data-testid="report-title"]')).toContainText('Weekly Operational Report');
    await expect(page.locator('[data-testid="report-summary"]')).toContainText('positive trends this week');

    // Verify KPIs section
    await expect(page.locator('[data-testid="report-kpis"]')).toBeVisible();
    await expect(page.locator('[data-testid="bed-occupancy-kpi"]')).toContainText('78.5%');
    await expect(page.locator('[data-testid="satisfaction-kpi"]')).toContainText('4.2');

    // Verify recommendations section
    await expect(page.locator('[data-testid="report-recommendations"]')).toBeVisible();
    await expect(page.locator('[data-testid="recommendation-item"]')).toHaveCount(2);

    // Verify anomalies section
    await expect(page.locator('[data-testid="report-anomalies"]')).toBeVisible();
    await expect(page.locator('[data-testid="anomaly-item"]')).toHaveCount(1);

    // Download report
    await page.click('[data-testid="download-report-button"]');
    
    const downloadPromise = page.waitForEvent('download');
    await page.click('[data-testid="download-pdf-button"]');
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toContain('weekly-operational-report');
  });

  test('should handle AI service errors gracefully', async ({ page }) => {
    // Mock AI service error
    await page.route('**/api/v1/ai/**', async route => {
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({
          success: false,
          error: {
            code: 'AI_SERVICE_UNAVAILABLE',
            message: 'AI service is temporarily unavailable'
          }
        })
      });
    });

    await page.goto('/ai/recommendations');

    // Verify error message
    await expect(page.locator('[data-testid="ai-error-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="ai-error-message"]')).toContainText('AI service is temporarily unavailable');

    // Verify retry button
    await expect(page.locator('[data-testid="retry-button"]')).toBeVisible();

    // Test retry functionality
    await page.click('[data-testid="retry-button"]');
    await expect(page.locator('[data-testid="loading-spinner"]')).toBeVisible();
  });

  test('should track AI recommendation usage analytics', async ({ page }) => {
    await page.goto('/ai/recommendations');

    // Mock analytics tracking
    let analyticsEvents: any[] = [];
    await page.route('**/api/v1/analytics/events', async route => {
      const event = JSON.parse(route.request().postData() || '{}');
      analyticsEvents.push(event);
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ success: true })
      });
    });

    // View recommendation (should track view event)
    await page.click('[data-testid="recommendation-item"]');

    // Accept recommendation (should track acceptance event)
    await page.click('[data-testid="accept-recommendation-button"]');

    // Verify analytics events were sent
    expect(analyticsEvents).toHaveLength(2);
    expect(analyticsEvents[0].eventType).toBe('ai_recommendation_viewed');
    expect(analyticsEvents[1].eventType).toBe('ai_recommendation_accepted');
  });
});