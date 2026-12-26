import { createContext, useContext, useMemo, useState } from 'react';
import { MOCK_DATASETS, MOCK_MODELS } from '../data/mockData';
import { autoMapColumns } from '../utils/csvProcessor';

const WorkflowContext = createContext(null);

function getInitialMappings(dataset) {
  const cols =
    dataset?.availableColumns ||
    (dataset?.previewRows?.[0] ? Object.keys(dataset.previewRows[0]) : []);
  return autoMapColumns(cols);
}

export function WorkflowProvider({ children }) {
  const [activeDataset, setActiveDatasetState] = useState(MOCK_DATASETS[0]);
  const [columnMappings, setColumnMappings] = useState(() =>
    getInitialMappings(MOCK_DATASETS[0])
  );
  const [acceptedFixes, setAcceptedFixes] = useState([]);
  const [datasetConfirmed, setDatasetConfirmed] = useState(false);
  const [activeModel, setActiveModel] = useState(MOCK_MODELS[0]);
  const [completedStages, setCompletedStages] = useState(['data-import']);
  const [isAuthorized, setIsAuthorized] = useState(true);

  const setActiveDataset = (dataset) => {
    setActiveDatasetState(dataset);
    setColumnMappings(getInitialMappings(dataset));
    setAcceptedFixes([]);
    setDatasetConfirmed(false);
  };

  const markStageComplete = (stageId) => {
    setCompletedStages((prev) => (prev.includes(stageId) ? prev : [...prev, stageId]));
  };

  const value = useMemo(
    () => ({
      activeDataset,
      setActiveDataset,
      columnMappings,
      setColumnMappings,
      acceptedFixes,
      setAcceptedFixes,
      datasetConfirmed,
      setDatasetConfirmed,
      activeModel,
      setActiveModel,
      completedStages,
      markStageComplete,
      isAuthorized,
      setIsAuthorized,
    }),
    [
      activeDataset,
      columnMappings,
      acceptedFixes,
      datasetConfirmed,
      activeModel,
      completedStages,
      isAuthorized,
    ]
  );

  return <WorkflowContext.Provider value={value}>{children}</WorkflowContext.Provider>;
}

export function useWorkflow() {
  const context = useContext(WorkflowContext);
  if (!context) {
    throw new Error('useWorkflow must be used within a WorkflowProvider');
  }
  return context;
}
