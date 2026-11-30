/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: "#E10600", dark: "#B30500", tint: "#FDECEC" },
        ink: { DEFAULT: "#202729", soft: "#5B6468" },
        line: "#E2E4E6",
        paper: "#F5F6F7",
      },
      fontFamily: { sans: ["Poppins", "ui-sans-serif", "system-ui", "sans-serif"] },
    },
  },
  plugins: [],
};
