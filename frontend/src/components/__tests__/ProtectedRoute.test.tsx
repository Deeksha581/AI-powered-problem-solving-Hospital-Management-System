import { describe, it, expect, vi } from 'vitest';
import { screen } from '@testing-library/react';
import { renderWithProviders } from '../../test/utils';
import ProtectedRoute from '../ProtectedRoute';
import { User } from '@/store/slices/authSlice';

// Mock useNavigate
const mockNavigate = vi.fn();
vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual('react-router-dom');
  return {
    ...actual,
    useNavigate: () => mockNavigate,
    Navigate: ({ to }: { to: string }) => <div>Redirected to {to}</div>,
  };
});

describe('ProtectedRoute', () => {
  const mockUser: User = {
    userId: 'user123',
    email: 'test@example.com',
    role: 'Doctor',
    tenantId: 'tenant123',
    firstName: 'John',
    lastName: 'Doe',
  };

  it('should redirect to login when not authenticated', () => {
    renderWithProviders(
      <ProtectedRoute>
        <div>Protected Content</div>
      </ProtectedRoute>,
      {
        preloadedState: {
          auth: {
            user: null,
            token: null,
            refreshToken: null,
            isAuthenticated: false,
            loading: false,
            error: null,
          },
        },
      }
    );

    expect(screen.getByText('Redirected to /login')).toBeInTheDocument();
    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument();
  });

  it('should render children when authenticated', () => {
    renderWithProviders(
      <ProtectedRoute>
        <div>Protected Content</div>
      </ProtectedRoute>,
      {
        preloadedState: {
          auth: {
            user: mockUser,
            token: 'mock-token',
            refreshToken: 'mock-refresh-token',
            isAuthenticated: true,
            loading: false,
            error: null,
          },
        },
      }
    );

    expect(screen.getByText('Protected Content')).toBeInTheDocument();
  });

  it('should show loading spinner when loading', () => {
    renderWithProviders(
      <ProtectedRoute>
        <div>Protected Content</div>
      </ProtectedRoute>,
      {
        preloadedState: {
          auth: {
            user: null,
            token: null,
            refreshToken: null,
            isAuthenticated: false,
            loading: true,
            error: null,
          },
        },
      }
    );

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument();
  });

  it('should allow access when user has required role', () => {
    renderWithProviders(
      <ProtectedRoute allowedRoles={['Doctor', 'Administrator']}>
        <div>Doctor Content</div>
      </ProtectedRoute>,
      {
        preloadedState: {
          auth: {
            user: mockUser,
            token: 'mock-token',
            refreshToken: 'mock-refresh-token',
            isAuthenticated: true,
            loading: false,
            error: null,
          },
        },
      }
    );

    expect(screen.getByText('Doctor Content')).toBeInTheDocument();
  });

  it('should deny access when user does not have required role', () => {
    renderWithProviders(
      <ProtectedRoute allowedRoles={['Administrator']}>
        <div>Admin Content</div>
      </ProtectedRoute>,
      {
        preloadedState: {
          auth: {
            user: mockUser, // User is a Doctor, not Administrator
            token: 'mock-token',
            refreshToken: 'mock-refresh-token',
            isAuthenticated: true,
            loading: false,
            error: null,
          },
        },
      }
    );

    expect(screen.getByText('Access Denied')).toBeInTheDocument();
    expect(screen.queryByText('Admin Content')).not.toBeInTheDocument();
  });

  it('should allow access to multiple roles', () => {
    const billingUser: User = {
      ...mockUser,
      role: 'Billing_Staff',
    };

    renderWithProviders(
      <ProtectedRoute allowedRoles={['Billing_Staff', 'Administrator']}>
        <div>Billing Content</div>
      </ProtectedRoute>,
      {
        preloadedState: {
          auth: {
            user: billingUser,
            token: 'mock-token',
            refreshToken: 'mock-refresh-token',
            isAuthenticated: true,
            loading: false,
            error: null,
          },
        },
      }
    );

    expect(screen.getByText('Billing Content')).toBeInTheDocument();
  });
});
