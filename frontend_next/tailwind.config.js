/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Be Vietnam Pro"', '-apple-system', 'BlinkMacSystemFont', 'system-ui', 'sans-serif'],
        serif: ['"Newsreader"', 'Georgia', 'serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      colors: {
        brand: {
          50: '#eef2ff',
          100: '#e0e7ff',
          500: '#4f46e5',
          600: '#4338ca',
          700: '#3730a3',
        },
        carbon: '#0F1115',
        obsidian: '#0A0D14',
      },
      boxShadow: {
        soft: '0 2px 12px -2px rgba(15, 17, 21, 0.06), 0 1px 3px 0 rgba(15, 17, 21, 0.04)',
        card: '0 10px 30px -10px rgba(15, 17, 21, 0.08)',
      },
    },
  },
  plugins: [],
};
