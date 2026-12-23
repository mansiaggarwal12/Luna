import React from 'react';
import { Moon, CalendarDays, ShieldCheck, Sparkles } from 'lucide-react';

interface AuthShowcaseLayoutProps {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footerNote: string;
}

export const AuthShowcaseLayout: React.FC<AuthShowcaseLayoutProps> = ({
  title,
  subtitle,
  children,
  footerNote,
}) => {
  return (
    <div className="min-h-screen bg-[#FAF8F5] dark:bg-[#0D0F14] text-stone-900 dark:text-slate-100 flex flex-col lg:flex-row">
      {/* Left: Calm Editorial Welcome Showcase (Desktop) */}
      <div className="hidden lg:flex lg:w-[52%] flex-col justify-between p-12 xl:p-16 bg-gradient-to-br from-[#F3EFE8] via-[#FAF8F5] to-[#ECEEF8] dark:from-[#121520] dark:via-[#0D0F14] dark:to-[#161929] border-r border-stone-200/80 dark:border-slate-800/80">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-stone-900 text-white dark:bg-indigo-600 shadow-xs">
            <Moon className="h-5 w-5 fill-white/25" />
          </div>
          <span className="text-xl font-bold tracking-tight">LUNA</span>
        </div>

        <div className="max-w-lg space-y-8 my-auto py-8">
          <div className="space-y-4">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-stone-300/80 bg-white/80 px-3 py-1 text-xs font-medium text-stone-700 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-300">
              <Sparkles className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
              Calendar-first statistical cycle tracking
            </span>
            <h2 className="text-4xl font-bold tracking-tight text-stone-900 dark:text-white leading-[1.15]">
              Understand your rhythm, honestly and calmly.
            </h2>
            <p className="text-base text-stone-600 dark:text-slate-400 leading-relaxed">
              Mark your period directly on the calendar. LUNA learns from your own cycle history and shares calibrated forecast windows—never false certainty.
            </p>
          </div>

          {/* Minimalist Interactive-Style Preview Card */}
          <div className="rounded-3xl border border-stone-200/90 bg-white/90 p-5 shadow-xs dark:border-slate-800 dark:bg-[#151821]/90 space-y-4">
            <div className="flex items-center justify-between text-xs font-semibold text-stone-700 dark:text-slate-300">
              <span>Sample Cycle Rhythm View</span>
              <span className="text-stone-400 dark:text-slate-500 font-normal">Illustrative layout</span>
            </div>
            <div className="grid grid-cols-7 gap-1.5 text-center text-[11px] tabular-nums">
              {[
                { d: 1, t: 'period' },
                { d: 2, t: 'period' },
                { d: 3, t: 'period' },
                { d: 4, t: 'period' },
                { d: 5, t: 'period' },
                { d: 6, t: 'normal' },
                { d: 7, t: 'normal' },
                { d: 8, t: 'normal' },
                { d: 9, t: 'normal' },
                { d: 10, t: 'fertile' },
                { d: 11, t: 'fertile' },
                { d: 12, t: 'fertile' },
                { d: 13, t: 'fertile' },
                { d: 14, t: 'ov' },
              ].map((cell) => (
                <div
                  key={cell.d}
                  className={`rounded-xl py-2 font-medium border ${
                    cell.t === 'period'
                      ? 'bg-[#C84B59] text-white border-[#B33D4B]'
                      : cell.t === 'ov'
                        ? 'bg-teal-50 text-teal-900 border-teal-500 ring-1 ring-teal-500 dark:bg-teal-950/50 dark:text-teal-200'
                        : cell.t === 'fertile'
                          ? 'bg-teal-50/70 text-teal-800 border-teal-200/70 dark:bg-teal-950/30 dark:text-teal-300 dark:border-teal-900/50'
                          : 'bg-stone-50 text-stone-600 border-transparent dark:bg-slate-800/50 dark:text-slate-400'
                  }`}
                >
                  {cell.d}
                </div>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-4 text-[11px] text-stone-500 dark:text-slate-400 pt-1">
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-[#C84B59]" /> Recorded period
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-teal-100 border border-teal-400" /> Fertile window
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full border-2 border-teal-600" /> Est. ovulation
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4 pt-2">
            <div className="flex items-start gap-2.5">
              <CalendarDays className="h-4 w-4 text-[#C84B59] shrink-0 mt-0.5" />
              <div className="text-xs">
                <p className="font-semibold text-stone-800 dark:text-slate-200">Tap-to-log calendar</p>
                <p className="text-stone-500 dark:text-slate-400">Select period days directly with zero form clutter.</p>
              </div>
            </div>
            <div className="flex items-start gap-2.5">
              <ShieldCheck className="h-4 w-4 text-teal-600 dark:text-teal-400 shrink-0 mt-0.5" />
              <div className="text-xs">
                <p className="font-semibold text-stone-800 dark:text-slate-200">Private by architecture</p>
                <p className="text-stone-500 dark:text-slate-400">Isolated user records, exportable or erasable anytime.</p>
              </div>
            </div>
          </div>
        </div>

        <p className="text-xs text-stone-500 dark:text-slate-500">
          For personal awareness only — not intended for clinical diagnosis or contraception.
        </p>
      </div>

      {/* Right: Auth Card */}
      <div className="flex-1 flex flex-col justify-center items-center px-5 py-10 sm:px-8">
        <div className="w-full max-w-md space-y-6">
          <div className="text-center lg:text-left space-y-2">
            <div className="inline-flex lg:hidden h-11 w-11 items-center justify-center rounded-2xl bg-stone-900 text-white dark:bg-indigo-600 shadow-xs mx-auto">
              <Moon className="h-5 w-5 fill-white/25" />
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-stone-900 dark:text-white">
              {title}
            </h1>
            <p className="text-sm text-stone-600 dark:text-slate-400">{subtitle}</p>
          </div>

          <div className="rounded-3xl border border-stone-200/90 bg-white p-6 sm:p-7 shadow-xs dark:border-slate-800 dark:bg-[#151821]">
            {children}
          </div>

          <p className="text-center text-xs text-stone-500 dark:text-slate-500">
            {footerNote}
          </p>
        </div>
      </div>
    </div>
  );
};
