---
name: Obsidian Surveillance
colors:
  surface: '#0b1326'
  surface-dim: '#0b1326'
  surface-bright: '#31394d'
  surface-container-lowest: '#060e20'
  surface-container-low: '#131b2e'
  surface-container: '#171f33'
  surface-container-high: '#222a3d'
  surface-container-highest: '#2d3449'
  on-surface: '#dae2fd'
  on-surface-variant: '#c2c6d6'
  inverse-surface: '#dae2fd'
  inverse-on-surface: '#283044'
  outline: '#8c909f'
  outline-variant: '#424754'
  surface-tint: '#adc6ff'
  primary: '#adc6ff'
  on-primary: '#002e6a'
  primary-container: '#4d8eff'
  on-primary-container: '#00285d'
  inverse-primary: '#005ac2'
  secondary: '#4edea3'
  on-secondary: '#003824'
  secondary-container: '#00a572'
  on-secondary-container: '#00311f'
  tertiary: '#ffb2b7'
  on-tertiary: '#67001b'
  tertiary-container: '#ff516a'
  on-tertiary-container: '#5b0017'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#d8e2ff'
  primary-fixed-dim: '#adc6ff'
  on-primary-fixed: '#001a42'
  on-primary-fixed-variant: '#004395'
  secondary-fixed: '#6ffbbe'
  secondary-fixed-dim: '#4edea3'
  on-secondary-fixed: '#002113'
  on-secondary-fixed-variant: '#005236'
  tertiary-fixed: '#ffdadb'
  tertiary-fixed-dim: '#ffb2b7'
  on-tertiary-fixed: '#40000d'
  on-tertiary-fixed-variant: '#92002a'
  background: '#0b1326'
  on-background: '#dae2fd'
  surface-variant: '#2d3449'
typography:
  display-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '700'
    lineHeight: '1.2'
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '600'
    lineHeight: '1.4'
    letterSpacing: -0.01em
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: '1.5'
    letterSpacing: '0'
  label-sm:
    fontFamily: JetBrains Mono
    fontSize: 11px
    fontWeight: '500'
    lineHeight: '1'
    letterSpacing: 0.05em
  data-tabular:
    fontFamily: JetBrains Mono
    fontSize: 13px
    fontWeight: '400'
    lineHeight: '1.4'
    letterSpacing: '0'
  headline-md-mobile:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '600'
    lineHeight: '1.4'
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  unit: 4px
  gutter: 16px
  margin-page: 24px
  sidebar-width: 280px
  panel-gap: 12px
---

## Brand & Style
The design system is engineered for high-stakes, real-time monitoring environments where cognitive load must be minimized. The brand personality is precise, vigilant, and authoritative, catering to security professionals and system administrators who require immediate situational awareness.

The visual style employs a **Refined Glassmorphism** approach set against a deep, nocturnal foundation. This creates a sense of depth without distracting from the primary video content. We utilize semi-transparent overlays and subtle background blurs to maintain context while stacking information. High-density data is balanced with a rigorous grid to ensure that while information is abundant, it never feels cluttered. The emotional response should be one of calm control and technical reliability.

## Colors
The palette is optimized for low-light control rooms to reduce eye strain over long shifts.
- **Primary (#3B82F6):** Used exclusively for active states, selected video feeds, and primary action triggers.
- **Success/Live (#10B981):** A vibrant emerald used for "Live" status indicators and healthy system heartbeats.
- **Error/Alert (#F43F5E):** A sharp rose used for motion detection alerts, camera failures, and critical system errors.
- **Neutral/Background (#0F172A):** The core canvas color, providing deep contrast for video streams.
- **Surface Layering:** Use semi-transparent variants of `#1E293B` with a `backdrop-filter: blur(12px)` for all floating panels and navigation sidebars.

## Typography
This design system prioritizes legibility and technical clarity. **Inter** is the primary typeface for all UI elements and headings due to its exceptional tall x-height and readability. For technical data—such as timestamps, IP addresses, and frame rates—we utilize **JetBrains Mono** to ensure every character is distinct and prevents "number-flipping" visual fatigue during rapid data updates. 

All labels should be uppercase when using the monospaced font to differentiate metadata from instructional text.

## Layout & Spacing
The layout uses a **Fluid Grid with Fixed Sidebars**. The central viewing area (the Stage) is fluid, adapting to the number of concurrent video streams (1x1, 2x2, 3x3, etc.). 

- **Sidebars:** Fixed at 280px to house camera trees and event logs.
- **Guttering:** A consistent 16px gutter exists between video tiles to provide visual breathing room without wasting screen real estate.
- **Density:** Information density is high. Use the 4px base unit for internal component padding (e.g., 8px or 12px) to keep controls compact.
- **Mobile:** On smaller screens, the sidebars collapse into a drawer, and the video stage prioritizes a single-stack vertical scroll.

## Elevation & Depth
In this design system, depth is communicated through **Translucency and Thin Strokes** rather than heavy shadows.

1.  **Level 0 (Base):** The #0F172A background.
2.  **Level 1 (Panels):** Surface color with 80% opacity, a 1px solid border (white at 10% opacity), and a 12px backdrop blur.
3.  **Level 2 (Popovers/Modals):** Surface color with 95% opacity, a 1px solid border (white at 20% opacity), and a soft, 24px spread ambient shadow (black at 40% opacity) to lift it off the stage.

Avoid solid fills for containers; the glass effect must be maintained to keep the UI feeling lightweight and high-tech.

## Shapes
The shape language is **Technical and Precise**. We use a "Soft" (0.25rem) corner radius for most standard UI components like buttons, input fields, and small cards. This retains a disciplined, professional look. 

Video player containers should remain slightly more rounded (0.5rem) to differentiate the "content" from the "interface." Status pips and online indicators are the only perfectly circular elements in the system.

## Components
- **Buttons:** Primary buttons use a solid #3B82F6 fill with white text. Secondary buttons are "Ghost" style: 1px border with a subtle hover state glow.
- **Video Tiles:** Every tile must include a top-aligned overlay showing the camera name (Left) and a "Live" pip with timestamp (Right). On hover, a 2px #3B82F6 border appears.
- **Status Chips:** Small, condensed capsules using JetBrains Mono. Use subtle background tints (10% opacity) of the status color (Emerald/Rose) with high-contrast text.
- **Input Fields:** Dark, recessed backgrounds with 1px borders that glow #3B82F6 on focus. Labels should always be positioned above the input.
- **Event List:** A high-density vertical list. Each item should use a monospaced timestamp and a color-coded vertical "stress bar" on the left edge to indicate the severity of the event.
- **Timeline Controller:** A custom component at the bottom of the stage using a translucent background, featuring a scrubbable 24-hour ruler with colored highlights representing recorded motion.