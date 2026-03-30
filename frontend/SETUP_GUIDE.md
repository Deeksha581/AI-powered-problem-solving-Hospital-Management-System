# Frontend Setup Guide

## Installation Steps

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

This will install all required packages including:
- React 18 with TypeScript
- Redux Toolkit for state management
- Material-UI for UI components
- Axios for API calls
- Recharts for data visualization
- Vitest and React Testing Library for testing

## Running the Application

### Development Mode

Start the development server:
```bash
npm run dev
```

The application will be available at `http://localhost:3000`.

### Production Build

Build the application for production:
```bash
npm run build
```

The built files will be in the `dist` directory.

### Preview Production Build

Preview the production build locally:
```bash
npm run preview
```

## Running Tests

Run all tests:
```bash
npm test
```

Run tests in watch mode:
```bash
npm test -- --watch
```

Run tests with coverage:
```bash
npm test -- --coverage
```

## Test Coverage

The test suite includes:

1. **Redux Store Tests** (`src/store/slices/__tests__/authSlice.test.ts`)
   - Login flow (start, success, failure)
   - Logout functionality
   - Token refresh
   - LocalStorage integration

2. **Login Page Tests** (`src/pages/__tests__/LoginPage.test.tsx`)
   - Form rendering
   - Form validation
   - Successful login
   - Login failure handling
   - Loading states

3. **Protected Route Tests** (`src/components/__tests__/ProtectedRoute.test.tsx`)
   - Unauthenticated redirect
   - Authenticated access
   - Role-based access control
   - Loading states
   - Access denial for unauthorized roles

## Environment Configuration

Create environment files for different environments:

### Development (`.env.development`)
```
VITE_API_BASE_URL=http://localhost:3001/v1
```

### Production (`.env.production`)
```
VITE_API_BASE_URL=https://api.hospital-system.com/v1
```

## Troubleshooting

### Port Already in Use

If port 3000 is already in use, you can change it in `vite.config.ts`:
```typescript
server: {
  port: 3001, // Change to any available port
}
```

### Module Resolution Issues

If you encounter module resolution issues with the `@/` alias, ensure:
1. `tsconfig.json` has the correct path mapping
2. `vite.config.ts` has the correct alias configuration

### Test Failures

If tests fail due to missing dependencies:
```bash
npm install --save-dev @testing-library/react @testing-library/jest-dom @testing-library/user-event jsdom
```

## Next Steps

After successful setup:

1. Verify the backend API is running
2. Update `.env.development` with the correct API URL
3. Run the development server
4. Navigate to `http://localhost:3000`
5. Test the login functionality with valid credentials

## Architecture Overview

- **State Management**: Redux Toolkit with slices for auth (more modules to be added)
- **API Layer**: Axios with interceptors for token management
- **Routing**: React Router v6 with protected routes
- **UI**: Material-UI components with custom theme
- **Testing**: Vitest + React Testing Library

## File Structure

```
frontend/
├── src/
│   ├── api/              # API client configuration
│   ├── components/       # Reusable components
│   ├── contexts/         # React contexts
│   ├── pages/            # Page components
│   ├── store/            # Redux store and slices
│   ├── test/             # Test utilities
│   ├── App.tsx
│   ├── main.tsx
│   └── theme.ts
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
└── vitest.config.ts
```
