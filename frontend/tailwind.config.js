/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        gov: {
          navy: "#0F2942",
          saffron: "#D97706",
          emerald: "#047857",
          slate: "#F4F6F9",
        },
      },
      keyframes: {
        fadeSlideUp: {
          "0%": { opacity: "0", transform: "translateY(10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        floatOrb: {
          "0%, 100%": { transform: "translate3d(0, 0, 0) scale(1)" },
          "50%": { transform: "translate3d(24px, -18px, 0) scale(1.06)" },
        },
        floatOrbReverse: {
          "0%, 100%": { transform: "translate3d(0, 0, 0) scale(1)" },
          "50%": { transform: "translate3d(-22px, 20px, 0) scale(0.95)" },
        },
      },
      animation: {
        "fade-slide": "fadeSlideUp 0.35s cubic-bezier(0.16, 1, 0.3, 1) both",
        "float-orb": "floatOrb 14s ease-in-out infinite",
        "float-orb-reverse": "floatOrbReverse 18s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
