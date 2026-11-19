import React from 'react';
import { useLocation } from 'react-router-dom';
import { Moon } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Alert } from '../components/ui/Alert';
import { LoginForm } from '../features/auth/LoginForm';

export const LoginPage: React.FC = () => {
  const location = useLocation();
  const stateMessage = (location.state as { message?: string } | null)?.message;

  return (
    <div className="min-h-screen flex flex-col justify-center items-center bg-slate-50 px-4 py-12 sm:px-6 lg:px-8">
      <div className="w-full max-w-md space-y-6">
        {/* Brand Header */}
        <div className="text-center space-y-2">
          <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 shadow-sm">
            <Moon className="h-6 w-6 fill-indigo-600/20" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Sign in to LUNA
          </h1>
          <p className="text-sm text-slate-500">
            Intelligent, uncertainty-aware menstrual health tracking
          </p>
        </div>

        {/* Card Form */}
        <Card className="shadow-md">
          {stateMessage && (
            <Alert type="success" message={stateMessage} className="mb-4" />
          )}
          <LoginForm />
        </Card>

        {/* Informational Footer */}
        <p className="text-center text-xs text-slate-400">
          Personal cycle tracking powered by statistical inference models.
        </p>
      </div>
    </div>
  );
};
