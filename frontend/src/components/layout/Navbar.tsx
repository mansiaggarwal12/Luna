import React, { useState, useRef, useEffect } from 'react';
import { NavLink, Link, useNavigate } from 'react-router-dom';
import {
  Moon,
  Sun,
  Laptop,
  LayoutDashboard,
  Calendar,
  CalendarDays,
  TrendingUp,
  Settings,
  Info,
  LogOut,
  Menu,
  X,
  ChevronDown,
} from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useTheme, type Theme } from '../../context/ThemeContext';

interface NavItem {
  label: string;
  path: string;
  icon: React.ComponentType<{ className?: string }>;
}

const PRIMARY_NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard', path: '/dashboard', icon: LayoutDashboard },
  { label: 'Calendar', path: '/calendar', icon: Calendar },
  { label: 'Cycles', path: '/cycles', icon: CalendarDays },
  { label: 'Insights', path: '/insights', icon: TrendingUp },
];

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth();
  const { theme, setTheme, resolvedTheme } = useTheme();
  const navigate = useNavigate();

  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [isProfileDropdownOpen, setIsProfileDropdownOpen] = useState(false);
  const [isThemeDropdownOpen, setIsThemeDropdownOpen] = useState(false);

  const profileDropdownRef = useRef<HTMLDivElement>(null);
  const themeDropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      const target = event.target as Node;
      if (profileDropdownRef.current && !profileDropdownRef.current.contains(target)) {
        setIsProfileDropdownOpen(false);
      }
      if (themeDropdownRef.current && !themeDropdownRef.current.contains(target)) {
        setIsThemeDropdownOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleLogout = () => {
    setIsProfileDropdownOpen(false);
    setIsMobileMenuOpen(false);
    logout();
    navigate('/login');
  };

  const getThemeIcon = (t: Theme) => {
    if (t === 'light') return <Sun className="h-4 w-4 text-amber-500" />;
    if (t === 'dark') return <Moon className="h-4 w-4 text-indigo-400" />;
    return <Laptop className="h-4 w-4 text-stone-500 dark:text-slate-400" />;
  };

  return (
    <header className="sticky top-0 z-40 w-full border-b border-stone-200/80 bg-[#FAF8F5]/85 backdrop-blur-md dark:border-slate-800/80 dark:bg-[#0D0F14]/85 transition-colors">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8 h-16">
        {/* Left: Brand Logo & Desktop Nav */}
        <div className="flex items-center gap-5 lg:gap-7">
          <Link
            to="/dashboard"
            className="flex items-center gap-2.5 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded-xl p-1 group"
            aria-label="LUNA Dashboard Home"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-stone-900 text-white dark:bg-indigo-600 group-hover:scale-105 transition-transform shadow-xs">
              <Moon className="h-4 w-4 fill-white/25" />
            </div>
            <span className="text-lg font-bold tracking-tight text-stone-900 dark:text-white">
              LUNA
            </span>
          </Link>

          {/* Desktop Navigation Links */}
          <nav className="hidden md:flex items-center gap-1" aria-label="Main Navigation">
            {PRIMARY_NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  className={({ isActive }) =>
                    `flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs lg:text-sm font-medium transition-all ${
                      isActive
                        ? 'bg-stone-900 text-white font-semibold shadow-xs dark:bg-indigo-600 dark:text-white'
                        : 'text-stone-600 hover:text-stone-900 hover:bg-stone-200/60 dark:text-slate-400 dark:hover:text-slate-100 dark:hover:bg-slate-800/70'
                    }`
                  }
                >
                  {({ isActive }) => (
                    <>
                      <Icon
                        className={`h-3.5 w-3.5 ${
                          isActive
                            ? 'text-white stroke-[2.25]'
                            : 'text-stone-400 dark:text-slate-500'
                        }`}
                      />
                      <span>{item.label}</span>
                      {isActive && <span className="sr-only">(current page)</span>}
                    </>
                  )}
                </NavLink>
              );
            })}
          </nav>
        </div>

        {/* Right: Controls & User Actions */}
        <div className="flex items-center gap-2">
          {/* Theme Selector Dropdown */}
          <div className="relative" ref={themeDropdownRef}>
            <button
              type="button"
              onClick={() => setIsThemeDropdownOpen((prev) => !prev)}
              aria-label={`Current theme: ${theme}. Click to change theme.`}
              aria-expanded={isThemeDropdownOpen}
              className="flex h-9 w-9 items-center justify-center rounded-xl border border-stone-200/90 bg-white text-stone-700 hover:bg-stone-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-slate-800 dark:bg-[#151821] dark:text-slate-300 dark:hover:bg-slate-800 transition-colors cursor-pointer"
            >
              {getThemeIcon(resolvedTheme)}
            </button>

            {isThemeDropdownOpen && (
              <div className="absolute right-0 mt-2 w-36 rounded-2xl border border-stone-200 bg-white p-1.5 shadow-lg dark:border-slate-800 dark:bg-[#151821] z-50">
                {(['light', 'dark', 'system'] as Theme[]).map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => {
                      setTheme(t);
                      setIsThemeDropdownOpen(false);
                    }}
                    className={`flex w-full items-center gap-2 px-2.5 py-1.5 text-xs font-medium rounded-xl capitalize transition-colors cursor-pointer ${
                      theme === t
                        ? 'bg-stone-900 text-white dark:bg-indigo-600'
                        : 'text-stone-700 hover:bg-stone-100 dark:text-slate-300 dark:hover:bg-slate-800'
                    }`}
                  >
                    {getThemeIcon(t)}
                    <span>{t}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Desktop User Profile Dropdown */}
          {user && (
            <div className="relative hidden sm:block" ref={profileDropdownRef}>
              <button
                type="button"
                onClick={() => setIsProfileDropdownOpen((prev) => !prev)}
                aria-expanded={isProfileDropdownOpen}
                aria-label="User account menu"
                className="flex items-center gap-2 rounded-xl border border-stone-200/90 bg-white py-1.5 px-3 text-xs font-medium text-stone-700 hover:bg-stone-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-slate-800 dark:bg-[#151821] dark:text-slate-200 dark:hover:bg-slate-800 transition-colors cursor-pointer"
              >
                <div className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300 text-[10px] font-bold">
                  {(user.email || 'U').charAt(0).toUpperCase()}
                </div>
                <span className="max-w-[120px] truncate">{user.email || 'User'}</span>
                <ChevronDown className="h-3.5 w-3.5 text-stone-400" />
              </button>

              {isProfileDropdownOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-2xl border border-stone-200 bg-white p-1.5 shadow-lg dark:border-slate-800 dark:bg-[#151821] z-50">
                  <div className="px-3 py-2 border-b border-stone-100 dark:border-slate-800">
                    <p className="text-[11px] font-medium text-stone-400 dark:text-slate-500">
                      Signed in as
                    </p>
                    <p className="text-xs font-semibold text-stone-900 dark:text-white truncate">
                      {user.email || 'Authenticated User'}
                    </p>
                  </div>
                  <div className="py-1">
                    <Link
                      to="/settings"
                      onClick={() => setIsProfileDropdownOpen(false)}
                      className="flex items-center gap-2 px-3 py-2 text-xs font-medium text-stone-700 hover:bg-stone-100 rounded-xl dark:text-slate-300 dark:hover:bg-slate-800 transition-colors"
                    >
                      <Settings className="h-3.5 w-3.5 text-stone-400" />
                      <span>Profile & Settings</span>
                    </Link>
                    <Link
                      to="/about"
                      onClick={() => setIsProfileDropdownOpen(false)}
                      className="flex items-center gap-2 px-3 py-2 text-xs font-medium text-stone-700 hover:bg-stone-100 rounded-xl dark:text-slate-300 dark:hover:bg-slate-800 transition-colors"
                    >
                      <Info className="h-3.5 w-3.5 text-stone-400" />
                      <span>How LUNA Works</span>
                    </Link>
                  </div>
                  <div className="pt-1 border-t border-stone-100 dark:border-slate-800">
                    <button
                      type="button"
                      onClick={handleLogout}
                      className="flex w-full items-center gap-2 px-3 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50 rounded-xl dark:text-rose-400 dark:hover:bg-rose-950/40 transition-colors cursor-pointer"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      <span>Log out</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Desktop Direct Logout Button */}
          {user && (
            <button
              type="button"
              onClick={handleLogout}
              className="hidden sm:inline-flex items-center gap-1.5 rounded-xl border border-stone-200/90 bg-white py-1.5 px-3 text-xs font-medium text-stone-600 hover:bg-stone-100 hover:text-rose-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-slate-800 dark:bg-[#151821] dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-rose-400 transition-colors cursor-pointer"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Log out</span>
            </button>
          )}

          {/* Mobile Menu Hamburger */}
          <button
            type="button"
            onClick={() => setIsMobileMenuOpen((prev) => !prev)}
            aria-expanded={isMobileMenuOpen}
            aria-label="Toggle navigation menu"
            className="flex md:hidden h-9 w-9 items-center justify-center rounded-xl border border-stone-200/90 bg-white text-stone-700 hover:bg-stone-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-slate-800 dark:bg-[#151821] dark:text-slate-300 dark:hover:bg-slate-800 transition-colors cursor-pointer"
          >
            {isMobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer Navigation */}
      {isMobileMenuOpen && (
        <div className="md:hidden border-t border-stone-200/80 bg-white dark:border-slate-800 dark:bg-[#151821] px-4 pt-3 pb-5 space-y-3 shadow-xl">
          {user && (
            <div className="flex items-center gap-2.5 px-3 py-2 rounded-xl bg-stone-50 dark:bg-slate-800/50 border border-stone-200/60 dark:border-slate-800">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300 text-xs font-bold">
                {(user.email || 'U').charAt(0).toUpperCase()}
              </div>
              <div className="flex flex-col min-w-0">
                <span className="text-xs font-semibold text-stone-900 dark:text-white truncate">
                  {user.email || 'Authenticated User'}
                </span>
                <span className="text-[10px] text-stone-500 dark:text-slate-400">
                  Signed in
                </span>
              </div>
            </div>
          )}

          <nav className="flex flex-col space-y-1" aria-label="Mobile Navigation">
            {PRIMARY_NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  onClick={() => setIsMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                      isActive
                        ? 'bg-stone-900 text-white font-semibold dark:bg-indigo-600'
                        : 'text-stone-700 hover:bg-stone-100 dark:text-slate-300 dark:hover:bg-slate-800'
                    }`
                  }
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}

            <div className="pt-2 border-t border-stone-200/60 dark:border-slate-800 space-y-1">
              <NavLink
                to="/settings"
                onClick={() => setIsMobileMenuOpen(false)}
                className="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-stone-700 hover:bg-stone-100 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Settings className="h-4 w-4 text-stone-400" />
                <span>Profile & Settings</span>
              </NavLink>
              <NavLink
                to="/about"
                onClick={() => setIsMobileMenuOpen(false)}
                className="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-stone-700 hover:bg-stone-100 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Info className="h-4 w-4 text-stone-400" />
                <span>How LUNA Works</span>
              </NavLink>
            </div>

            <div className="pt-2 border-t border-stone-200/60 dark:border-slate-800">
              <button
                type="button"
                onClick={handleLogout}
                className="flex w-full items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/40"
              >
                <LogOut className="h-4 w-4" />
                <span>Log out</span>
              </button>
            </div>
          </nav>
        </div>
      )}
    </header>
  );
};
