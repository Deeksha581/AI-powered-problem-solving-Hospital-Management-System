import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import authReducer, {
  loginStart,
  loginSuccess,
  loginFailure,
  logout,
  refreshTokenSuccess,
  User,
} from '../authSlice';

describe('authSlice', () => {
  beforeEach(() => {
    if (typeof localStorage !== 'undefined') {
      localStorage.clear();
    }
  });

  afterEach(() => {
    if (typeof localStorage !== 'undefined') {
      localStorage.clear();
    }
  });

  const mockUser: User = {
    userId: 'user123',
    email: 'test@example.com',
    role: 'Doctor',
    tenantId: 'tenant123',
    firstName: 'John',
    lastName: 'Doe',
  };

  const mockToken = 'mock-jwt-token';
  const mockRefreshToken = 'mock-refresh-token';

  it('should handle initial state', () => {
    const state = authReducer(undefined, { type: 'unknown' });
    expect(state.user).toBeNull();
    expect(state.token).toBeNull();
    expect(state.isAuthenticated).toBe(false);
    expect(state.loading).toBe(false);
    expect(state.error).toBeNull();
  });

  it('should handle loginStart', () => {
    const state = authReducer(undefined, loginStart());
    expect(state.loading).toBe(true);
    expect(state.error).toBeNull();
  });

  it('should handle loginSuccess', () => {
    const state = authReducer(
      undefined,
      loginSuccess({
        user: mockUser,
        token: mockToken,
        refreshToken: mockRefreshToken,
      })
    );

    expect(state.loading).toBe(false);
    expect(state.isAuthenticated).toBe(true);
    expect(state.user).toEqual(mockUser);
    expect(state.token).toBe(mockToken);
    expect(state.refreshToken).toBe(mockRefreshToken);
    expect(state.error).toBeNull();

    // Check localStorage (if available)
    if (typeof localStorage !== 'undefined') {
      expect(localStorage.getItem('token')).toBe(mockToken);
      expect(localStorage.getItem('refreshToken')).toBe(mockRefreshToken);
      expect(localStorage.getItem('user')).toBe(JSON.stringify(mockUser));
    }
  });

  it('should handle loginFailure', () => {
    const errorMessage = 'Invalid credentials';
    const state = authReducer(undefined, loginFailure(errorMessage));

    expect(state.loading).toBe(false);
    expect(state.isAuthenticated).toBe(false);
    expect(state.user).toBeNull();
    expect(state.token).toBeNull();
    expect(state.error).toBe(errorMessage);
  });

  it('should handle logout', () => {
    // First login
    let state = authReducer(
      undefined,
      loginSuccess({
        user: mockUser,
        token: mockToken,
        refreshToken: mockRefreshToken,
      })
    );

    // Then logout
    state = authReducer(state, logout());

    expect(state.user).toBeNull();
    expect(state.token).toBeNull();
    expect(state.refreshToken).toBeNull();
    expect(state.isAuthenticated).toBe(false);
    expect(state.error).toBeNull();

    // Check localStorage is cleared (if available)
    if (typeof localStorage !== 'undefined') {
      expect(localStorage.getItem('token')).toBeNull();
      expect(localStorage.getItem('refreshToken')).toBeNull();
      expect(localStorage.getItem('user')).toBeNull();
    }
  });

  it('should handle refreshTokenSuccess', () => {
    const newToken = 'new-jwt-token';
    const newRefreshToken = 'new-refresh-token';

    // First login
    let state = authReducer(
      undefined,
      loginSuccess({
        user: mockUser,
        token: mockToken,
        refreshToken: mockRefreshToken,
      })
    );

    // Then refresh token
    state = authReducer(
      state,
      refreshTokenSuccess({
        token: newToken,
        refreshToken: newRefreshToken,
      })
    );

    expect(state.token).toBe(newToken);
    expect(state.refreshToken).toBe(newRefreshToken);
    expect(state.user).toEqual(mockUser); // User should remain the same

    // Check localStorage is updated (if available)
    if (typeof localStorage !== 'undefined') {
      expect(localStorage.getItem('token')).toBe(newToken);
      expect(localStorage.getItem('refreshToken')).toBe(newRefreshToken);
    }
  });
});
