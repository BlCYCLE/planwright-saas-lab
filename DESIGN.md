# Planwright Design System (`DESIGN.md`)

> Brand: **Planwright** (Virtual B2B SaaS — Multi-tenant Project Delivery & Metered Billing Workspace)
> Scope: `projects/vuln-lab/saas-lab/` UI Architecture, Design Tokens, Components, and Template Contracts
> Constraint: **100% Offline-capable** (zero CDN links, zero external fonts, inline SVG iconography only).

---

## 1. Visual Direction & Principles

Planwright is designed for engineering leads, operations managers, and finance teams who connect project execution directly to metered resource usage and client billing. Its aesthetic draws from **architectural drafting tables and financial ledgers**: calm, high-contrast, border-structured, and built for multi-hour daily clarity.

1. **Structural Hairlines over Soft Shadows**: Workspace panels, tables, and cards are separated by crisp `1px` borders (`--border-default`) on a cool paper canvas (`--bg-canvas`), reserving elevation shadows strictly for floating overlays (dropdowns, modals, toasts).
2. **Anchored Dark Sidebar + Quiet Light Canvas**: The left workspace navigation uses Deep Drafting Ink (`#131A24`) to ground multi-tenant context (organization switcher + workspace sections), while the main work area stays bright (`#F6F7F9` canvas / `#FFFFFF` surfaces) for effortless reading of dense tables and invoices.
3. **Tabular Precision**: Every monetary figure, quota ratio, task ID, API counter, and timestamp uses `font-variant-numeric: tabular-nums` (and monospace where appropriate) so columns scan vertically without jitter.
4. **Actionable Copy & Empty States**: Labels use plain sentence case and active verbs ("Create project", "Revoke token", "Download PDF"). Empty states include bespoke inline SVG illustrations and a single clear next step.
5. **Accessible by Default**: ≥ 4.5:1 text contrast, visible keyboard focus rings (`--focus-ring`), semantic HTML landmarks, ARIA attributes on dropdowns/modals/tabs, and `prefers-reduced-motion` support.

---

## 2. Three-Layer Design Token Architecture

All tokens are defined in `app/static/css/tokens.css` using a three-layer hierarchy (`Primitive → Semantic → Component`). Components never hardcode raw hex values.

### 2.1 Core Palette

| Role | Token | Hex | Usage |
|---|---|---|---|
| Brand Primary | `--color-primary` | `#0F766E` | Primary CTAs, active nav highlights, links, chart primary bars |
| Brand Primary Hover | `--color-primary-hover` | `#115E59` | Hover/pressed states for primary interactive controls |
| Brand Primary Subtle | `--color-primary-subtle` | `#F0FDFA` | Active tab tint, selected row highlight, subtle info accents |
| Brand Ink (Sidebar) | `--color-sidebar-bg` | `#131A24` | Authenticated sidebar background & dark marketing sections |
| Canvas Background | `--bg-canvas` | `#F6F7F9` | App shell main background |
| Surface | `--bg-surface` | `#FFFFFF` | Cards, tables, forms, modals, top bar, invoice paper |
| Surface Muted | `--bg-subtle` | `#F9FAFB` | Table headers, secondary callouts, code blocks |
| Primary Ink | `--text-primary` | `#101828` | Headings, table primary cells, strong values |
| Secondary Ink | `--text-secondary` | `#475467` | Body copy, descriptions, secondary table cells |
| Muted Ink | `--text-muted` | `#667085` | Timestamps, helper text, placeholders, metadata |
| Border Default | `--border-default` | `#E2E6EC` | Panel outlines, table row dividers, inputs |
| Border Strong | `--border-strong` | `#CBD2DC` | Input hover, active card outline, print borders |

### 2.2 Semantic Status Tokens

| Status | Text | Background | Border | Meaning |
|---|---|---|---|---|
| Success | `#047857` | `#ECFDF5` | `#A7F3D0` | Paid, Done, Active, Healthy, Owner |
| Warning | `#B45309` | `#FFFBEB` | `#FDE68A` | In Review, Paused, Pending, High Priority, Approaching Quota |
| Danger | `#B91C1C` | `#FEF2F2` | `#FECACA` | Overdue, Blocked, Urgent, Revoked, Destructive Actions |
| Info | `#0369A1` | `#F0F9FF` | `#BAE6FD` | In Progress, Planned, Open Invoice, Admin Role |
| Neutral | `#344054` | `#F2F4F7` | `#D0D5DD` | Draft, Archived, Viewer, Todo, Void |

---

