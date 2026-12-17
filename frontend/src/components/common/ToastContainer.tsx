import React from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';
import { useToast } from '../../contexts/ToastContext';

const ICONS = {
  success: <CheckCircle2 className="w-5 h-5 text-[#10B981] shrink-0" />,
  error: <XCircle className="w-5 h-5 text-[#EF4444] shrink-0" />,
  warning: <AlertTriangle className="w-5 h-5 text-[#F59E0B] shrink-0" />,
  info: <Info className="w-5 h-5 text-[#1677F2] shrink-0" />,
};

export const ToastContainer: React.FC = () => {
  const { toasts, dismissToast } = useToast();
  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-sm w-full pointer-events-none">
      {toasts.map((t) => (
        <div
          key={t.id}
          className="pointer-events-auto flex items-start gap-3 bg-white border border-slate-200/90 shadow-xl rounded-xl p-4"
        >
          {ICONS[t.type]}
          <div className="flex-1 min-w-0">
            <div className="text-sm font-bold text-[#10264D]">{t.title}</div>
            {t.message && <p className="text-xs text-slate-600 mt-0.5 break-words">{t.message}</p>}
          </div>
          <button
            type="button"
            onClick={() => dismissToast(t.id)}
            className="text-slate-400 hover:text-slate-600 p-0.5"
            aria-label="Dismiss notification"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      ))}
    </div>
  );
};
