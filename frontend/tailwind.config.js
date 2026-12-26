/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        finguard: {
          navy: "#0F172A",
          ink: "#1E293B",
          slate: "#475569",
          muted: "#64748B",
          surface: "#F8FAFC",
          border: "#E2E8F0",
          accent: "#0F766E",
          safe: "#059669",
          caution: "#D97706",
          risk: "#EA580C",
          critical: "#DC2626",
        },
      },
      fontFamily: {
        sans: ["Plus Jakarta Sans", "Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

