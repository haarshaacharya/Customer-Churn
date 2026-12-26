import { useNavigate } from 'react-router-dom';
import { Button, ErrorState } from '../components/ui';

export function UnauthorizedPage() {
  const navigate = useNavigate();

  return (
    <div className="space-y-4">
      <ErrorState
        unauthorized
        title="Unauthorized Access (401)"
        message="You do not have permission to view this resource or your session has expired. Please sign in to continue."
      />
      <div className="flex justify-center">
        <Button onClick={() => navigate('/login')}>Go to Sign In</Button>
      </div>
    </div>
  );
}
