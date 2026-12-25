import type { Config } from "tailwindcss";
const config: Config = { content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"], theme: { extend: { colors: { brand: { primary: "var(--color-brand-primary)", secondary: "var(--color-brand-secondary)", accent: "var(--color-brand-accent)" }, canvas: "var(--color-bg-canvas)", surface: "var(--color-bg-surface)", ink: { primary: "var(--color-text-primary)", secondary: "var(--color-text-secondary)" } }, fontFamily: { sans: ["var(--font-ui)", "Arial"], serif: ["var(--font-editorial)", "Georgia"] } } }, plugins: [] };
export default config;
