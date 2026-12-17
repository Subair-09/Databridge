/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#082B60',
          900: '#061F46',
          800: '#082B60',
          700: '#0D3B80',
        },
        brand: {
          DEFAULT: '#1677F2',
          hover: '#1263CC',
          soft: '#EAF3FF',
          surface: '#F5F8FE',
          dark: '#10264D',
        },
        success: '#10B981',
        warning: '#F59E0B',
        danger: '#EF4444',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      boxShadow: {
        card: '0 2px 12px -2px rgba(8, 43, 96, 0.06), 0 1px 3px rgba(8, 43, 96, 0.04)',
        'card-hover': '0 10px 24px -6px rgba(8, 43, 96, 0.12)',
      },
    },
  },
  plugins: [],
};
