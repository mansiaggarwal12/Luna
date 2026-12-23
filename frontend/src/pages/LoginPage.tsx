import React from 'react';
import { useLocation } from 'react-router-dom';
import { Alert } from '../components/ui/Alert';
import { LoginForm } from '../features/auth/LoginForm';
import { AuthShowcaseLayout } from '../features/auth/AuthShowcaseLayout';

export const LoginPage: React.FC = () => {
  const location = useLocation();
  const stateMessage = (location.state as { message?: string } | null)?.message;

  return (
    <AuthShowcaseLayout
      title="Sign in to LUNA"
      subtitle="Welcome back to your personal cycle calendar and calibrated forecasts."
      footerNote="Personal cycle tracking powered by uncertainty-aware statistical models."
    >
      {stateMessage && (
        <Alert type="success" message={stateMessage} className="mb-4" />
      )}
      <LoginForm />
    </AuthShowcaseLayout>
  );
};
