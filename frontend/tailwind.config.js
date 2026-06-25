/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        aurora: {
          bg:      "#0a0f1e",
          surface: "#111827",
          card:    "#1a2236",
          border:  "#1e3a5f",
          accent:  "#0ea5e9",
          green:   "#10b981",
          amber:   "#f59e0b",
          red:     "#ef4444",
          purple:  "#8b5cf6",
        }
      },
      fontFamily: {
        mono: ["JetBrains Mono", "Fira Code", "monospace"],
      },
    },
  },
  plugins: [],
}
