import React, { useState } from 'react';
import {
  Info,
  GitBranch,
  BrainCircuit,
  AlertTriangle,
  Layers,
  ChevronDown,
} from 'lucide-react';

export const AboutPage: React.FC = () => {
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const pipelineSteps = [
    { title: 'Calendar Period Logging', desc: 'Select bleeding days directly on the calendar; consecutive periods complete cycle durations automatically.' },
    { title: 'Feature Engineering', desc: 'Exponential moving averages, shrinkage toward population priors, and cycle-to-cycle lag features.' },
    { title: 'Participant-Grouped ML Models', desc: 'Frozen shrinkage & regression models trained with participant-grouped cross-validation.' },
    { title: 'Conformal Uncertainty Intervals', desc: 'Empirical intervals calibrated at 80%, 90%, and 95% nominal confidence levels.' },
    { title: 'Coherent Joint Regions', desc: 'Enforces physiological phase coherence (cycle length >= ovulation day + 1 day).' },
    { title: 'Actual Outcome Audit', desc: 'Post-cycle evaluation records true cycle outcomes to audit empirical accuracy.' },
  ];

  const faqs = [
    {
      q: 'Why does LUNA show a date range instead of one exact day?',
      a: 'Natural human cycles vary month to month. Conformal intervals show the plausible range around the point estimate so you can plan with realistic expectations rather than false precision.',
    },
    {
      q: 'What happens if I have only logged one period so far?',
      a: 'LUNA saves your active period safely without inventing fake past cycle lengths. Predictions start from population shrinkage baselines and adapt smoothly as completed cycles accumulate.',
    },
    {
      q: 'Can LUNA be used for contraception or medical diagnosis?',
      a: 'No. LUNA is strictly a personal statistical tracking application. Always consult a qualified healthcare professional for medical advice or contraception.',
    },
  ];

  return (
    <div className="max-w-4xl space-y-8 animate-in fade-in duration-200">
      {/* Header */}
      <div className="flex flex-col gap-1 border-b border-stone-200/80 pb-5 dark:border-slate-800">
        <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
          <Info className="h-4 w-4" />
          <span className="text-xs font-semibold uppercase tracking-wider">Methodology & Transparency</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-stone-900 dark:text-white">
          About Project LUNA
        </h1>
        <p className="text-sm text-stone-600 dark:text-slate-400">
          How LUNA pairs calendar-first tracking with uncertainty-aware statistical cycle forecasting.
        </p>
      </div>

      {/* Section 1: Overview */}
      <section aria-labelledby="what-is-luna-heading" className="rounded-3xl border border-stone-200/90 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-[#151821] space-y-3">
        <div className="flex items-center gap-2 text-stone-900 dark:text-white">
          <BrainCircuit className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
          <h2 id="what-is-luna-heading" className="text-base font-bold">
            What is LUNA?
          </h2>
        </div>
        <p className="text-sm text-stone-600 dark:text-slate-300 leading-relaxed">
          LUNA is an uncertainty-aware menstrual cycle tracker. Instead of assuming a rigid 28-day clock, LUNA combines your recorded calendar observations with shrinkage estimators and calibrated conformal intervals to forecast future cycle lengths and ovulation timing transparently.
        </p>
      </section>

      {/* Section 2: Pipeline */}
      <section aria-labelledby="pipeline-heading" className="rounded-3xl border border-stone-200/90 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-[#151821] space-y-5">
        <div className="flex items-center gap-2 text-stone-900 dark:text-white border-b border-stone-100 pb-3 dark:border-slate-800">
          <GitBranch className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
          <h2 id="pipeline-heading" className="text-base font-bold">
            Calendar-to-Forecast Pipeline
          </h2>
        </div>

        <div className="relative pl-7 space-y-5 before:absolute before:left-3 before:top-2 before:bottom-2 before:w-0.5 before:bg-indigo-200 dark:before:bg-indigo-900/60">
          {pipelineSteps.map((step, idx) => (
            <div key={step.title} className="relative flex items-start gap-4">
              <div className="absolute -left-7 flex h-6 w-6 items-center justify-center rounded-full bg-stone-900 dark:bg-indigo-600 text-white text-[11px] font-bold">
                {idx + 1}
              </div>
              <div className="space-y-0.5 pt-0.5">
                <h3 className="text-xs font-bold text-stone-900 dark:text-white">{step.title}</h3>
                <p className="text-xs text-stone-500 dark:text-slate-400">{step.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Section 3: Interactive Expandable FAQs */}
      <section aria-labelledby="faq-heading" className="rounded-3xl border border-stone-200/90 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-[#151821] space-y-3">
        <div className="flex items-center gap-2 text-stone-900 dark:text-white border-b border-stone-100 pb-3 dark:border-slate-800">
          <Layers className="h-5 w-5 text-teal-600 dark:text-teal-400" />
          <h2 id="faq-heading" className="text-base font-bold">
            Frequently Asked Questions
          </h2>
        </div>

        <div className="space-y-2">
          {faqs.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div
                key={item.q}
                className="rounded-2xl border border-stone-200/80 dark:border-slate-800 overflow-hidden"
              >
                <button
                  type="button"
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  aria-expanded={isOpen}
                  className="flex w-full items-center justify-between px-4 py-3 text-left text-xs font-semibold text-stone-800 dark:text-slate-200 hover:bg-stone-50 dark:hover:bg-slate-900/50 transition-colors cursor-pointer"
                >
                  <span>{item.q}</span>
                  <ChevronDown
                    className={`h-4 w-4 text-stone-400 transition-transform ${isOpen ? 'rotate-180' : ''}`}
                  />
                </button>
                {isOpen && (
                  <div className="px-4 pb-3.5 text-xs text-stone-600 dark:text-slate-400 leading-relaxed border-t border-stone-100 dark:border-slate-800/70 pt-2.5">
                    {item.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      <div className="flex items-start gap-3 rounded-2xl border border-amber-200/80 bg-amber-50/70 p-4 text-xs text-amber-950 dark:border-amber-900/50 dark:bg-amber-950/20 dark:text-amber-200">
        <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600 mt-0.5" />
        <p>
          LUNA provides statistical tracking estimates for personal awareness only and does not offer medical advice, diagnosis, or contraception guidance.
        </p>
      </div>
    </div>
  );
};

export default AboutPage;
