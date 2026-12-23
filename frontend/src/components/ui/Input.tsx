import React from 'react';

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
  id: string;
  helperText?: string;
}

export const Input: React.FC<InputProps> = ({
  label,
  error,
  id,
  helperText,
  className = '',
  ...props
}) => {
  const errorId = error ? `${id}-error` : undefined;
  const helperId = helperText ? `${id}-helper` : undefined;

  return (
    <div className="w-full space-y-1.5">
      <label
        htmlFor={id}
        className="block text-sm font-medium text-stone-700 dark:text-slate-300"
      >
        {label}
      </label>
      <input
        id={id}
        aria-invalid={!!error}
        aria-describedby={errorId || helperId}
        className={`w-full rounded-xl border bg-white dark:bg-slate-900/70 px-3.5 py-2.5 text-sm text-stone-900 dark:text-slate-100 shadow-xs transition-colors placeholder:text-stone-400 dark:placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-offset-1 dark:focus:ring-offset-slate-900 ${
          error
            ? 'border-rose-400 focus:border-rose-500 focus:ring-rose-500'
            : 'border-stone-300 dark:border-slate-700 focus:border-indigo-500 focus:ring-indigo-500'
        } ${className}`}
        {...props}
      />
      {error && (
        <p id={errorId} className="text-xs text-rose-600 dark:text-rose-400 font-medium">
          {error}
        </p>
      )}
      {helperText && !error && (
        <p id={helperId} className="text-xs text-stone-500 dark:text-slate-400">
          {helperText}
        </p>
      )}
    </div>
  );
};
