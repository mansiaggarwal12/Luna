import React from 'react';
import { Moon, LogOut, User as UserIcon } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { Button } from '../ui/Button';

export const Header: React.FC = () => {
  const { user, logout } = useAuth();

  return (
    <header className="sticky top-0 z-10 border-b border-slate-200/80 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
        {/* Brand */}
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
            <Moon className="h-5 w-5 fill-indigo-600/20" />
          </div>
          <div>
            <span className="text-lg font-semibold tracking-tight text-slate-900">
              LUNA
            </span>
            <span className="ml-2 hidden text-xs font-medium text-slate-500 sm:inline-block">
              Menstrual Cycle Insights
            </span>
          </div>
        </div>

        {/* User Info & Actions */}
        {user && (
          <div className="flex items-center gap-4">
            <div className="hidden items-center gap-2 text-sm text-slate-600 md:flex">
              <UserIcon className="h-4 w-4 text-slate-400" />
              <span className="font-medium text-slate-800">{user.email}</span>
            </div>

            <Button
              variant="outline"
              onClick={logout}
              className="flex items-center gap-1.5 text-xs py-1.5 px-3"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Log out</span>
            </Button>
          </div>
        )}
      </div>
    </header>
  );
};
