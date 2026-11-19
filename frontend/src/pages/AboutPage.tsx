import React from 'react';
import {
  Info,
  GitBranch,
  BrainCircuit,
  Database,
  Code2,
  AlertTriangle,
  Layers,
  Sparkles,
} from 'lucide-react';

export const AboutPage: React.FC = () => {
  const pipelineSteps = [
    { title: 'Recorded Cycle History', desc: 'Sequential user-recorded cycle observations with strict quality bounds.' },
    { title: 'Feature Engineering', desc: 'Exponential moving averages, cycle variance shrinkage, and lag features.' },
    { title: 'Frozen Prediction Models', desc: 'Participant-grouped regression models (Ridge / LightGBM) frozen across experiments.' },
    { title: 'Calibrated Uncertainty', desc: 'Empirical conformal prediction intervals covering 80%, 90%, and 95% target regions.' },
    { title: 'Prediction Persisted', desc: 'Point forecasts and joint prediction intervals written to PostgreSQL with full provenance.' },
    { title: 'Actual Outcome Feedback', desc: 'Post-cycle linkage recording true cycle length and ovulation day.' },
    { title: 'Evaluation & Residual Audit', desc: 'Audited residual tracking (MAE, RMSE, signed error, empirical interval coverage).' },
  ];

  return (
    <div className="max-w-4xl space-y-10 animate-in fade-in duration-200">
      {/* Header */}
      <div className="flex flex-col gap-1 border-b border-slate-200/80 pb-5 dark:border-slate-800">
        <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
          <Info className="h-5 w-5" />
          <span className="text-xs font-semibold uppercase tracking-wider">System Architecture</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
          About Project LUNA
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Technical overview of LUNA's uncertainty-aware menstrual cycle forecasting architecture, machine learning methodology, and evaluation framework.
        </p>
      </div>

      {/* Section 1: What is LUNA? */}
      <section aria-labelledby="what-is-luna-heading" className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 space-y-3">
        <div className="flex items-center gap-2 text-slate-900 dark:text-white">
          <BrainCircuit className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
          <h2 id="what-is-luna-heading" className="text-base font-bold">
            What is LUNA?
          </h2>
        </div>
        <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
          LUNA is an uncertainty-aware statistical menstrual cycle tracking and prediction application. Rather than assuming deterministic 28-day cycles, LUNA uses empirical cycle history and participant-grouped statistical shrinkage models to estimate both point predictions and calibrated uncertainty intervals for future cycle length and ovulation timing.
        </p>
      </section>

      {/* Section 2: Visual Pipeline Flow */}
      <section aria-labelledby="pipeline-heading" className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 space-y-5">
        <div className="flex items-center gap-2 text-slate-900 dark:text-white border-b border-slate-100 pb-3 dark:border-slate-800">
          <GitBranch className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
          <h2 id="pipeline-heading" className="text-base font-bold">
            Prediction & Feedback Pipeline
          </h2>
        </div>

        <div className="relative pl-6 sm:pl-8 space-y-6 before:absolute before:left-3 sm:before:left-4 before:top-2 before:bottom-2 before:w-0.5 before:bg-indigo-200 dark:before:bg-indigo-900">
          {pipelineSteps.map((step, idx) => (
            <div key={step.title} className="relative flex items-start gap-4">
              <div className="absolute -left-6 sm:-left-8 flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-white text-[11px] font-bold shadow-xs">
                {idx + 1}
              </div>
              <div className="space-y-0.5 pt-0.5">
                <h3 className="text-xs font-bold text-slate-900 dark:text-white">
                  {step.title}
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {step.desc}
                </p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Section 3: Model Transparency */}
      <section aria-labelledby="transparency-heading" className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 space-y-4">
        <div className="flex items-center gap-2 text-slate-900 dark:text-white border-b border-slate-100 pb-3 dark:border-slate-800">
          <Layers className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
          <h2 id="transparency-heading" className="text-base font-bold">
            Methodology & Model Transparency
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-800/40 space-y-1.5">
            <h4 className="font-bold text-slate-800 dark:text-slate-200">
              Participant-Grouped Validation
            </h4>
            <p className="text-slate-500 dark:text-slate-400">
              All models are evaluated using GroupKFold cross-validation by participant to strictly avoid data leakage across individuals.
            </p>
          </div>

          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-800/40 space-y-1.5">
            <h4 className="font-bold text-slate-800 dark:text-slate-200">
              Empirical Baselines & Shrinkage
            </h4>
            <p className="text-slate-500 dark:text-slate-400">
              Adaptive James-Stein shrinkage blends global population priors into individual cycle history, maturing as more cycles are logged.
            </p>
          </div>

          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-800/40 space-y-1.5">
            <h4 className="font-bold text-slate-800 dark:text-slate-200">
              Conformal Prediction Calibration
            </h4>
            <p className="text-slate-500 dark:text-slate-400">
              Interval bounds are calibrated using non-conformity scores on held-out participant cycles to guarantee empirical coverage without assuming Gaussian normality.
            </p>
          </div>

          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-800/40 space-y-1.5">
            <h4 className="font-bold text-slate-800 dark:text-slate-200">
              Prediction Provenance & Immutability
            </h4>
            <p className="text-slate-500 dark:text-slate-400">
              Every generated forecast is frozen with timestamp, model version, and exact input features for reproducible auditability.
            </p>
          </div>
        </div>
      </section>

      {/* Section 4: Technology Stack */}
      <section aria-labelledby="technology-heading" className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 space-y-4">
        <div className="flex items-center gap-2 text-slate-900 dark:text-white border-b border-slate-100 pb-3 dark:border-slate-800">
          <Code2 className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
          <h2 id="technology-heading" className="text-base font-bold">
            Technology Stack
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div className="space-y-2">
            <div className="flex items-center gap-1.5 font-bold text-indigo-600 dark:text-indigo-400">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Frontend</span>
            </div>
            <ul className="space-y-1 text-slate-600 dark:text-slate-400">
              <li>&bull; React 19</li>
              <li>&bull; TypeScript</li>
              <li>&bull; Vite 8</li>
              <li>&bull; Tailwind CSS v4</li>
              <li>&bull; React Router v7</li>
              <li>&bull; TanStack Query v5</li>
              <li>&bull; Lucide React</li>
            </ul>
          </div>

          <div className="space-y-2">
            <div className="flex items-center gap-1.5 font-bold text-indigo-600 dark:text-indigo-400">
              <Database className="h-3.5 w-3.5" />
              <span>Backend & Database</span>
            </div>
            <ul className="space-y-1 text-slate-600 dark:text-slate-400">
              <li>&bull; FastAPI</li>
              <li>&bull; Python 3.13</li>
              <li>&bull; SQLAlchemy 2.x</li>
              <li>&bull; PostgreSQL 16</li>
              <li>&bull; Alembic Migrations</li>
              <li>&bull; JWT + Bcrypt Auth</li>
              <li>&bull; Pydantic v2</li>
            </ul>
          </div>

          <div className="space-y-2">
            <div className="flex items-center gap-1.5 font-bold text-indigo-600 dark:text-indigo-400">
              <BrainCircuit className="h-3.5 w-3.5" />
              <span>Machine Learning</span>
            </div>
            <ul className="space-y-1 text-slate-600 dark:text-slate-400">
              <li>&bull; pandas & NumPy</li>
              <li>&bull; scikit-learn</li>
              <li>&bull; LightGBM</li>
              <li>&bull; SHAP Explainability</li>
              <li>&bull; Conformal Calibration</li>
              <li>&bull; Frozen Artifact Engine</li>
            </ul>
          </div>
        </div>
      </section>

      {/* Section 5: Research & Statistical Disclaimer */}
      <section aria-labelledby="disclaimer-heading" className="rounded-2xl border border-amber-200 bg-amber-50/50 p-6 shadow-xs dark:border-amber-900/60 dark:bg-amber-950/20 space-y-2">
        <div className="flex items-center gap-2 text-amber-900 dark:text-amber-300">
          <AlertTriangle className="h-5 w-5 text-amber-600 dark:text-amber-400 shrink-0" />
          <h2 id="disclaimer-heading" className="text-sm font-bold">
            Statistical & Non-Clinical Disclaimer
          </h2>
        </div>
        <p className="text-xs text-amber-900/80 dark:text-amber-300/80 leading-relaxed">
          LUNA provides statistical estimates for personal information, cycle tracking, and research exploration only. It does not provide clinical diagnosis, medical recommendations, fertility-window guarantees, pregnancy prediction, or contraception. Always consult qualified healthcare professionals for medical advice regarding reproductive health.
        </p>
      </section>
    </div>
  );
};

export default AboutPage;
