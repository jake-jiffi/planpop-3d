# Brand Guidelines

This is the source of truth for PlanPop 3D's visual identity. The Designer agent owns and maintains this document.

## Brand Principles

1. **Clear over clever** - Users are busy professionals, not design enthusiasts
2. **Confident simplicity** - The product does one thing well, the design reflects that
3. **Trustworthy** - Users are uploading their plans and paying money - feel professional
4. **Approachable** - Not intimidating, not overly corporate

## Voice and Tone

**Voice characteristics:**
- Friendly but professional (like a helpful tradesperson)
- Direct and clear (no jargon)
- Confident but not arrogant
- Australian-casual without being sloppy

**Example copy:**
- Good: "Upload your plan and see it in 3D"
- Bad: "Leverage our AI-powered conversion engine"
- Good: "We couldn't read this plan style. Try a cleaner scan."
- Bad: "Error 422: Parsing failed due to insufficient line detection"

## Color Palette

### Primary Colors

| Token | HSL | Hex | Usage |
|-------|-----|-----|-------|
| `--primary` | hsl(220, 70%, 50%) | #2563eb | Primary actions, links, focus |
| `--primary-foreground` | hsl(0, 0%, 100%) | #ffffff | Text on primary |
| `--primary-hover` | hsl(220, 70%, 45%) | #1d4ed8 | Primary hover state |

### Semantic Colors

| Token | HSL | Hex | Usage |
|-------|-----|-----|-------|
| `--background` | hsl(0, 0%, 100%) | #ffffff | Page background |
| `--foreground` | hsl(220, 15%, 15%) | #1e293b | Primary text |
| `--muted` | hsl(220, 15%, 96%) | #f1f5f9 | Secondary backgrounds, cards |
| `--muted-foreground` | hsl(220, 10%, 45%) | #64748b | Secondary text |
| `--border` | hsl(220, 15%, 90%) | #e2e8f0 | Borders, dividers |
| `--input` | hsl(220, 15%, 85%) | #cbd5e1 | Input borders |
| `--ring` | hsl(220, 70%, 50%) | #2563eb | Focus rings |

### Status Colors

| Token | HSL | Hex | Usage |
|-------|-----|-----|-------|
| `--success` | hsl(142, 70%, 45%) | #22c55e | Success states, completed |
| `--success-foreground` | hsl(0, 0%, 100%) | #ffffff | Text on success |
| `--warning` | hsl(38, 92%, 50%) | #f59e0b | Warning states, low confidence |
| `--warning-foreground` | hsl(0, 0%, 10%) | #1a1a1a | Text on warning |
| `--destructive` | hsl(0, 72%, 51%) | #dc2626 | Error states, destructive actions |
| `--destructive-foreground` | hsl(0, 0%, 100%) | #ffffff | Text on destructive |

### 3D Viewer Colors

| Token | Hex | Usage |
|-------|-----|-------|
| `--viewer-background` | #f8fafc | Viewer canvas background |
| `--viewer-floor` | #e2e8f0 | Floor plane |
| `--viewer-walls` | #ffffff | Wall surfaces |
| `--viewer-grid` | #94a3b8 | Reference grid lines |

## Typography

### Font Families

| Token | Font | Fallback | Usage |
|-------|------|----------|-------|
| `--font-sans` | Inter | system-ui, sans-serif | Body text, UI |
| `--font-display` | Inter | system-ui, sans-serif | Headings (semibold) |
| `--font-mono` | JetBrains Mono | ui-monospace, monospace | Code, technical values |

### Type Scale

| Class | Size | Line height | Weight | Usage |
|-------|------|-------------|--------|-------|
| `text-xs` | 12px | 16px | 400 | Captions, labels |
| `text-sm` | 14px | 20px | 400 | Secondary text, help text |
| `text-base` | 16px | 24px | 400 | Body text |
| `text-lg` | 18px | 28px | 400 | Large body, lead text |
| `text-xl` | 20px | 28px | 600 | Subheadings |
| `text-2xl` | 24px | 32px | 600 | Section headings |
| `text-3xl` | 30px | 36px | 700 | Page headings |
| `text-4xl` | 36px | 40px | 700 | Hero headings |

