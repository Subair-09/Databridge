import React from 'react';
import { Database } from 'lucide-react';

interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon,
  title,
  description,
  action,
}) => (
  <div className="flex flex-col items-center justify-center text-center py-12 px-6">
    <div className="w-14 h-14 rounded-2xl bg-[#EAF3FF] text-[#1677F2] flex items-center justify-center mb-4">
      {icon || <Database className="w-7 h-7" />}
    </div>
    <h3 className="text-base font-bold text-[#10264D]">{title}</h3>
    <p className="text-sm text-slate-500 mt-1.5 max-w-md">{description}</p>
    {action && <div className="mt-5">{action}</div>}
  </div>
);
