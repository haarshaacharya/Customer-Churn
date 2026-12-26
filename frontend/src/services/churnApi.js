import apiClient from './apiClient';
import {
  MOCK_COLUMN_MAPPINGS,
  MOCK_CUSTOMERS,
  MOCK_DASHBOARD_SUMMARY,
  MOCK_DATA_HEALTH,
  MOCK_DATASETS,
  MOCK_EVALUATION_META,
  MOCK_FEATURE_IMPORTANCE,
  MOCK_MODELS,
  MOCK_RETENTION_PLAYBOOKS,
  MOCK_RETENTION_REPORTS,
  MOCK_RETENTION_TRACKING,
  MOCK_SAVED_REVENUE_SUMMARY,
  MOCK_VALIDATION_CHECKS,
} from '../data/mockData';

const USE_MOCK_API = import.meta.env.VITE_USE_MOCK_API !== 'false';

/**
 * Simulate network latency for mock API responses.
 * @param {any} data
 * @param {number} delayMs
 * @returns {Promise<any>}
 */
function simulateMockRequest(data, delayMs = 250) {
  return new Promise((resolve) => {
    setTimeout(() => {
      resolve(structuredClone(data));
    }, delayMs);
  });
}

export const churnApi = {
  async getDatasets() {
    if (USE_MOCK_API) {
      return simulateMockRequest(MOCK_DATASETS);
    }
    const response = await apiClient.get('/datasets');
    return response.data;
  },

  async getDataHealth(datasetOrId) {
    const datasetId =
      typeof datasetOrId === 'string' ? datasetOrId : datasetOrId?.id;
    const datasetObj =
      typeof datasetOrId === 'object' && datasetOrId !== null
        ? datasetOrId
        : MOCK_DATASETS.find((d) => d.id === datasetId);

    if (USE_MOCK_API) {
      if (!datasetObj || datasetObj.id === 'ds-telco-2026') {
        return simulateMockRequest({ ...MOCK_DATA_HEALTH, datasetId });
      }
      const totalRows = datasetObj.rows || 0;
      const totalFeatures = datasetObj.columns || 0;
      const churnRate = datasetObj.churnRate ?? 0.2;
      const churnedCount = Math.round(totalRows * churnRate);
      const retainedCount = Math.max(0, totalRows - churnedCount);
      const cols =
        datasetObj.availableColumns ||
        (datasetObj.previewRows?.[0]
          ? Object.keys(datasetObj.previewRows[0])
          : []);

      return simulateMockRequest({
        ...MOCK_DATA_HEALTH,
        datasetId,
        summary: {
          ...MOCK_DATA_HEALTH.summary,
          totalRows,
          totalFeatures,
          churnedCount,
          retainedCount,
        },
        classDistribution: [
          { name: 'Retained (No)', count: retainedCount },
          { name: 'Churned (Yes)', count: churnedCount },
        ],
        columnHealth:
          cols.length > 0
            ? cols.map((col) => ({
                column: col,
                type:
                  col.toLowerCase().includes('id')
                    ? 'Identifier'
                    : col.toLowerCase().includes('charge') ||
                      col.toLowerCase().includes('balance') ||
                      col.toLowerCase().includes('age') ||
                      col.toLowerCase().includes('tenure') ||
                      col.toLowerCase().includes('salary')
                    ? 'Numeric'
                    : 'Categorical',
                missing: 0,
                unique: Math.min(totalRows, 120),
                mean: '—',
                min: '—',
                max: '—',
                status: 'Healthy',
              }))
            : MOCK_DATA_HEALTH.columnHealth,
      });
    }
    const response = await apiClient.get(`/datasets/${datasetId}/health`);
    return response.data;
  },

  async getModelEvaluation(datasetId) {
    if (USE_MOCK_API) {
      return simulateMockRequest({
        datasetId,
        models: MOCK_MODELS,
        featureImportance: MOCK_FEATURE_IMPORTANCE,
        evaluationMeta: MOCK_EVALUATION_META,
      });
    }
    const response = await apiClient.get(`/datasets/${datasetId}/models`);
    return response.data;
  },

  async getCustomersRisk(modelId) {
    if (USE_MOCK_API) {
      return simulateMockRequest({
        modelId,
        customers: MOCK_CUSTOMERS,
        featureImportance: MOCK_FEATURE_IMPORTANCE,
        playbooks: MOCK_RETENTION_PLAYBOOKS,
      });
    }
    const response = await apiClient.get(`/models/${modelId}/predictions`);
    return response.data;
  },

  async getDashboardSummary() {
    if (USE_MOCK_API) {
      return simulateMockRequest(MOCK_DASHBOARD_SUMMARY);
    }
    const response = await apiClient.get('/dashboard/summary');
    return response.data;
  },

  async getColumnMapping(datasetId) {
    if (USE_MOCK_API) {
      return simulateMockRequest({
        datasetId,
        mappings: MOCK_COLUMN_MAPPINGS,
      });
    }
    const response = await apiClient.get(`/datasets/${datasetId}/mapping`);
    return response.data;
  },

  async getDataValidation(datasetId) {
    if (USE_MOCK_API) {
      return simulateMockRequest({
        datasetId,
        checks: MOCK_VALIDATION_CHECKS,
      });
    }
    const response = await apiClient.get(`/datasets/${datasetId}/validation`);
    return response.data;
  },

  async getCustomerDetails(customerId) {
    if (USE_MOCK_API) {
      const found =
        MOCK_CUSTOMERS.find((c) => c.id === customerId) || MOCK_CUSTOMERS[0];
      return simulateMockRequest({
        ...found,
        supportTickets90d: found.riskTier === 'High' ? 6 : 1,
        npsScore: found.riskTier === 'High' ? 4 : 8,
        lastActiveDaysAgo: found.riskTier === 'High' ? 14 : 1,
        riskFactors: [
          { factor: found.primaryDriver, impact: 'High' },
          { factor: `Contract Type: ${found.contract}`, impact: found.contract === 'Month-to-month' ? 'High' : 'Low' },
          { factor: `Tenure: ${found.tenureMonths} months`, impact: found.tenureMonths < 6 ? 'Medium' : 'Low' },
        ],
      });
    }
    const response = await apiClient.get(`/customers/${customerId}`);
    return response.data;
  },

  async getRetentionReports() {
    if (USE_MOCK_API) {
      return simulateMockRequest({
        reports: MOCK_RETENTION_REPORTS,
        playbooks: MOCK_RETENTION_PLAYBOOKS,
        customers: MOCK_CUSTOMERS,
        trackingCustomers: MOCK_RETENTION_TRACKING,
        savedRevenueSummary: MOCK_SAVED_REVENUE_SUMMARY,
      });
    }
    const response = await apiClient.get('/retention/reports');
    return response.data;
  },

  async updateCustomerRetentionStatus(customerId, payload) {
    if (USE_MOCK_API) {
      return simulateMockRequest({ customerId, ...payload }, 150);
    }
    const response = await apiClient.patch(`/retention/customers/${customerId}/status`, payload);
    return response.data;
  },

  async exportReport(reportType, format) {
    if (USE_MOCK_API) {
      return simulateMockRequest({ reportType, format, mode: 'mock' }, 150);
    }
    const response = await apiClient.get(`/reports/${reportType}`, {
      params: { format },
      responseType: 'blob',
    });
    return response.data;
  },
};
