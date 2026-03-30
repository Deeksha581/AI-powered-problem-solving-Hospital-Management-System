/**
 * Authentication helper utilities for E2E tests
 */

import { Page, expect } from '@playwright/test';
import { testUsers } from '../fixtures/test-data';

export class AuthHelper {
  constructor(private page: Page) {}

  /**
   * Login with specified user credentials
   */
  async login(userType: keyof typeof testUsers = 'admin') {
    const user = testUsers[userType];
    
    await this.page.goto('/login');
    
    // Wait for login form to be visible
    await expect(this.page.locator('[data-testid="login-form"]')).toBeVisible();
    
    // Fill in credentials
    await this.page.fill('[data-testid="email-input"]', user.email);
    await this.page.fill('[data-testid="password-input"]', user.password);
    
    // Click login button
    await this.page.click('[data-testid="login-button"]');
    
    // Wait for successful login (redirect to dashboard)
    await expect(this.page).toHaveURL(/\/dashboard/);
    
    // Verify user is logged in by checking for user menu
    await expect(this.page.locator('[data-testid="user-menu"]')).toBeVisible();
  }

  /**
   * Logout current user
   */
  async logout() {
    // Click user menu
    await this.page.click('[data-testid="user-menu"]');
    
    // Click logout option
    await this.page.click('[data-testid="logout-button"]');
    
    // Wait for redirect to login page
    await expect(this.page).toHaveURL(/\/login/);
  }

  /**
   * Check if user is logged in
   */
  async isLoggedIn(): Promise<boolean> {
    try {
      await expect(this.page.locator('[data-testid="user-menu"]')).toBeVisible({ timeout: 5000 });
      return true;
    } catch {
      return false;
    }
  }

  /**
   * Setup mock authentication for testing
   */
  async setupMockAuth() {
    // Mock the authentication API calls
    await this.page.route('**/api/v1/auth/login', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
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
        })
      });
    });

    // Mock token validation
    await this.page.route('**/api/v1/auth/validate', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          success: true,
          data: {
            valid: true,
            user: {
              id: 'user-123',
              email: 'test@hospital.com',
              role: 'Administrator',
              firstName: 'Test',
              lastName: 'User'
            }
          }
        })
      });
    });
  }
}