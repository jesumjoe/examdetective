/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        burgundy: {
          50: '#fdf4f6',
          100: '#fbe6ec',
          200: '#f5ccd8',
          300: '#eca1b8',
          400: '#df6b8f',
          500: '#c73a66',
          600: '#9e1940',
          700: '#800020',
          800: '#64001a',
          900: '#4a0014',
          950: '#2d000b',
        },
        brand: {
          50: '#fdf4f6',
          100: '#fbe6ec',
          200: '#f5ccd8',
          500: '#c73a66',
          600: '#9e1940',
          700: '#800020',
          900: '#4a0014',
        },
      },
    },
  },
  plugins: [],
};
