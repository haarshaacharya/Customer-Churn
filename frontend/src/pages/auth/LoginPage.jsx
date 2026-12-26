import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Loader2, ShieldAlert } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { Badge, Button, Card, Input } from '../../components/ui';

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const redirectTo = location.state?.from?.pathname || '/dashboard';

  const validate = () => {
    const errors = {};
    if (!email.trim()) {
      errors.email = 'Email is required.';
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      errors.email = 'Enter a valid email address.';
    }
    if (!password) {
      errors.password = 'Password is required.';
    }
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFormError('');
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      await login({ email, password });
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setFormError(err?.message || 'Invalid credentials.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const fillDemoCredentials = () => {
    setEmail('analyst@churnguard.io');
    setPassword('Password123!');
    setFieldErrors({});
    setFormError('');
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0B0F19] px-4 py-10">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-[#263247] bg-[#141B2B] text-[#3B82F6]">
            <ShieldAlert className="h-6 w-6" />
          </div>
          <h1 className="mt-3 text-xl font-semibold text-[#F1F5F9]">
            Sign in to ChurnGuard
          </h1>
          <p className="mt-1 text-xs text-[#94A3B8]">
            Customer Churn Prediction &amp; Retention Management
          </p>
        </div>

        <Card>
          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <div className="flex items-center justify-between rounded-xl border border-[#263247] bg-[#192337] px-3 py-2 text-xs text-[#94A3B8]">
              <div>
                <span className="font-medium text-[#F1F5F9]">Demo:</span>{' '}
                <code className="text-[#22C1C3]">analyst@churnguard.io</code>
              </div>
              <button
                type="button"
                onClick={fillDemoCredentials}
                className="font-medium text-[#3B82F6] hover:underline"
              >
                Use Demo
              </button>
            </div>

            {formError && (
              <div
                role="alert"
                className="rounded-xl border border-[#EF4444]/30 bg-[#EF4444]/10 px-3 py-2 text-xs font-medium text-[#F87171]"
              >
                {formError}
              </div>
            )}

            <Input
              id="login-email"
              type="email"
              label="Work Email"
              placeholder="analyst@churnguard.io"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              error={fieldErrors.email}
              autoComplete="email"
            />

            <div className="relative">
              <Input
                id="login-password"
                type={showPassword ? 'text' : 'password'}
                label="Password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                error={fieldErrors.password}
                autoComplete="current-password"
                className="pr-10"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-2.5 top-[30px] rounded p-1 text-[#94A3B8] hover:text-[#F1F5F9]"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" />
                ) : (
                  <Eye className="h-4 w-4" />
                )}
              </button>
            </div>

            <Button type="submit" disabled={isSubmitting} className="w-full">
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Signing in...
                </>
              ) : (
                'Sign In'
              )}
            </Button>
          </form>

          <div className="mt-5 flex items-center justify-between border-t border-[#263247] pt-4 text-xs text-[#94A3B8]">
            <span>New to ChurnGuard?</span>
            <Link
              to="/register"
              className="font-medium text-[#3B82F6] hover:underline"
            >
              Create an account
            </Link>
          </div>
        </Card>

        <div className="flex justify-center">
          <Badge tone="teal">Mock Authentication Active</Badge>
        </div>
      </div>
    </div>
  );
}
