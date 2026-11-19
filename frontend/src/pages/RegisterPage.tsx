import React from 'react';
import { Moon } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { RegisterForm } from '../features/auth/RegisterForm';

export const RegisterPage: React.FC = () => {
  return (
    <div className="min-h-screen flex flex-col justify-center items-center bg-slate-50 px-4 py-12 sm:px-6 lg:px-8">
      <div className="w-full max-w-md space-y-6">
        {/* Brand Header */}
        <div className="text-center space-y-2">
          <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 shadow-sm">
            <Moon className="h-6 w-6 fill-indigo-600/20" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Create your account
          </h1>
          <p className="text-sm text-slate-500">
            Start tracking your cycles with LUNA's calibrated statistical models
          </p>
        </div>

        {/* Card Form */}
        <Card className="shadow-md">
          <RegisterForm />
        </Card>

        {/* Informational Footer */}
        <p className="text-center text-xs text-slate-400">
          Your data is encrypted and securely stored.
        </p>
      </div>
    </div>
  );
};
