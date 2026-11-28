/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      keyframes: {
        hudslide: { '0%': { transform: 'translateX(-100%)' }, '100%': { transform: 'translateX(300%)' } },
        toastin: { from: { opacity: '0', transform: 'translateY(8px)' }, to: { opacity: '1', transform: 'none' } },
      },
      colors: {
        risk: {
          low: '#22c55e',
          medium: '#eab308',
          high: '#f97316',
          critical: '#ef4444',
        },
        flood: 'rgba(59, 130, 246, 0.4)',
        road: {
          clear: '#22c55e',
          slow: '#eab308',
          congested: '#f97316',
          blocked: '#1f2937',
        },
      },
    },
  },
  plugins: [],
};