## Spacing

Use Tailwind's default spacing scale (4px base):

| Class | Size | Usage |
|-------|------|-------|
| `space-1` | 4px | Tight spacing (icon gaps) |
| `space-2` | 8px | Related elements |
| `space-3` | 12px | Form field spacing |
| `space-4` | 16px | Standard spacing |
| `space-6` | 24px | Section spacing |
| `space-8` | 32px | Major sections |
| `space-12` | 48px | Page sections |

## Border Radius

| Token | Size | Usage |
|-------|------|-------|
| `rounded-sm` | 4px | Small elements, badges |
| `rounded` | 6px | Buttons, inputs (default) |
| `rounded-lg` | 8px | Cards, modals |
| `rounded-xl` | 12px | Large cards |
| `rounded-full` | 9999px | Pills, avatars, circular buttons |

## Shadows

| Class | Usage |
|-------|-------|
| `shadow-sm` | Subtle elevation (cards) |
| `shadow` | Standard elevation (dropdowns, popovers) |
| `shadow-lg` | High elevation (modals) |
| `shadow-xl` | Very high elevation (floating viewer controls) |

## Component Rules

### Buttons

```
Primary: bg-primary text-primary-foreground - Main actions (Upload, Pay)
Secondary: bg-muted text-foreground border - Secondary actions
Ghost: bg-transparent hover:bg-muted - Tertiary actions
Destructive: bg-destructive text-destructive-foreground - Dangerous actions
```

All buttons must have:
- Visible focus ring (ring-2 ring-ring ring-offset-2)
- Hover state (slightly darker/lighter)
- Disabled state (opacity-50 cursor-not-allowed)
- Loading state (spinner icon)
- Min height 40px, min touch target 44x44px

### Inputs

- Clear labels above input (not placeholder-only)
- Visible borders (border-input)
- Focus ring on focus (ring-2 ring-ring)
- Error state: red border + error message below
- Help text below in text-sm text-muted-foreground
- Disabled: opacity-50 bg-muted

### Cards

- Subtle border (border) or shadow (shadow-sm)
- Consistent padding (p-4 or p-6)
- Clear visual hierarchy
- Rounded corners (rounded-lg)

### 3D Viewer

- Full container with no padding
- Control buttons: floating, high contrast, semi-transparent bg
- Mode indicators: clear active state
- Loading: centered spinner with "Generating 3D..." text

## Accessibility Requirements

- **Color contrast:** WCAG AA minimum (4.5:1 for normal text, 3:1 for large)
- **Focus indicators:** Visible on ALL interactive elements (never remove focus outline)
- **Touch targets:** Minimum 44x44px on mobile
- **Reduced motion:** Respect `prefers-reduced-motion` for animations
- **Screen reader:** All images have alt text, buttons have labels

## Do's and Don'ts

### Do
- Use semantic color tokens (`--primary`, not `#2563eb`)
- Maintain consistent spacing scale
- Ensure all states are styled (hover, focus, disabled, loading, error)
- Test at mobile, tablet, and desktop viewports
- Use Inter font consistently

### Don't
- Use hard-coded colors
- Use arbitrary spacing values (stick to scale)
- Skip focus states
- Forget mobile viewports
- Mix different font families
- Use all-caps except for small labels
- Add decorative elements that don't serve a purpose

## Logo Usage

The PlanPop 3D logo:
- Primary: Full wordmark "PlanPop 3D" in Inter Bold
- Icon: Stylized "P" with 3D extrusion effect
- Minimum size: 24px height
- Clear space: 8px minimum around logo
- Never stretch, rotate, or change colors

## Iconography

Use Lucide React icons consistently:
- Size: 16px (small), 20px (default), 24px (large)
- Stroke width: 2px (default)
- Color: currentColor (inherits text color)

Common icons:
- Upload: `Upload`
- Download: `Download`
- Settings: `Settings`
- Rotate: `RotateCw`
- Flip: `FlipHorizontal2`
- Walk mode: `PersonStanding`
- Orbit mode: `Orbit`
- Error: `AlertCircle`
- Success: `CheckCircle`
