import React from 'react';

interface PageContainerProps {
  children: React.ReactNode;
  className?: string;
}

export const PageContainer: React.FC<PageContainerProps> = ({ children, className = '' }) => (
  <div className={`max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6 ${className}`}>
    {children}
  </div>
);
