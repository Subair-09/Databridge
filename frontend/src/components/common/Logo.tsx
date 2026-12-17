import React from 'react';

interface LogoProps {
  variant?: 'light' | 'dark';
  showTagline?: boolean;
  size?: 'sm' | 'md' | 'lg';
}

export const Logo: React.FC<LogoProps> = ({
  variant = 'dark',
  showTagline = true,
  size = 'md',
}) => {
  const iconDim = size === 'lg' ? 48 : size === 'sm' ? 32 : 38;
  const titleCls =
    size === 'lg' ? 'text-2xl' : size === 'sm' ? 'text-lg' : 'text-xl';

  return (
    <div className="flex items-center gap-3 select-none">
      <svg
        width={iconDim}
        height={iconDim}
        viewBox="0 0 48 48"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="dbCyl" x1="8" y1="6" x2="36" y2="38" gradientUnits="userSpaceOnUse">
            <stop stopColor="#3B9EFF" />
            <stop offset="1" stopColor="#1677F2" />
          </linearGradient>
          <linearGradient id="dbArrow" x1="12" y1="22" x2="42" y2="42" gradientUnits="userSpaceOnUse">
            <stop stopColor="#34D399" />
            <stop offset="1" stopColor="#10B981" />
          </linearGradient>
        </defs>
        <ellipse cx="22" cy="11" rx="13" ry="5" fill="#60B2FF" />
        <path
          d="M9 11V19C9 21.76 14.82 24 22 24C29.18 24 35 21.76 35 19V11"
          fill="url(#dbCyl)"
        />
        <path
          d="M9 19V27C9 29.76 14.82 32 22 32C29.18 32 35 29.76 35 27V19"
          fill="#1263CC"
        />
        <path
          d="M9 27V34C9 36.76 14.82 39 22 39C25.5 39 28.6 38.45 31 37.55"
          stroke="#1677F2"
          strokeWidth="3.2"
          strokeLinecap="round"
        />
        <path
          d="M39 22C39 30.2 33.4 36.8 25.5 38.5L27.5 34.5L21 39.2L26.8 43L25.8 40.3C35 38.4 42 30.8 42 22H39Z"
          fill="url(#dbArrow)"
        />
        <path
          d="M36.5 16.5L43 21.5H38.8C38.4 19.6 37.6 17.9 36.5 16.5Z"
          fill="#34D399"
        />
      </svg>
      <div className="leading-tight">
        <div className={`${titleCls} font-extrabold tracking-tight`}>
          <span className={variant === 'light' ? 'text-white' : 'text-[#082B60]'}>Data</span>
          <span className="text-[#2E90FF]">Bridge</span>
        </div>
        {showTagline && (
          <div
            className={`text-[11px] font-medium tracking-wide ${
              variant === 'light' ? 'text-blue-200/80' : 'text-slate-500'
            }`}
          >
            Extract. Transform. Migrate.
          </div>
        )}
      </div>
    </div>
  );
};
