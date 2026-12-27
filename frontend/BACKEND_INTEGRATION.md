# Backend Integration Readiness Guide

## Current Status
- **Backend Availability**: No backend service, API routes, or OpenAPI/Swagger specification exists in `c:\sem 4 project`.
- **Frontend Mode**: Running in mock API mode (`VITE_USE_MOCK_API=true` in `.env`).
- **Task 34 Status**: `BLOCKED` pending backend repository/API deployment.

## Environment Configuration
Defined in `.env` and `.env.example`:
- `VITE_API_BASE_URL` — Base URL for the SmartChurn backend API (default: `http://localhost:8002`)
- `VITE_USE_MOCK_API` — Set to `false` to switch from mock data to live Axios HTTP calls

## Axios Client Architecture (`src/services/apiClient.js`)
- Attaches `Authorization: Bearer <token>` from `localStorage` (`churnguard_token`) on outgoing requests.
- Normalizes HTTP errors into `{ status, isUnauthorized, message }`, flagging `401` responses (`isUnauthorized: true`) for UI `ErrorState` / `/unauthorized` handling.

## Service Layer Contracts (Pending Backend Alignment)

### Authentication (`src/services/authService.js`)
| Method | Planned HTTP Call | Expected Response |
|---|---|---|
| `login({ email, password })` | `POST /auth/login` | `{ token, user: { id, name, email, role } }` |
| `register({ name, email, password })` | `POST /auth/register` | `{ token, user: { id, name, email, role } }` |
| `logout()` | `POST /auth/logout` | `200 OK` |

### Churn Analytics & Retention (`src/services/churnApi.js`)
| Method | Planned HTTP Call |
|---|---|
| `getDashboardSummary()` | `GET /dashboard/summary` |
| `getDatasets()` | `GET /datasets` |
| `getColumnMapping(datasetId)` | `GET /datasets/:datasetId/mapping` |
| `getDataValidation(datasetId)` | `GET /datasets/:datasetId/validation` |
| `getDataHealth(datasetId)` | `GET /datasets/:datasetId/health` |
| `getModelEvaluation(datasetId)` | `GET /datasets/:datasetId/models` |
| `getCustomersRisk(modelId)` | `GET /models/:modelId/predictions` |
| `getCustomerDetails(customerId)` | `GET /customers/:customerId` |
| `getRetentionReports()` | `GET /retention/reports` |
| `updateCustomerRetentionStatus(customerId, payload)` | `PATCH /retention/customers/:customerId/status` |
| `exportReport(reportType, format)` | `GET /reports/:reportType?format=csv\|pdf` (`responseType: 'blob'`) |

> Note: Endpoint paths and payload shapes above are frontend placeholders and must be verified against the actual backend API documentation before setting `VITE_USE_MOCK_API=false`.
