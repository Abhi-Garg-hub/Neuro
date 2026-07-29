---
name: Intelligence Modern
colors:
  surface: '#f8f9ff'
  surface-dim: '#ccdbf3'
  surface-bright: '#f8f9ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#eff4ff'
  surface-container: '#e6eeff'
  surface-container-high: '#dce9ff'
  surface-container-highest: '#d5e3fc'
  on-surface: '#0d1c2e'
  on-surface-variant: '#434655'
  inverse-surface: '#233144'
  inverse-on-surface: '#eaf1ff'
  outline: '#737686'
  outline-variant: '#c3c6d7'
  surface-tint: '#0053db'
  primary: '#004ac6'
  on-primary: '#ffffff'
  primary-container: '#2563eb'
  on-primary-container: '#eeefff'
  inverse-primary: '#b4c5ff'
  secondary: '#006a61'
  on-secondary: '#ffffff'
  secondary-container: '#86f2e4'
  on-secondary-container: '#006f66'
  tertiary: '#824500'
  on-tertiary: '#ffffff'
  tertiary-container: '#a65900'
  on-tertiary-container: '#ffede1'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#dbe1ff'
  primary-fixed-dim: '#b4c5ff'
  on-primary-fixed: '#00174b'
  on-primary-fixed-variant: '#003ea8'
  secondary-fixed: '#89f5e7'
  secondary-fixed-dim: '#6bd8cb'
  on-secondary-fixed: '#00201d'
  on-secondary-fixed-variant: '#005049'
  tertiary-fixed: '#ffdcc3'
  tertiary-fixed-dim: '#ffb77d'
  on-tertiary-fixed: '#2f1500'
  on-tertiary-fixed-variant: '#6e3900'
  background: '#f8f9ff'
  on-background: '#0d1c2e'
  surface-variant: '#d5e3fc'
typography:
  display-lg:
    fontFamily: Geist
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 56px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Geist
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Geist
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
  headline-sm:
    fontFamily: Geist
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
  body-lg:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-sm:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  label-md:
    fontFamily: Geist
    fontSize: 12px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.05em
  data-mono:
    fontFamily: Geist
    fontSize: 14px
    fontWeight: '500'
    lineHeight: 20px
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  unit: 4px
  container-padding: 24px
  gutter: 16px
  stack-sm: 8px
  stack-md: 16px
  stack-lg: 32px
  section-gap: 64px
---

## Brand & Style

The design system is engineered for **NeuroBrain**, an AI Creative Intelligence Platform. The aesthetic, "Intelligence Modern," prioritizes clarity, analytical precision, and sophisticated technology. It is designed to evoke a sense of calm authority and high-performance capability.

**Design Narrative:**
- **Minimalism & Precision:** The interface utilizes generous whitespace and a restricted color palette to focus the user’s cognitive load on data insights and creative assets.
- **Data-Centricity:** Every element is aligned to a strict grid, emphasizing a structured, logical flow characteristic of high-end SaaS environments.
- **Sophisticated Professionalism:** Moving away from "playful" startup tropes, this system uses subtle depth and refined typography to establish trust with enterprise-level creative directors and data scientists.

## Colors

The color strategy is rooted in "Functional Intelligence," where color is used primarily for orientation and significance rather than decoration.

- **Primary (Indigo-600):** Used for primary actions and brand presence. It signifies reliability and the "brain" of the platform.
- **Secondary (Teal-600):** Reserved for "Optimization" indicators and positive AI-driven growth metrics.
- **Tertiary (Amber-600):** Used sparingly for "Attention" states and warnings that require manual review.
- **Neutral/Surface:** A foundation of Slate and Gray tones. The background uses a very cool `#F8FAFC` to maintain a "lab-clean" environment, ensuring creative work stands out without color contamination.

## Typography

This design system employs a dual-font strategy. **Geist** provides a technical, geometric edge for headings and UI labels, while **Inter** handles body copy to ensure maximum legibility during long-form data analysis.

- **Data Labels:** Use the `data-mono` or `label-md` styles. Ensure tabular figures (`tnum`) are enabled for columns of numbers to keep decimals aligned.
- **Hierarchy:** Use weight over color to establish hierarchy. Headers should remain dark (`#1E293B`) while secondary body text can drop to `#64748B`.
- **Mobile Scaling:** For mobile devices, `display-lg` should scale down to 32px and `headline-lg` to 24px to prevent excessive wrapping.

## Layout & Spacing

The layout utilizes a **12-column fluid grid** for the main content area, with a fixed sidebar for navigation.

- **Functional Rhythm:** A 4px base unit is used for all spacing. Standard component padding is 16px (`stack-md`), while vertical spacing between distinct dashboard sections is 32px (`stack-lg`).
- **Sidebar:** A collapsed state of 64px and an expanded state of 240px.
- **Breakpoints:**
  - **Mobile:** 4-column grid, 16px margins.
  - **Tablet:** 8-column grid, 24px margins.
  - **Desktop:** 12-column grid, max-width 1440px, auto-margins.

## Elevation & Depth

To maintain the "Intelligence Modern" aesthetic, elevation is communicated through **Tonal Layering** and **Subtle Ambient Shadows**.

- **Level 0 (Background):** `#F8FAFC` - The canvas.
- **Level 1 (Cards/Surface):** White `#FFFFFF` with a 1px border of `#E2E8F0`. Use a very soft shadow: `0 1px 3px 0 rgba(0, 0, 0, 0.05)`.
- **Level 2 (Dropdowns/Modals):** White `#FFFFFF` with a more pronounced shadow to indicate interactivity: `0 10px 15px -3px rgba(0, 0, 0, 0.08)`.
- **Level 3 (Overlay/Tooltips):** Dark Neutral `#1E293B` for high-contrast contextual information.

## Shapes

The shape language is "Soft-Technical." By using a **0.25rem (4px)** base radius, the UI feels modern and approachable but avoids the "bubbly" look of consumer apps.

- **Standard Elements:** (Buttons, Inputs, Small Cards) use `rounded` (4px).
- **Containers:** Large dashboard cards use `rounded-lg` (8px).
- **Feedback Loops:** Progress bars and tags use `rounded-full` (pill) to distinguish them from structural UI.

## Components

### Buttons
- **Primary:** Solid Indigo-600 background, White text.
- **Secondary:** White background, 1px Border (Slate-200), Indigo-600 text.
- **Ghost:** No background, Slate-600 text, Indigo-50 background on hover.

### Cards & Metrics
- Dashboard cards must feature a 1px border and a 16px or 24px internal padding. 
- **Metric Highlights:** Large `headline-lg` value with a `label-md` title above it. Trend indicators (Teal for up, Red for down) should be placed immediately following the value.

### Data Tables
- Header row: Light Slate-50 background, `label-md` typography, 1px bottom border.
- Cell padding: 12px vertical, 16px horizontal.
- Hover state: Subtle background tint `#F1F5F9`.

### Sidebars
- Dark or high-contrast Slate-900 background for the navigation drawer to separate "System Controls" from "Data Content."
- Active states: A 2px Indigo-500 left-border accent with a subtle background highlight.

### Inputs
- Height: 40px (Standard).
- Border: Slate-200. Focus state: 1px Indigo-500 border with a 3px Indigo-100 outer glow (ring).