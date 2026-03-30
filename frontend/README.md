# AI Hospital Management System - Frontend

React.js frontend application for the AI-Powered Hospital Management System.

## Technology Stack

- **Framework**: React 18 with TypeScript
- **State Management**: Redux Toolkit
- **UI Library**: Material-UI (MUI)
- **Routing**: React Router v6
- **API Client**: Axios with interceptors
- **Charts**: Recharts
- **Build Tool**: Vite
- **Testing**: Vitest + React Testing Library

## Project Structure

```
frontend/
├── src/
│   ├── api/              # API client and service modules
│   │   ├── axios.ts      # Axios instance with interceptors
│   │   └── auth.ts       # Authentication API
│   ├── components/       # Reusable components
│   │   └── ProtectedRoute.tsx
│   ├── contexts/         # React contexts
│   │   └── AuthContext.tsx
│   ├── pages/            # Page components
│   │   ├── LoginPage.tsx
│   │   └── DashboardPage.tsx
│   ├── store/            # Redux store
│   │   ├── index.ts
│   │   └── slices/
│   │       └── authSlice.ts
│   ├── test/             # Test utilities
│   │   ├── setup.ts
│   │   └── utils.tsx
│   ├── App.tsx           # Main app component
│   ├── main.tsx          # Entry point
│   ├── theme.ts          # MUI theme configuration
│   └── index.css         # Global styles
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
└── README.md
```

## Getting Started

### Prerequisites

- Node.js 18+ and npm

### Installation

```bash
cd frontend
npm install
```

### Development

```bash
npm run dev
```

The application will be available at `http://localhost:3000`.

### Build

```bash
npm run build
```

### Testing

```bash
npm test
```

## Features

### Authentication

- JWT-based authentication with 8-hour token expiration
- Automatic token refresh using refresh tokens
- Secure token storage in localStorage
- Login/logout functionality

### Authorization

- Role-Based Access Control (RBAC)
- Protected routes with role validation
- Support for roles:
  - Administrator
  - Doctor
  - Billing_Staff
  - Pharmacy_Staff
  - Inventory_Manager
  - Hospital_Owner

### API Integration

- Axios instance with request/response interceptors
- Automatic JWT token injection in requests
- Automatic token refresh on 401 errors
- Multi-tenant support with tenant ID in headers

## Environment Variables

Create a `.env.development` file for local development:

```
VITE_API_BASE_URL=http://localhost:3001/v1
```

For production, set:

```
VITE_API_BASE_URL=https://api.hospital-system.com/v1
```

## Authentication Flow

1. User enters credentials on login page
2. Frontend calls `/auth/login` endpoint
3. Backend validates credentials and returns JWT + refresh token
4. Tokens are stored in localStorage and Redux store
5. All subsequent API requests include JWT in Authorization header
6. When JWT expires (401 response), interceptor automatically:
   - Calls `/auth/refresh` with refresh token
   - Updates tokens in store and localStorage
   - Retries the original request
7. If refresh fails, user is logged out and redirected to login

## Protected Routes

Routes can be protected with optional role-based access:

```tsx
// Any authenticated user
<ProtectedRoute>
  <DashboardPage />
</ProtectedRoute>

// Only specific roles
<ProtectedRoute allowedRoles={['Administrator', 'Hospital_Owner']}>
  <AdminPage />
</ProtectedRoute>
```

## Testing

Tests are written using Vitest and React Testing Library:

- **Unit tests**: Redux slices, utilities
- **Component tests**: Login form, protected routes
- **Integration tests**: Authentication flow

Run tests with:

```bash
npm test
```

## Next Steps

Future modules to implement:

1. Admin Dashboard with KPIs
2. Patient Management (Doctor module)
3. Billing and Claims Management
4. Inventory Management
5. AI Predictions and Recommendations
6. Reports and Analytics
