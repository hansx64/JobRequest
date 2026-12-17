# Design system

The tokens live in `frontend/src/index.css` (Tailwind v4 `@theme`). Use the token classes (`bg-brand`, `text-muted`,
`border-line`, …). Don't put raw hex values in components.

## Direction
A calm, dense desktop tool for office staff who use it all day (1366×768 and up, also at 125% Windows scaling: rem sizes drop to 87.5% when the screen is scaled 1.2× or more and the window is 1024 to 1600 px wide; phones get the layout in "Small screens"), styled like a macOS app: a floating,
translucent sidebar (source list) with an accent pill for the selected item, large bold page titles, white rounded cards
with hairline borders and soft shadows on a grey window background, zebra-striped lists, compact 7px-radius buttons and
fields with a soft accent halo on focus, and sheet-like dialogs. The system font is used where it exists (SF on Macs),
with the bundled Public Sans everywhere else. The brand comes from the university: the MPSU header (`public/mpsu-header.jpg`) runs across
the top of every page and the login screen, the ICT logo (`public/ict-logo.png`, on a white tile) sits in the sidebar, and
the colours are MPSU green with the ICT logo's orange as the one accent (the active nav marker). Everything else stays
quiet: no gradients, no card grids, and shadows only on dialogs.

## Colour
| Token | Hex | Use |
|---|---|---|
| `paper` | #F2F2F5 | Window background |
| `surface` | #FFFFFF | Panels, tables, dialogs |
| `ink` | #1D1D1F | Body text (15:1) |
| `muted` | #6B6B70 | Secondary text (4.7:1 on paper, 5.3:1 on white) |
| `line` / `line-strong` | #E4E4E8 / #8A8A8F | Hairlines / field borders (3.4:1 on white) |
| `brand` / `brand-hover` / `brand-soft` | #1E6B34 / #175429 / #E6F2E9 | Primary actions, links, focus ring (6.6:1 on white) |
| `accent` | #F8AE3F | ICT orange: active nav marker only (6.8:1 on nav) |
| `nav` / `nav-text` / `nav-muted` | #E8E8EC (at 80%, blurred) / #1D1D1F / #5E5E63 | Sidebar (text 13.8:1, muted 5.2:1) |
| `zebra` | #F6F6F8 | Alternate list rows, dialog footers |
| `danger`, `success` (+ `-soft`) | #B42318, #166534 | Errors, confirmations |

### Dark mode
- The sidebar's **Dark mode** button switches the theme. The choice is saved in `localStorage('theme')`; with no saved choice
  the app follows the system setting. A small script in `index.html` sets `<html data-theme>` before first paint, so the page never flashes.
- `index.css` re-declares the same tokens under `:root[data-theme="dark"]`, inside `@media screen`, so printouts stay light.
  Main steps: paper #1C1C1E, surface #2A2A2D, ink #F2F2F5 (12.8:1), muted #A1A1A6 (5.6:1), brand #5DBB78 (6.0:1 as text).
  Every status badge pair is at least 7:1.
- To work in both themes: text on filled controls (brand, danger, success, the toast) uses `text-paper`, never `text-white`.
  Hovers and hairlines use `ink/5` and `ink/[0.08]`, not `black/…`. Charts use `var(--color-…)`.
  Only the logo tiles and the printed IT Solutions Form stay white on purpose.

## Status badges
Each badge always shows its text label, so colour is never the only signal. Use `badge` plus the pair below; every pair meets 4.5:1.

| Status | Classes |
|---|---|
| FOR ASSIGNMENT | `bg-st-pending-bg text-st-pending` (amber) |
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
Use `tabular-nums` for control numbers, dates and counts. Don't use a monospace font, and don't use all-caps labels.

## Spacing and shape
- Page padding is `px-2 py-4 sm:px-6 sm:py-5`, with `gap-5` between panels. Pages use the full width: side-by-side panels (`grid-cols-2`, or a form column next to a table as on Settings) rather than narrow `max-w-*` columns. Only long forms (new request) keep a reading width.
- Corners: `rounded-md` on controls, `rounded-lg` on panels and dialogs, `rounded-full` on badges.
- Buttons and fields are 44px high (`h-11`, 16px text, `rounded-lg`), row actions included.

## Small screens
Desktop comes first and starts at 1024 px (`lg`). Below that the same screens adapt; there are no separate mobile pages.
- **Navigation:** a top bar with a Menu button; the sidebar becomes a slide-in popover (`#main-menu` in `Layout.jsx`).
- **Grids:** start at one column, or two for number tiles, and add columns with `sm:` / `md:`. Span a whole row with `col-span-full`, never `col-span-2`, which would force a second column.
- **Tables:** scroll sideways inside their panel, never the page. A row's Edit button stays pinned to the right edge.
- **Printed forms** keep their paper size and scroll sideways in their own box.
- **Touch:** targets are 44px, fields use 16px text (smaller makes iPhones zoom in), and nothing depends on hover: job cards show their details right away.
- Check new screens at 360 px: the page itself must not scroll sideways.

## Patterns
- **Buttons:** `btn` plus `btn-primary` (one per view), `btn-secondary` or `btn-ghost`. Labels say what happens ("Add user", "Save changes"). While saving, a button is disabled and shows a spinner.
- **Forms:** use `label` above every `input`. Errors show under the field (`field-error`, `aria-invalid`, `aria-describedby`); help text uses `hint`. Use `noValidate`, because the server's messages are the ones that count.
- **Tables:** `panel overflow-x-auto` wrapping `table`. Headers use `scope="col"` in sentence case. Show the loading, error (with "Try again") and empty states as a single full-width row.
- **Empty states:** an icon, a short heading and one line about what will appear or what to do.
- **Dialogs:** use the native `<dialog>` with `showModal()`. That gives focus trapping, closing with Esc, and focus returning to the trigger. The title is linked with `aria-labelledby`.
- **Focus:** a 2px `brand` outline on `:focus-visible`, everywhere. There's a skip link to the main content.
- **Motion:** colour transitions only. Turned off under `prefers-reduced-motion`.
