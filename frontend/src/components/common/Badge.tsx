import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Loader2,
  XCircle,
  Ban,
} from 'lucide-react';

interface BadgeProps {
  variant?: 'success' | 'warning' | 'danger' | 'info' | 'neutral';
  children: React.ReactNode;
  icon?: React.ReactNode;
  className?: string;
}

const STYLES: Record<NonNullable<BadgeProps['variant']>, string> = {
  success: 'bg-emerald-50 text-emerald-700 border-emerald-200/80',
  warning: 'bg-amber-50 text-amber-700 border-amber-200/80',
  danger: 'bg-red-50 text-red-700 border-red-200/80',
  info: 'bg-[#EAF3FF] text-[#1677F2] border-blue-200/80',
  neutral: 'bg-slate-100 text-slate-600 border-slate-200/80',
};

export const Badge: React.FC<BadgeProps> = ({
  variant = 'neutral',
  children,
  icon,
  className = '',
}) => (
  <span
    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border ${STYLES[variant]} ${className}`}
  >
    {icon}
    {children}
  </span>
);

export const MigrationStatusBadge: React.FC<{ status: string }> = ({ status }) => {
  switch (status) {
    case 'completed':
      return (
        <Badge variant="success" icon={<CheckCircle2 className="w-3.5 h-3.5" />}>
          Completed
        </Badge>
      );
    case 'completed_with_errors':
      return (
        <Badge variant="warning" icon={<AlertTriangle className="w-3.5 h-3.5" />}>
          Completed with Errors
        </Badge>
      );
    case 'failed':
      return (
        <Badge variant="danger" icon={<XCircle className="w-3.5 h-3.5" />}>
          Failed
        </Badge>
      );
    case 'cancelled':
      return (
        <Badge variant="neutral" icon={<Ban className="w-3.5 h-3.5" />}>
          Cancelled
        </Badge>
      );
    case 'connecting':
    case 'running':
    case 'validating':
      return (
        <Badge variant="info" icon={<Loader2 className="w-3.5 h-3.5 animate-spin" />}>
          {status.charAt(0).toUpperCase() + status.slice(1)}
        </Badge>
      );
    default:
      return (
        <Badge variant="neutral" icon={<Clock className="w-3.5 h-3.5" />}>
          Pending
        </Badge>
      );
  }
};
