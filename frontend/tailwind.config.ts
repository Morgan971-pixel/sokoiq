import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#15211B",
        muted: "#4F5F57",
        mist: "#F3F6F5",
        rule: "#D5DEDA",
        band: { DEFAULT: "#0A4A30", soft: "#D2E4DA" },
        buy: { DEFAULT: "#0B5D3B", soft: "#CFE5D9" },
        hold: { DEFAULT: "#42525B", soft: "#DDE4E1" },
        sell: { DEFAULT: "#9B2335", soft: "#F0D9DC" },
      },
    },
  },
  plugins: [],
};

export default config;
