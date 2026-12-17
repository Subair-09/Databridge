import React from 'react';
import { Check } from 'lucide-react';

interface MigrationStepperProps {
  currentStep: number;
  onStepClick?: (step: number) => void;
  maxReachedStep: number;
}

const STEPS = [
  { id: 1, title: 'Connect Source', subtitle: 'MongoDB URI' },
  { id: 2, title: 'Select Data', subtitle: 'Databases & Collections' },
  { id: 3, title: 'Configure Options', subtitle: 'Schema & Mapping' },
  { id: 4, title: 'Review & Start', subtitle: 'Confirm & Export' },
];

export const MigrationStepper: React.FC<MigrationStepperProps> = ({
  currentStep,
  onStepClick,
  maxReachedStep,
}) => {
  return (
    <div className="bg-white rounded-2xl border border-slate-200/75 shadow-card px-5 py-4">
      <ol className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {STEPS.map((step, idx) => {
          const isCompleted = currentStep > step.id;
          const isActive = currentStep === step.id;
          const clickable = Boolean(onStepClick && step.id <= maxReachedStep && step.id !== currentStep);

          return (
            <li key={step.id} className="relative flex items-center gap-3">
              <button
                type="button"
                disabled={!clickable}
                onClick={() => clickable && onStepClick?.(step.id)}
                className={`flex items-center gap-3 text-left w-full rounded-xl p-1.5 transition-colors ${
                  clickable ? 'hover:bg-[#F5F8FE] cursor-pointer' : 'cursor-default'
                }`}
              >
                <div
                  className={`w-9 h-9 rounded-full flex items-center justify-center text-sm font-extrabold shrink-0 transition-all ${
                    isCompleted
                      ? 'bg-[#10B981] text-white'
                      : isActive
                      ? 'bg-[#1677F2] text-white ring-4 ring-blue-100'
                      : 'bg-slate-100 text-slate-400 border border-slate-200'
                  }`}
                >
                  {isCompleted ? <Check className="w-4.5 h-4.5" /> : step.id}
                </div>
                <div className="min-w-0">
                  <div
                    className={`text-xs font-extrabold truncate ${
                      isActive
                        ? 'text-[#1677F2]'
                        : isCompleted
                        ? 'text-[#10264D]'
                        : 'text-slate-400'
                    }`}
                  >
                    {step.title}
                  </div>
                  <div className="text-[11px] text-slate-500 truncate">{step.subtitle}</div>
                </div>
              </button>
              {idx < STEPS.length - 1 && (
                <div
                  className={`hidden lg:block h-0.5 w-6 shrink-0 ${
                    currentStep > step.id ? 'bg-[#10B981]' : 'bg-slate-200'
                  }`}
                />
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
};
