import React from 'react';
import { Outlet, Link } from 'react-router-dom';
import { Navbar } from './Navbar';

interface AppLayoutProps {
  children?: React.ReactNode;
}

export const AppLayout: React.FC<AppLayoutProps> = ({ children }) => {
  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 transition-colors">
      <Navbar />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-8 sm:px-6 lg:px-8">
        {children ?? <Outlet />}
      </main>

      <footer className="border-t border-slate-200/80 bg-white py-8 dark:border-slate-800 dark:bg-slate-900 transition-colors">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500 dark:text-slate-400">
            <div className="flex items-center gap-4">
              <span className="font-semibold text-slate-700 dark:text-slate-300">
                LUNA Research Platform
              </span>
              <span>&bull;</span>
              <Link
                to="/about"
                className="hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors"
              >
                About & Methodology
              </Link>
              <span>&bull;</span>
              <Link
                to="/settings"
                className="hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors"
              >
                Settings
              </Link>
            </div>
            <p className="text-center sm:text-right text-[11px] text-slate-400 dark:text-slate-500 max-w-lg">
              Statistical estimates for personal tracking only. Not intended for clinical diagnosis, contraception, pregnancy prediction, or fertility guarantees.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
};
