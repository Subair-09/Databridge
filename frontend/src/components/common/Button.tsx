import React from 'react';
import { Loader2 } from 'lucide-react';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'outline' | 'danger' | 'ghost' | 'success';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

const variantClasses: Record<NonNullable<ButtonProps['variant']>, string> = {
  primary:
    'bg-gradient-to-r from-[#1677F2] to-[#1263CC] text-white hover:from-[#1263CC] hover:to-[#0E51A8] shadow-sm shadow-blue-500/20 border border-transparent',
  secondary:
    'bg-[#EAF3FF] text-[#1677F2] hover:bg-[#D7E8FF] border border-blue-200/70',
  outline:
    'bg-white text-[#10264D] hover:bg-slate-50 border border-slate-200 shadow-xs',
  danger:
    'bg-[#EF4444] text-white hover:bg-red-600 border border-transparent shadow-sm',
  success:
    'bg-[#10B981] text-white hover:bg-emerald-600 border border-transparent shadow-sm',
  ghost: 'bg-transparent text-slate-600 hover:bg-slate-100 hover:text-[#10264D] border border-transparent',
};

const sizeClasses: Record<NonNullable<ButtonProps['size']>, string> = {
  sm: 'px-3 py-1.5 text-xs rounded-lg gap-1.5',
  md: 'px-4 py-2.5 text-sm rounded-xl gap-2',
  lg: 'px-6 py-3 text-sm rounded-xl gap-2',
};

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  isLoading = false,
  leftIcon,
  rightIcon,
  className = '',
  disabled,
  children,
  ...rest
}) => {
  return (
    <button
      disabled={disabled || isLoading}
      className={`inline-flex items-center justify-center font-semibold transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-[#1677F2]/30 disabled:opacity-55 disabled:cursor-not-allowed ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
      {...rest}
    >
      {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : leftIcon}
      <span>{children}</span>
      {!isLoading && rightIcon}
    </button>
  );
};
