/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        gov: {
          navy: "#0F2942",
          saffron: "#D97706",
          emerald: "#047857",
          slate: "#F4F6F9",
        },
      },
    },
  },
  plugins: [],
};
