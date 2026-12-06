# Design — UI/UX Guidelines

Goal: a calm, trustworthy, readable interface for a patient who may be worried and possibly on a phone. UX is a small part of the score, so keep the design **simple, consistent and accessible** rather than elaborate. All UI work must follow this file; do not add decorative extras.

## 1. Identity and tone

- Calm, clinical but friendly. Plain language, no jargon, no alarming wording.
- Name shown in the header: **HealthTrack AI**.
- Always honest: scores are labelled "model confidence", and a disclaimer is visible on every page.

## 2. Theme

**Light theme only.** Dark mode is out of scope (`PRD.md` section 4).

## 3. Colour palette (define once as CSS custom properties)

| Token | Hex | Use |
|---|---|---|
| `--color-primary` | `#0F766E` | Primary buttons, links, confidence bars, focus accent |
| `--color-primary-dark` | `#115E59` | Button hover/active |
| `--color-bg` | `#F8FAFC` | Page background |
| `--color-surface` | `#FFFFFF` | Cards, form panels |
| `--color-text` | `#0F172A` | Main text |
| `--color-text-muted` | `#475569` | Secondary text, hints |
| `--color-border` | `#CBD5E1` | Inputs, card borders, dividers |
| `--color-error` | `#B91C1C` | Error text and border |
| `--color-error-bg` | `#FEF2F2` | Error alert background |
| `--color-warning-text` | `#92400E` | Disclaimer text |
| `--color-warning-bg` | `#FFFBEB` | Disclaimer background |
| `--color-bar-track` | `#E2E8F0` | Empty part of confidence bar, read-only symptom chips |
| `--color-chip-selected-bg` | `#CCFBF1` | Background of a selected symptom chip, hover of the secondary button |

All text and background pairs must meet **WCAG AA contrast (4.5:1)**. Never use colour as the only signal: errors also have an icon/label text, and confidence is always shown as a number as well as a bar.

## 4. Typography

- Font: system stack only, no web fonts (privacy, speed, CSP): `system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`.
- Base size 16 px, line height 1.5.

| Element | Size | Weight |
|---|---|---|
| Page title (`h1`) | 1.75rem (28 px) | 700 |
| Section title (`h2`) | 1.25rem (20 px) | 600 |
| Body | 1rem | 400 |
| Hints, captions | 0.875rem | 400 |
| Button label | 1rem | 600 |

## 5. Layout and spacing

- **Single centred column**, `max-width: 720px`, horizontal page padding 16 px.
- Spacing scale (4 px base): 4, 8, 12, 16, 24, 32, 48. Use only these values (`--space-1` … `--space-7`).
- Vertical rhythm: 24 px between cards/sections, 16 px between form fields.
- Border radius: 8 px for cards, inputs, buttons; 999 px for chips and bars.
- Shadow: one subtle card shadow `0 1px 3px rgba(15, 23, 42, 0.08)`.

## 6. Page structure

**Base layout (all pages):** header (logo text + navigation) → disclaimer banner → main content → small footer.

**Header navigation:** two links only, **Check symptoms** (`/`) and **Saved results** (`/saved`). The current page link is visibly marked and has `aria-current="page"`.

| Page | Contents |
|---|---|
| Home `/` | `h1`, short intro sentence, error alert (if any), form card (free-text field, "Common symptoms" checkbox grid, **Check symptoms** button) |
| Results `/results` | `h1`, error alert (only if saving failed), "Symptoms used" chips, notice listing unrecognised terms (if any), list of 5 condition rows with percentage + bar, **Save result** button and **Check again** link |
| Saved `/saved` | `h1`, list of saved-result cards, newest first, at most 50 (each card: the date as its `h2`, read-only symptom chips, and the saved predictions as the same condition rows with bars that the results page uses), friendly empty state: "No saved results yet." with a **Check symptoms** link |
| Error | Plain message, link back to the home page |

## 7. Components

**Buttons**
- Primary: teal background, white text, 8 px radius, minimum height 44 px, padding 12×24 px (the spacing scale has no 20 px). Hover `--color-primary-dark`. Visible focus ring (see section 9).
- Secondary / link-style: transparent with teal text and a 1 px teal border.
- Full width on screens under 640 px.

**Text input**
- Visible `<label>` above the field (never placeholder-only), 1 px border, 8 px radius, 12 px padding, minimum height 44 px.
- Hint text below in muted colour (for example "Separate symptoms with commas, e.g. fever, sore throat").
- Error state: error-colour border plus the alert above the form.

