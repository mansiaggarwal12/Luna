import React from 'react';
import { RegisterForm } from '../features/auth/RegisterForm';
import { AuthShowcaseLayout } from '../features/auth/AuthShowcaseLayout';

export const RegisterPage: React.FC = () => {
  return (
    <AuthShowcaseLayout
      title="Create your account"
      subtitle="Start tracking your periods directly on the interactive calendar."
      footerNote="Your cycle records are isolated, private, and exportable anytime."
    >
      <RegisterForm />
    </AuthShowcaseLayout>
  );
};
