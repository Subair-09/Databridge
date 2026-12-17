import React from 'react';

interface MetricCardProps {
  label: string;
  value: string | number;
  subtext?: string;
  tone: 'blue' | 'green' | 'red' | 'purple' | 'amber';
  icon: React.ReactNode;
}

const TONE_MAP = {
  blue: {
    bg: 'bg-gradient-to-br from-white via-[#F4F9FF] to-[#E6F1FF]',
    border: 'border-blue-100',
    iconBg: 'bg-[#1677F2] text-white',
    wave: '#1677F2',
    badge: 'text-[#1677F2] bg-blue-100/70',
  },
  green: {
    bg: 'bg-gradient-to-br from-white via-[#F2FDF8] to-[#E3FAEE]',
    border: 'border-emerald-100',
    iconBg: 'bg-[#10B981] text-white',
    wave: '#10B981',
    badge: 'text-emerald-700 bg-emerald-100/80',
  },
  red: {
    bg: 'bg-gradient-to-br from-white via-[#FFF5F5] to-[#FEE8E8]',
    border: 'border-red-100',
    iconBg: 'bg-[#EF4444] text-white',
    wave: '#EF4444',
    badge: 'text-red-700 bg-red-100/80',
  },
  purple: {
    bg: 'bg-gradient-to-br from-white via-[#F7F5FF] to-[#ECE8FF]',
    border: 'border-indigo-100',
    iconBg: 'bg-indigo-600 text-white',
    wave: '#6366F1',
    badge: 'text-indigo-700 bg-indigo-100/80',
  },
  amber: {
    bg: 'bg-gradient-to-br from-white via-[#FFFBF2] to-[#FEF3D6]',
    border: 'border-amber-100',
    iconBg: 'bg-[#F59E0B] text-white',
    wave: '#F59E0B',
    badge: 'text-amber-700 bg-amber-100/80',
  },
};

export const MetricCard: React.FC<MetricCardProps> = ({
  label,
  value,
  subtext,
  tone,
  icon,
}) => {
  const styles = TONE_MAP[tone];
  return (
    <div
      className={`relative overflow-hidden rounded-2xl p-5 border shadow-card hover:shadow-card-hover transition-shadow ${styles.bg} ${styles.border}`}
    >
      <div className="flex items-start justify-between gap-3 relative z-10">
        <div className="flex items-center gap-3.5">
          <div className={`w-11 h-11 rounded-2xl flex items-center justify-center shadow-sm ${styles.iconBg}`}>
            {icon}
          </div>
          <div>
            <div className="text-2xl font-extrabold text-[#10264D] tracking-tight">{value}</div>
            <div className="text-xs font-semibold text-slate-500 mt-0.5">{label}</div>
          </div>
        </div>
        {subtext && (
          <span className={`text-[11px] font-bold px-2.5 py-1 rounded-full ${styles.badge}`}>
            {subtext}
          </span>
        )}
      </div>
      {/* Subtle decorative sparkline wave */}
      <svg
        className="w-full h-7 mt-3 opacity-35"
        viewBox="0 0 240 32"
        fill="none"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path
          d="M0 24 C 30 14, 55 28, 90 18 C 125 8, 155 24, 190 14 C 215 7, 228 16, 240 10"
          stroke={styles.wave}
          strokeWidth="2.4"
          strokeLinecap="round"
        />
      </svg>
    </div>
  );
};
