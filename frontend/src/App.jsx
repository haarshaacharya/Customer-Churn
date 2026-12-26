import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { WorkflowProvider } from './context/WorkflowContext';
import { AppRoutes } from './routes/AppRoutes';

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <WorkflowProvider>
          <AppRoutes />
        </WorkflowProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
