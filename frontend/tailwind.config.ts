import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: "#1a1a2e", muted: "#5b5b70", faint: "#9a9aae" },
        accent: { DEFAULT: "#6C63FF", hover: "#5a51f0", soft: "#EFEEFF" },
        success: { DEFAULT: "#22C55E", soft: "#E9F9EF" },
        warning: { DEFAULT: "#F59E0B", soft: "#FEF5E6" },
        danger: { DEFAULT: "#EF4444", soft: "#FDECEC" },
        canvas: "#FAFAFA",
        line: "#ECECF2",
      },
      borderRadius: { card: "12px", btn: "8px", input: "6px" },
      boxShadow: { card: "0 1px 3px rgba(0,0,0,0.08)" },
      fontFamily: { sans: ["var(--font-inter)", "system-ui", "sans-serif"] },
      transitionDuration: { DEFAULT: "200ms" },
    },
  },
  plugins: [],
};

export default config;
