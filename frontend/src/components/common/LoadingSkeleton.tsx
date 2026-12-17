import React from 'react';

export const LoadingSkeleton: React.FC<{ className?: string }> = ({ className = 'h-4 w-full' }) => (
  <div className={`animate-pulse bg-slate-200/75 rounded-lg ${className}`} />
);

export const CardGridSkeleton: React.FC<{ count?: number }> = ({ count = 4 }) => (
  <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
    {Array.from({ length: count }).map((_, idx) => (
      <div key={idx} className="bg-white rounded-2xl p-5 shadow-card border border-slate-100 space-y-3">
        <LoadingSkeleton className="h-4 w-28" />
        <LoadingSkeleton className="h-8 w-20" />
        <LoadingSkeleton className="h-6 w-full" />
      </div>
    ))}
  </div>
);

export const TableSkeleton: React.FC<{ rows?: number }> = ({ rows = 5 }) => (
  <div className="space-y-3 p-5">
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="flex items-center gap-4">
        <LoadingSkeleton className="h-5 w-28" />
        <LoadingSkeleton className="h-5 flex-1" />
        <LoadingSkeleton className="h-5 w-24" />
        <LoadingSkeleton className="h-8 w-28 rounded-xl" />
      </div>
    ))}
  </div>
);
