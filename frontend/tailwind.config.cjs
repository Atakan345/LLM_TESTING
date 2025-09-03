module.exports = {
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: '#0ea5e9', // sky-500 used as the brand color
          dark: '#0284c7', // darker hover/active shade
        },
      },
    },
  },
  plugins: [],
}