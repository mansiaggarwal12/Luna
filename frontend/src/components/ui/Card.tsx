import React from 'react';

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
}

export const Card: React.FC<CardProps> = ({ children, className = '', ...props }) => {
  return (
    <div
      className={`rounded-2xl border border-stone-200/90 bg-white p-6 shadow-xs dark:border-slate-800/90 dark:bg-[#151821] transition-colors ${className}`}
      {...props}
    >
      {children}
    </div>
  );
};
