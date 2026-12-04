/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#F7F9FC', sidebar: '#101B2D', ink: '#172033', muted: '#64748B',
        brand: '#2563EB', teal: '#0D9488', ok: '#16A34A', warn: '#D97706', danger: '#DC2626', line: '#E2E8F0',
      },
      fontFamily: { sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'] },
      boxShadow: { card: '0 1px 2px rgba(16,27,45,0.04), 0 1px 3px rgba(16,27,45,0.06)' },
    },
  },
  plugins: [],
};
