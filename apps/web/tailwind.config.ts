import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        shell: "#0c0f12",
        panel: "#13181d",
        accent: "#8bff9f",
        warning: "#ffb347",
        danger: "#ff6b6b",
        muted: "#8c949d"
      },
      fontFamily: {
        mono: ["IBM Plex Mono", "ui-monospace", "SFMono-Regular", "monospace"]
      },
      boxShadow: {
        brutal: "8px 8px 0 0 rgba(0,0,0,0.45)"
      }
    }
  },
  plugins: []
};

export default config;

