import React from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BarChart3 } from 'lucide-react';
import type { DashboardActivity } from '../../types';

interface MigrationChartProps {
  data?: DashboardActivity;
  days: number;
  onDaysChange: (days: number) => void;
  isLoading?: boolean;
}

export const MigrationChart: React.FC<MigrationChartProps> = ({
  data,
  days,
  onDaysChange,
  isLoading,
}) => {
  const chartData = (data?.points || []).map((pt) => ({
    ...pt,
    label: new Date(pt.date + 'T00:00:00Z').toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
    }),
  }));

  return (
    <div className="bg-white rounded-2xl border border-slate-200/75 shadow-card p-5 flex flex-col">
      <div className="flex items-center justify-between gap-3 mb-4">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-[#EAF3FF] text-[#1677F2] flex items-center justify-center">
            <BarChart3 className="w-4.5 h-4.5" />
          </div>
          <div>
            <h3 className="text-base font-bold text-[#10264D]">Migration Overview</h3>
            <p className="text-xs text-slate-500">Daily migrations executed</p>
          </div>
        </div>

        <select
          value={days}
          onChange={(e) => onDaysChange(Number(e.target.value))}
          aria-label="Chart time range"
          className="text-xs font-semibold text-[#10264D] bg-[#F5F8FE] border border-slate-200 rounded-xl px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-[#1677F2]/25"
        >
          <option value={7}>Last 7 Days</option>
          <option value={14}>Last 14 Days</option>
          <option value={30}>Last 30 Days</option>
          <option value={60}>Last 60 Days</option>
        </select>
      </div>

      <div className="h-56 w-full">
        {isLoading ? (
          <div className="h-full w-full animate-pulse bg-slate-100 rounded-xl" />
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData} margin={{ top: 10, right: 12, left: -18, bottom: 0 }}>
              <defs>
                <linearGradient id="migAreaGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#1677F2" stopOpacity={0.28} />
                  <stop offset="95%" stopColor="#1677F2" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 11, fill: '#64748B' }}
                axisLine={false}
                tickLine={false}
                minTickGap={24}
              />
              <YAxis
                allowDecimals={false}
                tick={{ fontSize: 11, fill: '#64748B' }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#082B60',
                  border: 'none',
                  borderRadius: '12px',
                  color: '#FFFFFF',
                  fontSize: '12px',
                }}
                labelStyle={{ color: '#93C5FD', fontWeight: 700 }}
              />
              <Area
                type="monotone"
                dataKey="total"
                name="Migrations"
                stroke="#1677F2"
                strokeWidth={2.5}
                fill="url(#migAreaGrad)"
              />
            </AreaChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
};
