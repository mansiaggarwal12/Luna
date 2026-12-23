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
  Download,
  Trash2,
  AlertTriangle,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useTheme } from '../context/ThemeContext';
import { deleteAccount, exportUserData } from '../api/auth';
import { ApiClientError } from '../api/client';
import { Button } from '../components/ui/Button';
import { Alert } from '../components/ui/Alert';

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
  const [errorNotice, setErrorNotice] = useState<string | null>(null);
  const [isExporting, setIsExporting] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  const handleConfidenceChange = (conf: number) => {
    setDefaultConfidence(conf);
    try {
      localStorage.setItem('luna_default_confidence', conf.toString());
      setSavedNotice('Default confidence preference updated.');
      setTimeout(() => setSavedNotice(null), 3000);
    } catch {
      // ignore
    }
  };

  const handleExportData = async () => {
    setErrorNotice(null);
    setIsExporting(true);
    try {
      const payload = await exportUserData();
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `luna-data-export-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      setSavedNotice('Personal cycle and prediction export downloaded.');
      setTimeout(() => setSavedNotice(null), 4000);
    } catch (err) {
      setErrorNotice(
        err instanceof ApiClientError ? err.message : 'Unable to export data. Please try again.'
      );
    } finally {
      setIsExporting(false);
    }
  };

  const handleDeleteAccount = async () => {
    setErrorNotice(null);
    setIsDeleting(true);
    try {
      await deleteAccount();
      logout();
      navigate('/login', {
        state: { message: 'Your account and all personal cycle records have been permanently deleted.' },
        replace: true,
      });
    } catch (err) {
      setErrorNotice(
        err instanceof ApiClientError ? err.message : 'Unable to delete account right now.'
      );
      setIsDeleting(false);
    }
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="max-w-3xl space-y-7 animate-in fade-in duration-200">
      {/* Header */}
      <div className="flex flex-col gap-1 border-b border-stone-200/80 pb-5 dark:border-slate-800">
        <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
          <Settings className="h-4 w-4" />
          <span className="text-xs font-semibold uppercase tracking-wider">Preferences & Privacy</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-stone-900 dark:text-white">
          Profile & Settings
        </h1>
        <p className="text-sm text-stone-600 dark:text-slate-400">
          Manage your account details, theme appearance, forecast interval defaults, and personal data controls.
        </p>
      </div>

      {savedNotice && (
        <div className="flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-300">
          <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
          <span>{savedNotice}</span>
        </div>
      )}

      {errorNotice && <Alert type="error" message={errorNotice} />}

      {/* Account Section */}
      <section aria-labelledby="account-heading" className="rounded-3xl border border-stone-200/90 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-[#151821] space-y-4">
        <div className="flex items-center gap-2 text-stone-900 dark:text-white border-b border-stone-100 pb-3 dark:border-slate-800">
          <User className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 id="account-heading" className="text-base font-bold">
            Account Details
          </h2>
        </div>

        <div className="text-xs">
          <div className="rounded-2xl border border-stone-100 bg-stone-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-900/50">
            <span className="text-stone-400 dark:text-slate-500">Email Address</span>
            <p className="mt-1 font-semibold text-stone-800 dark:text-slate-200 truncate">
              {user?.email || 'N/A'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 text-[11px] text-stone-500 dark:text-slate-400 pt-1">
          <Shield className="h-3.5 w-3.5 text-teal-600 dark:text-teal-400 shrink-0" />
          <span>Your cycle logs and forecasts are private to your account.</span>
        </div>
      </section>

      {/* Appearance Section */}
      <section aria-labelledby="appearance-heading" className="rounded-3xl border border-stone-200/90 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-[#151821] space-y-4">
        <div className="flex items-center gap-2 text-stone-900 dark:text-white border-b border-stone-100 pb-3 dark:border-slate-800">
          <Palette className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 id="appearance-heading" className="text-base font-bold">
            Appearance
          </h2>
        </div>

        <p className="text-xs text-stone-500 dark:text-slate-400">
          Choose how LUNA appears on your device.
        </p>

        <div className="grid grid-cols-3 gap-3">
          {[
            { id: 'light' as const, label: 'Light', desc: 'Warm ivory', icon: <Sun className="h-5 w-5 text-amber-500 mb-2" /> },
            { id: 'dark' as const, label: 'Dark', desc: 'Midnight slate', icon: <Moon className="h-5 w-5 text-indigo-400 mb-2" /> },
            { id: 'system' as const, label: 'System', desc: 'Match OS', icon: <Laptop className="h-5 w-5 text-stone-400 mb-2" /> },
          ].map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setTheme(opt.id)}
              className={`flex flex-col items-center justify-center p-4 rounded-2xl border text-center transition-all cursor-pointer ${
                theme === opt.id
                  ? 'border-indigo-600 bg-indigo-50/70 dark:bg-indigo-950/40 text-indigo-950 dark:text-indigo-200 ring-2 ring-indigo-500/20'
                  : 'border-stone-200 bg-stone-50/50 hover:bg-stone-100 dark:border-slate-800 dark:bg-slate-900/40 dark:hover:bg-slate-800 text-stone-700 dark:text-slate-300'
              }`}
            >
              {opt.icon}
              <span className="text-xs font-semibold">{opt.label}</span>
              <span className="text-[10px] text-stone-400 mt-0.5">{opt.desc}</span>
            </button>
          ))}
        </div>
      </section>

      {/* Prediction Preferences */}
      <section aria-labelledby="preferences-heading" className="rounded-3xl border border-stone-200/90 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-[#151821] space-y-4">
        <div className="flex items-center gap-2 text-stone-900 dark:text-white border-b border-stone-100 pb-3 dark:border-slate-800">
          <Sliders className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 id="preferences-heading" className="text-base font-bold">
            Prediction Preferences
          </h2>
        </div>

        <p className="text-xs text-stone-500 dark:text-slate-400">
          Choose your default calibrated interval width when LUNA refreshes forecasts.
        </p>

        <div className="grid grid-cols-3 gap-3">
          {[
            { level: 0.80, label: '80% Interval', desc: 'Narrower range' },
            { level: 0.90, label: '90% Interval', desc: 'Recommended' },
            { level: 0.95, label: '95% Interval', desc: 'Wider range' },
          ].map((item) => (
            <button
              key={item.level}
              type="button"
              onClick={() => handleConfidenceChange(item.level)}
              className={`flex flex-col items-center justify-center p-3.5 rounded-2xl border text-center transition-all cursor-pointer ${
                defaultConfidence === item.level
                  ? 'border-indigo-600 bg-indigo-50/70 dark:bg-indigo-950/40 text-indigo-950 dark:text-indigo-200 ring-2 ring-indigo-500/20'
                  : 'border-stone-200 bg-stone-50/50 hover:bg-stone-100 dark:border-slate-800 dark:bg-slate-900/40 dark:hover:bg-slate-800 text-stone-700 dark:text-slate-300'
              }`}
            >
              <span className="text-xs font-bold">{item.label}</span>
              <span className="text-[10px] text-stone-400 mt-1">{item.desc}</span>
            </button>
          ))}
        </div>
      </section>

      {/* Personal Data & Session Controls */}
      <section aria-labelledby="data-controls-heading" className="rounded-3xl border border-stone-200/90 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-[#151821] space-y-5">
        <div className="flex items-center gap-2 text-stone-900 dark:text-white border-b border-stone-100 pb-3 dark:border-slate-800">
          <Shield className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 id="data-controls-heading" className="text-base font-bold">
            Data Ownership & Session
          </h2>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold text-stone-800 dark:text-slate-200">
              Export Personal Records
            </p>
            <p className="text-xs text-stone-500 dark:text-slate-400">
              Download your cycle observations, predictions, and feedback in portable JSON format.
            </p>
          </div>
          <Button
            variant="outline"
            onClick={handleExportData}
            isLoading={isExporting}
            className="text-xs py-2 px-4 shrink-0"
          >
            <Download className="h-3.5 w-3.5 mr-1.5" />
            Export My Data
          </Button>
        </div>

        <div className="pt-4 border-t border-stone-100 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold text-stone-800 dark:text-slate-200">
              Sign Out
            </p>
            <p className="text-xs text-stone-500 dark:text-slate-400">
              End your active authenticated session on this device.
            </p>
          </div>
          <Button
            variant="outline"
            onClick={handleLogout}
            className="text-xs py-2 px-4 shrink-0"
          >
            <LogOut className="h-3.5 w-3.5 mr-1.5" />
            Log out of LUNA
          </Button>
        </div>

        <div className="pt-4 border-t border-stone-100 dark:border-slate-800 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <p className="text-xs font-semibold text-rose-700 dark:text-rose-400">
                Delete Account
              </p>
              <p className="text-xs text-stone-500 dark:text-slate-400">
                Permanently wipe your account, recorded periods, cycles, and prediction history.
              </p>
            </div>
            {!showDeleteConfirm && (
              <Button
                variant="outline"
                onClick={() => setShowDeleteConfirm(true)}
                className="text-xs py-2 px-4 border-rose-200 text-rose-600 hover:bg-rose-50 dark:border-rose-900/60 dark:text-rose-400 dark:hover:bg-rose-950/30 shrink-0"
              >
                <Trash2 className="h-3.5 w-3.5 mr-1.5" />
                Delete Account
              </Button>
            )}
          </div>

          {showDeleteConfirm && (
            <div className="rounded-2xl border border-rose-200 bg-rose-50/80 p-4 dark:border-rose-900/60 dark:bg-rose-950/30 space-y-3">
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="h-4 w-4 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
                <div className="text-xs text-rose-800 dark:text-rose-200 space-y-1">
                  <p className="font-bold">This action cannot be undone.</p>
                  <p>
                    All cycles, period logs, predictions, and evaluation feedback for <strong>{user?.email}</strong> will be permanently erased from PostgreSQL.
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2 justify-end">
                <Button
                  variant="outline"
                  onClick={() => setShowDeleteConfirm(false)}
                  disabled={isDeleting}
                  className="text-xs py-1.5 px-3"
                >
                  Cancel
                </Button>
                <Button
                  variant="danger"
                  onClick={handleDeleteAccount}
                  isLoading={isDeleting}
                  className="text-xs py-1.5 px-3.5"
                >
                  Permanently Delete Account
                </Button>
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
};

export default SettingsPage;