**Symptom checkboxes ("chips")**
- Grid: 2 columns under 640 px, 3 columns from 640 px.
- Each is a real `<input type="checkbox">` with a `<label>`; the whole chip is clickable (minimum height 44 px). Selected chips get a teal border and a light teal background (`#CCFBF1`) and also keep the checked mark, so selection is not colour-only.

**Alert (error)**
- Background `--color-error-bg`, 1 px error border, error-coloured text, leading "!" icon or the word "Error" for non-colour cues.
- `role="alert"` so screen readers announce it.
- Shows the exact message from `messages.py`. A second muted line may list unrecognised terms.

**Disclaimer banner**
- Warning colours, 0.875rem text, on every page, directly under the header.

**Card**
- White surface, 1 px border, 8 px radius, 24 px padding (16 px on mobile), subtle shadow.

**Condition row (results)**
- Left: condition name (600). Right: percentage with one decimal, e.g. `62.4%`. Any confidence below 0.1% is shown as `<0.1%`, never as `0.0%`, and any confidence above 99.9% is shown as `>99.9%`, never as `100.0%`, so a tiny score is not displayed as a misleading zero and a model score is never displayed as certainty. Exactly 0.1% and exactly 99.9% are shown as they are.
- Below: horizontal bar, 10 px tall, rounded, teal fill on a track colour, fill width equal to the confidence. The bar is a native `<progress value="…" max="100">` element, because an inline `style="width: …"` would be blocked by the CSP (`default-src 'self'`) and section 11 forbids inline styles. It has an `aria-label` such as "Common Cold, 62.4%" (or "Common Cold, <0.1%" or "Common Cold, >99.9%"). The number is always visible. The bar itself still uses the real confidence.
- Rows sorted by confidence, highest first. The top row may be slightly emphasised (bolder name).
- Caption under the list: "Confidence is the model's relative score on practice data. It is not a diagnosis."
- The rows are one shared template macro (`_conditions.html`), used by the results page and by every saved card, so the two cannot drift apart.

**Symptom chip (read-only)**
- Small pill, light grey background, used for "Symptoms used" and in saved cards.

**Flash/info message** (for example, nothing to save): same shape as the alert but neutral colours, `role="status"`. It is Flask's `flash()` message, shown at the top of the main area of whichever page the redirect lands on.

## 8. Responsive guidelines

- Mobile first. One breakpoint at **640 px**.
- Test at 360 px, 768 px and 1280 px widths. No horizontal scrolling at any width.
- Tap targets at least 44×44 px.
- Include `<meta name="viewport" content="width=device-width, initial-scale=1">`.
- Use relative units (`rem`, `%`) for type and widths; use px only for borders and shadows.

## 9. Accessibility and interaction

- Semantic HTML: `header`, `nav`, `main`, `footer`, one `h1` per page, logical heading order.
- All form controls have labels; the form's error message is linked with `aria-describedby` where practical.
- Focus: 3 px visible outline in `--color-primary` with 2 px offset on every interactive element. Never remove outlines without replacement.
- Keyboard: the whole flow (type, tick, submit, save) works without a mouse.
- The page language is set (`<html lang="en">`).
- Respect `prefers-reduced-motion`: no animation is required; a simple 150 ms colour transition on buttons is the maximum.

## 10. Content rules

- Condition names are shown exactly as in the dataset ("Urinary Tract Infection").
- Symptom keys are shown through `display_name()` ("Sore throat").
- Dates in saved results use a readable local-style format, for example `6 Dec 2026, 19:30 UTC`.
- Button labels are verbs: **Check symptoms**, **Save result**, **Check again**.

## 11. UI consistency requirements

1. All colours, spacing and radii come from CSS custom properties defined once at the top of `style.css`. No hard-coded values elsewhere.
2. One stylesheet (`static/css/style.css`), no inline styles, no inline scripts (CSP).
3. Reuse the same component classes (`.card`, `.btn`, `.btn-secondary`, `.alert`, `.chip`, `.bar`) on every page; do not create near-duplicates. Variants are modifiers of these, not new components: `.alert-neutral` (the info message), `.chip-static` (the read-only chip) and `.is-selected` (a ticked chip, set by `symptoms.js` and by the server when the form is re-shown).
4. The same wording is used for the same thing everywhere (for example "Saved results", never "History" on another page).
5. Any new component must be added to this file first.