## 3. Typography (Offline System Font Stack)

- **Sans-serif (`--font-sans`)**:
  `-apple-system, BlinkMacSystemFont, "Pretendard", "Apple SD Gothic Neo", "Segoe UI", "Malgun Gothic", "Noto Sans KR", Roboto, Helvetica, Arial, sans-serif`
- **Monospace (`--font-mono`)**:
  `"JetBrains Mono", "SFMono-Regular", ui-monospace, Consolas, "Liberation Mono", Menlo, monospace`

| Scale | Token | Size / Line-Height | Weight | Usage |
|---|---|---|---|---|
| Display | `--text-display` | `2.5rem / 1.15` | 700 | Marketing hero headline |
| H1 | `--text-2xl` | `1.5rem / 1.3` | 700 | Page titles (`h1`) |
| H2 | `--text-xl` | `1.125rem / 1.35` | 600 | Section headers, card titles |
| H3 | `--text-lg` | `1rem / 1.4` | 600 | Sub-sections, modal headers |
| Body | `--text-base` | `0.875rem / 1.5` | 400 | App UI default body, table cells, inputs |
| Small | `--text-sm` | `0.8125rem / 1.45` | 400–500 | Secondary metadata, badges, helper text |
| Micro | `--text-xs` | `0.75rem / 1.4` | 500 | Table headers, timestamps, keyboard hints |

---

## 4. Layout System & Breakpoints

- **App Shell (`layouts/app.html`)**:
  - Left Sidebar: `256px` fixed on desktop (`≥ 1024px`), slide-over drawer below `1024px`.
  - Top Bar: `60px` sticky header with mobile toggle, page breadcrumb/context, global search (`/` shortcut), notification bell with unread counter, and user menu.
  - Content Container: Fluid up to `1320px` max-width with `24px`–`32px` padding.
- **Public Shell (`layouts/public.html`)**:
  - Centered `1160px` container, `68px` sticky top navigation, full-bleed alternating section bands, 4-column footer.
- **Auth Shell (`layouts/auth.html`)**:
  - Two-column desktop split (`44%` brand/product overview panel on `#131A24`, `56%` centered crisp auth card on `#F6F7F9`); single-column below `900px`.
- **Print Invoice (`static/css/print.css`)**:
  - `@media print` strips sidebar, top bar, breadcrumbs, and action toolbars so `/o/<slug>/invoices/<id>` prints as a clean A4/Letter business document.

---

## 5. Core Components (`templates/components/macros.html`)

| Component | Macro / Pattern | Notes |
|---|---|---|
| Inline Icons | `icon(name, size=16)` | 40+ consistent 1.75px stroke SVGs, `aria-hidden="true"` |
| Status & Role Badges | `badge()`, `status_badge()` | Dot indicator + accessible foreground/background pairing |
| Initials Avatar | `avatar(initials, size, tone)` | Deterministic color accents, `sm` / `md` / `lg` |
| KPI Cards | `kpi_card()` | Tabular figures, delta arrow/pill, subtle icon frame |
| Data Tables | `.table-wrap > table.data-table` | Sticky/muted header, row hover, right-aligned numbers, responsive scroll |
| Filter Toolbar | `.filter-bar` | Inline search, select filters, date inputs, apply/reset |
| Pagination | `pagination()` | Preserves active query parameters, page range + item total |
| Empty States | `empty_state()` | Bespoke inline SVG scene + title + directive copy + optional CTA |
| Flash & Toasts | `flash_messages()`, `Planwright.toast()` | Auto-reads passed `flashes` or Flask `get_flashed_messages()` |
| Confirm Modal | `data-confirm` + `#pw-confirm-modal` | Custom accessible modal replacing browser `confirm()` |
| Inline Modals | `data-modal-open="id"` | Create project, edit project, change plan, etc. |
| SVG Charts | Pure Jinja + Inline SVG | Dashboard mini-chart & Usage report bar chart with hover tooltips |

---

## 6. Security & Template Hygiene Rules (Design Layer)

- **Strict Autoescaping**: Zero occurrences of `|safe` or `{% autoescape false %}` across all Jinja templates.
- **Defensive Context Handling**: Every template declares its expected context variables in a Jinja header comment `{# ... #}` and guards optional keys gracefully so partial backend integration never crashes rendering.
- **CSRF Ready**: Forms include an optional hidden `csrf_token` field rendered only if `csrf_token` is defined in template context.
- **Zero External Assets**: All CSS, JS, brand marks, icons, and illustrations are self-contained inside `app/static/` and `app/templates/`.
