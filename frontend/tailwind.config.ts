import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
        popover: {
          DEFAULT: "hsl(var(--popover))",
          foreground: "hsl(var(--popover-foreground))",
        },
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        chart: {
          1: "var(--chart-1)",
          2: "var(--chart-2)",
          3: "var(--chart-3)",
          4: "var(--chart-4)",
          5: "var(--chart-5)",
        },
        // Stitch design system hex mappings
        "on-error-container": "#93000a",
        "surface-container-highest": "#d5e3fc",
        "on-surface": "#0d1c2e",
        "error-container": "#ffdad6",
        "on-tertiary-container": "#ffede1",
        "on-error": "#ffffff",
        "surface-container-high": "#dce9ff",
        "tertiary-container": "#a65900",
        "on-secondary-fixed-variant": "#005049",
        "secondary-container": "#86f2e4",
        "outline": "#737686",
        "on-background": "#0d1c2e",
        "on-tertiary-fixed-variant": "#6e3900",
        "on-primary-fixed-variant": "#003ea8",
        "inverse-surface": "#233144",
        "surface": "#f8f9ff",
        "primary-container": "#2563eb",
        "secondary-fixed-dim": "#6bd8cb",
        "surface-tint": "#0053db",
        "tertiary-fixed": "#ffdcc3",
        "surface-variant": "#d5e3fc",
        "on-surface-variant": "#434655",
        "on-tertiary": "#ffffff",
        "on-secondary-container": "#006f66",
        "on-secondary-fixed": "#00201d",
        "on-primary-fixed": "#00174b",
        "inverse-on-surface": "#eaf1ff",
        "primary-fixed": "#dbe1ff",
        "outline-variant": "#c3c6d7",
        "on-secondary": "#ffffff",
        "surface-bright": "#f8f9ff",
        "on-tertiary-fixed": "#2f1500",
        "surface-dim": "#ccdbf3",
        "tertiary-fixed-dim": "#ffb77d",
        "surface-container-lowest": "#ffffff",
        "secondary-fixed": "#89f5e7",
        "surface-container": "#e6eeff",
        "primary-fixed-dim": "#b4c5ff",
        "surface-container-low": "#eff4ff",
        "inverse-primary": "#b4c5ff",
        "on-primary-container": "#eeefff",
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
        // Stitch radii overrides
        DEFAULT: "0.25rem",
        xl: "0.75rem",
      },
      spacing: {
        // Stitch spacing variables
        "stack-md": "16px",
        "gutter": "16px",
        "container-padding": "24px",
        "stack-sm": "8px",
        "section-gap": "64px",
        "unit": "4px",
        "stack-lg": "32px",
      },
      fontFamily: {
        geist: ["Geist", "sans-serif"],
        inter: ["Inter", "sans-serif"],
      },
      animation: {
        "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "fade-in": "fadeIn 0.5s ease-out forwards",
        "slide-up": "slideUp 0.4s ease-out forwards",
      },
      keyframes: {
        fadeIn: {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        slideUp: {
          "0%": { transform: "translateY(16px)", opacity: "0" },
          "100%": { transform: "translateY(0)", opacity: "1" },
        },
      },
    },
  },
  plugins: [],
};
export default config;
