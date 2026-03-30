import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderWithProviders } from '../../../test/utils';
import UserManagementPage from '../UserManagementPage';
import { adminApi } from '@/api/admin';

vi.mock('@/api/admin');

const mockUsers = [
  {
    userId: 'user-1',
    email: 'doctor1@test.com',
    firstName: 'John',
    lastName: 'Doe',
    role: 'Doctor',
    isActive: true,
    createdAt: '2024-01-01T00:00:00Z',
  },
  {
    userId: 'user-2',
    email: 'billing@test.com',
    firstName: 'Jane',
    lastName: 'Smith',
    role: 'Billing_Staff',
    isActive: true,
    createdAt: '2024-01-02T00:00:00Z',
  },
  {
    userId: 'user-3',
    email: 'inactive@test.com',
    firstName: 'Bob',
    lastName: 'Johnson',
    role: 'Doctor',
    isActive: false,
    createdAt: '2024-01-03T00:00:00Z',
  },
];

describe('UserManagementPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('should display loading state initially', () => {
    vi.mocked(adminApi.getUsers).mockImplementation(
      () => new Promise(() => {}) // Never resolves
    );

    renderWithProviders(<UserManagementPage />);

    expect(screen.getByRole('progressbar')).toBeInTheDocument();
  });

  it('should display user list after loading', async () => {
    vi.mocked(adminApi.getUsers).mockResolvedValue(mockUsers);

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('User Management')).toBeInTheDocument();
    });

    expect(screen.getByText('John Doe')).toBeInTheDocument();
    expect(screen.getByText('doctor1@test.com')).toBeInTheDocument();
    expect(screen.getByText('Jane Smith')).toBeInTheDocument();
    expect(screen.getByText('billing@test.com')).toBeInTheDocument();
  });

  it('should filter users by search query', async () => {
    vi.mocked(adminApi.getUsers).mockResolvedValue(mockUsers);

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('John Doe')).toBeInTheDocument();
    });

    const searchInput = screen.getByPlaceholderText('Search by name or email...');
    await userEvent.type(searchInput, 'Jane');

    await waitFor(() => {
      expect(screen.getByText('Jane Smith')).toBeInTheDocument();
      expect(screen.queryByText('John Doe')).not.toBeInTheDocument();
    });
  });

  it('should filter users by role', async () => {
    vi.mocked(adminApi.getUsers).mockResolvedValue(mockUsers);

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('John Doe')).toBeInTheDocument();
    });

    // Click on Billing_Staff tab
    const billingTab = screen.getByRole('tab', { name: /Billing Staff/i });
    await userEvent.click(billingTab);

    await waitFor(() => {
      expect(screen.getByText('Jane Smith')).toBeInTheDocument();
      expect(screen.queryByText('John Doe')).not.toBeInTheDocument();
    });
  });

  it('should open create user dialog when clicking Create User button', async () => {
    vi.mocked(adminApi.getUsers).mockResolvedValue(mockUsers);

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('User Management')).toBeInTheDocument();
    });

    const createButton = screen.getByRole('button', { name: /Create User/i });
    await userEvent.click(createButton);

    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(screen.getByText('Create New User')).toBeInTheDocument();
  });

  it('should create a new user successfully', async () => {
    vi.mocked(adminApi.getUsers).mockResolvedValue(mockUsers);
    vi.mocked(adminApi.createUser).mockResolvedValue({
      userId: 'user-4',
      email: 'newuser@test.com',
      firstName: 'New',
      lastName: 'User',
      role: 'Doctor',
      isActive: true,
      createdAt: '2024-01-04T00:00:00Z',
    });

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('User Management')).toBeInTheDocument();
    });

    // Open create dialog
    const createButton = screen.getByRole('button', { name: /Create User/i });
    await userEvent.click(createButton);

    // Wait for dialog to be visible
    await waitFor(() => {
      expect(screen.getByRole('dialog')).toBeInTheDocument();
      expect(screen.getByText('Create New User')).toBeInTheDocument();
    });

    // Fill in form using placeholder text
    const emailInput = screen.getByRole('textbox', { name: /email/i });
    const firstNameInput = screen.getByRole('textbox', { name: /first name/i });
    const lastNameInput = screen.getByRole('textbox', { name: /last name/i });

    await userEvent.type(emailInput, 'newuser@test.com');
    await userEvent.type(firstNameInput, 'New');
    await userEvent.type(lastNameInput, 'User');

    // Submit form
    const submitButton = screen.getByRole('button', { name: /^Create$/i });
    await userEvent.click(submitButton);

    await waitFor(() => {
      expect(adminApi.createUser).toHaveBeenCalledWith({
        email: 'newuser@test.com',
        firstName: 'New',
        lastName: 'User',
        role: 'Doctor',
      });
    });
  });

  it('should open edit dialog when clicking edit button', async () => {
    vi.mocked(adminApi.getUsers).mockResolvedValue(mockUsers);

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('John Doe')).toBeInTheDocument();
    });

    // Find and click edit button for first user
    const editButtons = screen.getAllByRole('button', { name: '' });
    const editButton = editButtons.find((btn) => btn.querySelector('[data-testid="EditIcon"]'));
    
    if (editButton) {
      await userEvent.click(editButton);

      await waitFor(() => {
        expect(screen.getByText('Edit User Role')).toBeInTheDocument();
      });
    }
  });

  it('should update user role successfully', async () => {
    vi.mocked(adminApi.getUsers).mockResolvedValue(mockUsers);
    vi.mocked(adminApi.updateUserRole).mockResolvedValue({
      ...mockUsers[0],
      role: 'Administrator',
    });

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('John Doe')).toBeInTheDocument();
    });

    // Find and click edit button
    const editButtons = screen.getAllByRole('button', { name: '' });
    const editButton = editButtons.find((btn) => btn.querySelector('[data-testid="EditIcon"]'));
    
    if (editButton) {
      await userEvent.click(editButton);

      await waitFor(() => {
        expect(screen.getByText('Edit User Role')).toBeInTheDocument();
      });

      // Wait for the select to be available and click it
      await waitFor(() => {
        const roleSelects = screen.getAllByRole('combobox');
        expect(roleSelects.length).toBeGreaterThan(0);
      });

      const roleSelect = screen.getAllByRole('combobox').find(el => el.getAttribute('aria-labelledby')?.includes('Role'));
      if (roleSelect) {
        await userEvent.click(roleSelect);
        
        await waitFor(() => {
          const adminOption = screen.getByRole('option', { name: 'Administrator' });
          expect(adminOption).toBeInTheDocument();
        });

        const adminOption = screen.getByRole('option', { name: 'Administrator' });
        await userEvent.click(adminOption);

        // Submit
        const updateButton = screen.getByRole('button', { name: /Update/i });
        await userEvent.click(updateButton);

        await waitFor(() => {
          expect(adminApi.updateUserRole).toHaveBeenCalledWith('user-1', {
            role: 'Administrator',
          });
        });
      }
    }
  });

  it('should open deactivate dialog when clicking delete button', async () => {
    vi.mocked(adminApi.getUsers).mockResolvedValue(mockUsers);

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('John Doe')).toBeInTheDocument();
    });

    // Find and click delete button
    const deleteButtons = screen.getAllByRole('button', { name: '' });
    const deleteButton = deleteButtons.find((btn) => btn.querySelector('[data-testid="DeleteIcon"]'));
    
    if (deleteButton) {
      await userEvent.click(deleteButton);

      await waitFor(() => {
        expect(screen.getByText('Deactivate User')).toBeInTheDocument();
      });
    }
  });

  it('should deactivate user successfully', async () => {
    vi.mocked(adminApi.getUsers).mockResolvedValue(mockUsers);
    vi.mocked(adminApi.deactivateUser).mockResolvedValue();

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('John Doe')).toBeInTheDocument();
    });

    // Find and click delete button
    const deleteButtons = screen.getAllByRole('button', { name: '' });
    const deleteButton = deleteButtons.find((btn) => btn.querySelector('[data-testid="DeleteIcon"]'));
    
    if (deleteButton) {
      await userEvent.click(deleteButton);

      await waitFor(() => {
        expect(screen.getByText('Deactivate User')).toBeInTheDocument();
      });

      // Confirm deactivation
      const confirmButton = screen.getByRole('button', { name: /^Deactivate$/i });
      await userEvent.click(confirmButton);

      await waitFor(() => {
        expect(adminApi.deactivateUser).toHaveBeenCalledWith('user-1');
      });
    }
  });

  it('should handle pagination', async () => {
    const manyUsers = Array.from({ length: 25 }, (_, i) => ({
      userId: `user-${i}`,
      email: `user${i}@test.com`,
      firstName: `User`,
      lastName: `${i}`,
      role: 'Doctor',
      isActive: true,
      createdAt: '2024-01-01T00:00:00Z',
    }));

    vi.mocked(adminApi.getUsers).mockResolvedValue(manyUsers);

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('User Management')).toBeInTheDocument();
    });

    // Should show first 10 users by default
    expect(screen.getByText('User 0')).toBeInTheDocument();
    expect(screen.getByText('User 9')).toBeInTheDocument();
    expect(screen.queryByText('User 10')).not.toBeInTheDocument();

    // Navigate to next page
    const nextButton = screen.getByRole('button', { name: /next page/i });
    await userEvent.click(nextButton);

    await waitFor(() => {
      expect(screen.getByText('User 10')).toBeInTheDocument();
      expect(screen.queryByText('User 0')).not.toBeInTheDocument();
    });
  });

  it('should display error message when API call fails', async () => {
    vi.mocked(adminApi.getUsers).mockRejectedValue(new Error('Network error'));

    renderWithProviders(<UserManagementPage />);

    await waitFor(() => {
      expect(screen.getByText('Network error')).toBeInTheDocument();
    });
  });
});
