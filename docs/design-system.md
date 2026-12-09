# Design system

The tokens live in `frontend/src/index.css` (Tailwind v4 `@theme`). Use the token classes (`bg-brand`, `text-muted`,
`border-line`, …). Don't put raw hex values in components.

## Direction
A calm, dense desktop tool for office staff who use it all day (1366×768 and up). It uses a sidebar app shell, with
tables on plain white panels. The brand comes from the university: the MPSU header (`public/mpsu-header.jpg`) runs across
the top of every page and the login screen, the ICT logo (`public/ict-logo.png`, on a white tile) sits in the sidebar, and
the colours are MPSU green with the ICT logo's orange as the one accent (the active nav marker). Everything else stays
quiet: no gradients, no card grids, and shadows only on dialogs.

## Colour
| Token | Hex | Use |
|---|---|---|
| `paper` | #F4F6F7 | Page background |
| `surface` | #FFFFFF | Panels, tables, dialogs |
| `ink` | #18232E | Body text (14.7:1) |
| `muted` | #56636F | Secondary text (5.7:1 on paper) |
| `line` / `line-strong` | #D9E0E5 / #84919D | Dividers / input borders (3:1) |
| `brand` / `brand-hover` / `brand-soft` | #1E6B34 / #175429 / #E6F2E9 | Primary actions, links, focus ring (6.6:1 on white) |
| `accent` | #F8AE3F | ICT orange: active nav marker only (6.8:1 on nav) |
| `nav` / `nav-hover` / `nav-text` / `nav-muted` | #0E3A1E / #17502B / #DDEDE1 / #9CC3A6 | Sidebar (text 10.5:1, muted 6.6:1) |
| `danger`, `success` (+ `-soft`) | #B42318, #166534 | Errors, confirmations |

## Status badges
Each badge always shows its text label, so colour is never the only signal. Use `badge` plus the pair below; every pair meets 4.5:1.

| Status | Classes |
|---|---|
| PENDING APPROVAL | `bg-st-pending-bg text-st-pending` (amber) |
| APPROVED | `bg-st-approved-bg text-st-approved` (blue) |
| DISAPPROVED | `bg-st-disapproved-bg text-st-disapproved` (red) |
| ASSIGNED | `bg-st-assigned-bg text-st-assigned` (violet) |
| IN PROGRESS | `bg-st-progress-bg text-st-progress` (cyan) |
| COMPLETED | `bg-st-completed-bg text-st-completed` (green) |
| FOR RECOMMENDATION | `bg-st-recommend-bg text-st-recommend` (orange) |
| CLOSED – UNRESOLVED | `bg-st-unresolved-bg text-st-unresolved` (dark slate, inverted: it's final and negative) |
| CANCELLED | `bg-st-cancelled-bg text-st-cancelled` (grey) |

## Type
Public Sans (self-hosted in `frontend/public/fonts`, so it works offline). It's one family, sized with Tailwind's
scale: page title `text-xl` semibold, section `font-semibold`, body and tables `text-sm`, badges `text-xs` semibold.
Use `tabular-nums` for tracking numbers, dates and counts. Don't use a monospace font, and don't use all-caps labels.

## Spacing and shape
- Page padding is `p-8`. Page headers are a white bar (`PageHeader`) with the title and description on the left and actions on the right.
- Corners: `rounded-md` on controls, `rounded-lg` on panels and dialogs, `rounded-full` on badges.
- Controls are 36px high (`h-9`); compact row actions are 32px.

## Patterns
- **Buttons:** `btn` plus `btn-primary` (one per view), `btn-secondary` or `btn-ghost`. Labels say what happens ("Add user", "Save changes"). While saving, a button is disabled and shows a spinner.
- **Forms:** use `label` above every `input`. Errors show under the field (`field-error`, `aria-invalid`, `aria-describedby`); help text uses `hint`. Use `noValidate`, because the server's messages are the ones that count.
- **Tables:** `panel overflow-x-auto` wrapping `table`. Headers use `scope="col"` in sentence case. Show the loading, error (with "Try again") and empty states as a single full-width row.
- **Empty states:** an icon, a short heading and one line about what will appear or what to do.
- **Dialogs:** use the native `<dialog>` with `showModal()`. That gives focus trapping, closing with Esc, and focus returning to the trigger. The title is linked with `aria-labelledby`.
- **Focus:** a 2px `brand` outline on `:focus-visible`, everywhere. There's a skip link to the main content.
- **Motion:** colour transitions only. Turned off under `prefers-reduced-motion`.
