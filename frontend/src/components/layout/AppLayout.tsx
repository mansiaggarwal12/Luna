import React from 'react';
import { Outlet, Link } from 'react-router-dom';
import { Navbar } from './Navbar';

interface AppLayoutProps {
  children?: React.ReactNode;
}

export const AppLayout: React.FC<AppLayoutProps> = ({ children }) => {
  return (
    <div className="min-h-screen flex flex-col bg-[#FAF8F5] text-stone-900 dark:bg-[#0D0F14] dark:text-slate-100 transition-colors">
      <Navbar />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-7 sm:px-6 lg:px-8">
        {children ?? <Outlet />}
      </main>

      <footer className="border-t border-stone-200/80 bg-white/70 py-7 dark:border-slate-800/80 dark:bg-[#12151D] transition-colors">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-stone-500 dark:text-slate-400">
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-semibold text-stone-800 dark:text-slate-200">
                LUNA Cycle Tracker
              </span>
              <span>&middot;</span>
              <Link
                to="/calendar"
                className="hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors"
              >
                Calendar
              </Link>
              <span>&middot;</span>
              <Link
                to="/about"
                className="hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors"
              >
                Methodology
              </Link>
              <span>&middot;</span>
              <Link
                to="/settings"
                className="hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors"
              >
                Settings
              </Link>
            </div>
            <p className="text-center sm:text-right text-[11px] text-stone-400 dark:text-slate-500 max-w-lg">
              Statistical cycle estimates for personal awareness only. Not intended for clinical diagnosis, contraception, or fertility guarantees.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
};
