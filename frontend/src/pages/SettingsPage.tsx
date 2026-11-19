import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Settings,
  User,
  Palette,
  Sliders,
  LogOut,
  Sun,
  Moon,
  Laptop,
  CheckCircle2,
  Shield,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useTheme } from '../context/ThemeContext';
import { Button } from '../components/ui/Button';

export const SettingsPage: React.FC = () => {
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const navigate = useNavigate();

  const [defaultConfidence, setDefaultConfidence] = useState<number>(() => {
    try {
      const stored = localStorage.getItem('luna_default_confidence');
      if (stored === '0.8' || stored === '0.9' || stored === '0.95') {
        return parseFloat(stored);
      }
    } catch {
      // ignore
    }
    return 0.90;
  });

  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const handleConfidenceChange = (conf: number) => {
    setDefaultConfidence(conf);
    try {
      localStorage.setItem('luna_default_confidence', conf.toString());
      setSavedNotice('Default confidence preference updated');
      setTimeout(() => setSavedNotice(null), 3000);
    } catch {
      // ignore
    }
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="max-w-3xl space-y-8 animate-in fade-in duration-200">
      {/* Header */}
      <div className="flex flex-col gap-1 border-b border-slate-200/80 pb-5 dark:border-slate-800">
        <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
          <Settings className="h-5 w-5" />
          <span className="text-xs font-semibold uppercase tracking-wider">Preferences</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
          Application Settings
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Manage your account overview, visual theme preferences, and default forecasting options.
        </p>
      </div>

      {savedNotice && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-300">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <span>{savedNotice}</span>
        </div>
      )}

      {/* Account Section */}
      <section aria-labelledby="account-heading" className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 space-y-4">
        <div className="flex items-center gap-2 text-slate-900 dark:text-white border-b border-slate-100 pb-3 dark:border-slate-800">
          <User className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 id="account-heading" className="text-base font-bold">
            Account Details
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div className="rounded-xl border border-slate-100 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-slate-800/40">
            <span className="text-slate-400 dark:text-slate-500">Email Address</span>
            <p className="mt-1 font-semibold text-slate-800 dark:text-slate-200 truncate">
              {user?.email || 'N/A'}
            </p>
          </div>

          <div className="rounded-xl border border-slate-100 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-slate-800/40">
            <span className="text-slate-400 dark:text-slate-500">Account ID</span>
            <p className="mt-1 font-mono text-[11px] text-slate-700 dark:text-slate-300 truncate">
              {user?.id || 'N/A'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 text-[11px] text-slate-500 dark:text-slate-400 pt-1">
          <Shield className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
          <span>Authentication tokens are secured with cryptographically signed JSON Web Tokens (JWT).</span>
        </div>
      </section>

      {/* Appearance Section */}
      <section aria-labelledby="appearance-heading" className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 space-y-4">
        <div className="flex items-center gap-2 text-slate-900 dark:text-white border-b border-slate-100 pb-3 dark:border-slate-800">
          <Palette className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 id="appearance-heading" className="text-base font-bold">
            Appearance
          </h2>
        </div>

        <p className="text-xs text-slate-500 dark:text-slate-400">
          Choose how LUNA appears on your device. Preferences persist across page refreshes.
        </p>

        <div className="grid grid-cols-3 gap-3">
          <button
            type="button"
            onClick={() => setTheme('light')}
            className={`flex flex-col items-center justify-center p-4 rounded-xl border text-center transition-all ${
              theme === 'light'
                ? 'border-indigo-600 bg-indigo-50/50 dark:bg-indigo-950/40 text-indigo-900 dark:text-indigo-200 ring-2 ring-indigo-500/20 shadow-xs'
                : 'border-slate-200 bg-slate-50/50 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-800/40 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
            }`}
          >
            <Sun className="h-5 w-5 text-amber-500 mb-2" />
            <span className="text-xs font-semibold">Light</span>
            <span className="text-[10px] text-slate-400 mt-0.5">Bright aesthetic</span>
          </button>

          <button
            type="button"
            onClick={() => setTheme('dark')}
            className={`flex flex-col items-center justify-center p-4 rounded-xl border text-center transition-all ${
              theme === 'dark'
                ? 'border-indigo-600 bg-indigo-50/50 dark:bg-indigo-950/40 text-indigo-900 dark:text-indigo-200 ring-2 ring-indigo-500/20 shadow-xs'
                : 'border-slate-200 bg-slate-50/50 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-800/40 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
            }`}
          >
            <Moon className="h-5 w-5 text-indigo-400 mb-2" />
            <span className="text-xs font-semibold">Dark</span>
            <span className="text-[10px] text-slate-400 mt-0.5">Low-light mode</span>
          </button>

          <button
            type="button"
            onClick={() => setTheme('system')}
            className={`flex flex-col items-center justify-center p-4 rounded-xl border text-center transition-all ${
              theme === 'system'
                ? 'border-indigo-600 bg-indigo-50/50 dark:bg-indigo-950/40 text-indigo-900 dark:text-indigo-200 ring-2 ring-indigo-500/20 shadow-xs'
                : 'border-slate-200 bg-slate-50/50 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-800/40 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
            }`}
          >
            <Laptop className="h-5 w-5 text-slate-400 mb-2" />
            <span className="text-xs font-semibold">System</span>
            <span className="text-[10px] text-slate-400 mt-0.5">Sync with OS</span>
          </button>
        </div>
      </section>

      {/* Prediction Preferences Section */}
      <section aria-labelledby="preferences-heading" className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 space-y-4">
        <div className="flex items-center gap-2 text-slate-900 dark:text-white border-b border-slate-100 pb-3 dark:border-slate-800">
          <Sliders className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 id="preferences-heading" className="text-base font-bold">
            Prediction Preferences
          </h2>
        </div>

        <p className="text-xs text-slate-500 dark:text-slate-400">
          Set your preferred default conformal interval coverage level when generating forecasts.
        </p>

        <div className="grid grid-cols-3 gap-3">
          {[
            { level: 0.80, label: '80% Interval', desc: 'Narrower width' },
            { level: 0.90, label: '90% Interval', desc: 'Standard (Recommended)' },
            { level: 0.95, label: '95% Interval', desc: 'Conservative width' },
          ].map((item) => (
            <button
              key={item.level}
              type="button"
              onClick={() => handleConfidenceChange(item.level)}
              className={`flex flex-col items-center justify-center p-3.5 rounded-xl border text-center transition-all ${
                defaultConfidence === item.level
                  ? 'border-indigo-600 bg-indigo-50/50 dark:bg-indigo-950/40 text-indigo-900 dark:text-indigo-200 ring-2 ring-indigo-500/20 shadow-xs'
                  : 'border-slate-200 bg-slate-50/50 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-800/40 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
              }`}
            >
              <span className="text-xs font-bold">{item.label}</span>
              <span className="text-[10px] text-slate-400 mt-1">{item.desc}</span>
            </button>
          ))}
        </div>
      </section>

      {/* Session Management Section */}
      <section aria-labelledby="session-heading" className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 space-y-4">
        <div className="flex items-center gap-2 text-slate-900 dark:text-white border-b border-slate-100 pb-3 dark:border-slate-800">
          <LogOut className="h-4 w-4 text-rose-600 dark:text-rose-400" />
          <h2 id="session-heading" className="text-base font-bold">
            Session Management
          </h2>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Terminate your authenticated session on this device.
          </p>
          <Button
            variant="outline"
            onClick={handleLogout}
            className="flex items-center gap-2 text-xs py-2 px-4 border-rose-200 text-rose-600 hover:bg-rose-50 dark:border-rose-900/60 dark:text-rose-400 dark:hover:bg-rose-950/30"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Log out of LUNA</span>
          </Button>
        </div>
      </section>
    </div>
  );
};

export default SettingsPage;
