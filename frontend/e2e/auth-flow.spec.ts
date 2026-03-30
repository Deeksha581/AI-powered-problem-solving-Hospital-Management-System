/**
 * End-to-End Tests: Authentication Flow
 * 
 * Tests the complete authentication flow including:
 * - User login with valid credentials
 * - Login validation and error handling
 * - Session management and token refresh
 * - User logout
 */

import { test, expect } from '@playwright/test';
import { AuthHelper } from './utils/auth-helper';
import { ApiMock } from './utils/api-mock';
import { testUsers } from './fixtures/test-data';

test.describe('Authentication Flow', () => {
  let authHelper: AuthHelper;
  let apiMock: ApiMock;

  test.beforeEach(async ({ page }) => {
    authHelper = new AuthHelper(page);
    apiMock = new ApiMock(page);
    
    // Setup API mocks
    await apiMock.setupAuthMocks();
    await apiMock.setupDashboardMocks();
  });

  test('should successfully login with valid credentials', async ({ page }) => {
    await page.goto('/login');

    // Verify login page is displayed
    await expect(page.locator('[data-testid="login-form"]')).toBeVisible();
    await expect(page.locator('h1')).toContainText('Hospital Management System');

    // Fill in valid credentials
    await page.fill('[data-testid="email-input"]', testUsers.admin.email);
    await page.fill('[data-testid="password-input"]', testUsers.admin.password);

    // Submit login form
    await page.click('[data-testid="login-button"]');

    // Verify successful login
    await expect(page).toHaveURL(/\/dashboard/);
    await expect(page.locator('[data-testid="user-menu"]')).toBeVisible();
    await expect(page.locator('[data-testid="user-name"]')).toContainText('Test User');
  });

  test('should show error for invalid credentials', async ({ page }) => {
    // Mock failed login
    await page.route('**/api/v1/auth/login', async route => {
      await route.fulfill({
        status: 401,
        contentType: 'application/json',
        body: JSON.stringify({
          success: false,
          error: {
            code: 'INVALID_CREDENTIALS',
            message: 'Invalid email or password'
          }
        })
      });
    });

    await page.goto('/login');

    // Fill in invalid credentials
    await page.fill('[data-testid="email-input"]', 'invalid@email.com');
    await page.fill('[data-testid="password-input"]', 'wrongpassword');

    // Submit login form
    await page.click('[data-testid="login-button"]');

    // Verify error message is displayed
    await expect(page.locator('[data-testid="error-message"]')).toBeVisible();
    await expect(page.locator('[data-testid="error-message"]')).toContainText('Invalid email or password');

    // Verify user stays on login page
    await expect(page).toHaveURL(/\/login/);
  });

  test('should validate required fields', async ({ page }) => {
    await page.goto('/login');

    // Try to submit without filling fields
    await page.click('[data-testid="login-button"]');

    // Verify validation errors
    await expect(page.locator('[data-testid="email-error"]')).toBeVisible();
    await expect(page.locator('[data-testid="password-error"]')).toBeVisible();

    // Fill only email
    await page.fill('[data-testid="email-input"]', testUsers.admin.email);
    await page.click('[data-testid="login-button"]');

    // Verify password is still required
    await expect(page.locator('[data-testid="password-error"]')).toBeVisible();
    await expect(page.locator('[data-testid="email-error"]')).not.toBeVisible();
  });

  test('should successfully logout user', async ({ page }) => {
    // Login first
    await authHelper.login('admin');

    // Verify user is logged in
    await expect(page.locator('[data-testid="user-menu"]')).toBeVisible();

    // Logout
    await authHelper.logout();

    // Verify user is redirected to login page
    await expect(page).toHaveURL(/\/login/);
    await expect(page.locator('[data-testid="login-form"]')).toBeVisible();
  });

  test('should handle session expiration', async ({ page }) => {
    // Login first
    await authHelper.login('admin');

    // Mock expired token response
    await page.route('**/api/v1/**', async route => {
      if (route.request().headers()['authorization']) {
        await route.fulfill({
          status: 401,
          contentType: 'application/json',
          body: JSON.stringify({
            success: false,
            error: {
              code: 'TOKEN_EXPIRED',
              message: 'Token has expired'
            }
          })
        });
      } else {
        await route.continue();
      }
    });

    // Try to navigate to a protected page
    await page.goto('/admin/users');

    // Should be redirected to login due to expired token
    await expect(page).toHaveURL(/\/login/);
    await expect(page.locator('[data-testid="error-message"]')).toContainText('Session expired');
  });

  test('should redirect to intended page after login', async ({ page }) => {
    // Try to access protected page without login
    await page.goto('/admin/users');

    // Should be redirected to login
    await expect(page).toHaveURL(/\/login/);

    // Login
    await page.fill('[data-testid="email-input"]', testUsers.admin.email);
    await page.fill('[data-testid="password-input"]', testUsers.admin.password);
    await page.click('[data-testid="login-button"]');

    // Should be redirected to originally intended page
    await expect(page).toHaveURL(/\/admin\/users/);
  });

  test('should handle different user roles', async ({ page }) => {
    const roles = ['admin', 'doctor', 'billing'] as const;

    for (const role of roles) {
      // Setup role-specific mock
      await page.route('**/api/v1/auth/login', async route => {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            success: true,
            data: {
              token: 'mock-jwt-token',
              user: {
                id: `user-${role}`,
                email: testUsers[role].email,
                role: testUsers[role].role,
                firstName: testUsers[role].firstName,
                lastName: testUsers[role].lastName
              }
            }
          })
        });
      });

      await page.goto('/login');
      await page.fill('[data-testid="email-input"]', testUsers[role].email);
      await page.fill('[data-testid="password-input"]', testUsers[role].password);
      await page.click('[data-testid="login-button"]');

      // Verify role-specific dashboard access
      await expect(page).toHaveURL(/\/dashboard/);
      await expect(page.locator('[data-testid="user-role"]')).toContainText(testUsers[role].role);

      // Logout for next iteration
      await authHelper.logout();
    }
  });
});