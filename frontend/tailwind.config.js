/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        industrial: {
          background: '#0B0F14',
          secondary: '#151B23',
          card: '#1B2430',
          accent: '#35A7FF',
        },
      },
    },
  },
  plugins: [],
}
