import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17211f",
        muted: "#687471",
        paper: "#f6f7f4",
        forest: "#176b55",
        mint: "#d8eee3",
      },
      boxShadow: {
        card: "0 10px 35px rgba(24, 44, 37, 0.07)",
      },
    },
  },
  plugins: [],
};

export default config;
