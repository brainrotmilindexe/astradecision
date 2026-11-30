/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        midnight: "#0B1020",
        cosmic: "#17132E",
        cyan: "#22D3EE",
        turquoise: "#14F1C5",
        violet: "#8B5CF6",
        ultraviolet: "#B46CFF",
        coral: "#FF6B6B",
        amber: "#FFBE55",
        lime: "#B9F34A",
        bone: "#F5F4FF",
      },
      fontFamily: {
        display: ["'Space Grotesk'", "system-ui", "sans-serif"],
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["'JetBrains Mono'", "ui-monospace", "monospace"],
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(34,211,238,0.18), 0 18px 50px -18px rgba(34,211,238,0.45)",
      },
    },
  },
  plugins: [],
};
