import { useNavigate } from 'react-router-dom';
import { Button, EmptyState } from '../components/ui';

export function NotFoundPage() {
  const navigate = useNavigate();

  return (
    <EmptyState
      title="Page not found"
      description="The requested route does not exist in the churn analytics workflow."
      action={
        <Button onClick={() => navigate('/data-import')}>
          Return to Data Import
        </Button>
      }
    />
  );
}
