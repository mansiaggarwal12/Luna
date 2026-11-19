import React from 'react';
import { AppLayout } from './AppLayout';

interface AppShellProps {
  children?: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({ children }) => {
  return <AppLayout>{children}</AppLayout>;
};
