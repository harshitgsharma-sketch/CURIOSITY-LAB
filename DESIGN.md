# Curiosity Lab — design

Who it's for: a curious reader in **Udaipur, Rajasthan**, mostly on a phone, often in the evening. Mode: *Read* with light *Operate* (filters, charts). Every page should answer "is this true?" and then "what does it mean for me here?"

## Story order (every dashboard)

1. **The question** people actually ask (`story.hook`), in plain words.
2. **What we found**: verdict pill + takeaway + one evidence line. Generated from the numbers, never hard-coded.
3. **What it means if you live in Udaipur** (`story.local`): 2–4 short points, local numbers first, honest about what can't be measured.
4. **Close to home: Udaipur & Rajasthan** (panels with role `local`), then *Where things stand now*, *The evidence that settles it*, *Supporting detail*, *Method* (collapsed), sources.

The hub follows the same logic: headline → *Udaipur & Rajasthan today* (live local readings) → local claims → all claims by verdict → the ten dashboards, each with its one-line local takeaway.

## Colour roles

| Token | Role |
|---|---|
| `--good` / `--warn` / `--bad` | Verdicts only: Holds up / Partly holds / Doesn't hold. Never decoration. |
| `--muted` | Can't be tested; secondary text |
| `--lake`, `--lake-soft`, `--lake-line`, `--lake-ink` | "Close to home": the sidebar shell, the *Udaipur today* band, the Udaipur story box and local panels. Named for Udaipur's lakes. |
| `--accent`, `--accent-2`, `--c3`–`--c6` | Chart series and links |
| `--bg`, `--card`, `--ink`, `--line` | Ground, surfaces, text, rules |

Light and dark are both composed explicitly (`prefers-color-scheme` plus `[data-theme]`); charts read colours from the tokens, so they follow the theme.

## Type and spacing

- System UI stack; body 16px / 1.55; prose capped near 65–75ch.
- Headings use `text-wrap: balance`; data uses tabular numerals.
- Steps: 13px labels and help, 14–15px secondary, 16px body, 19–20px story lines, 26–42px page titles.
- More space above a section heading than below it.

## Rules the code follows

- No coloured bars down one side of a box: verdict colour shows through the pill and a tinted full border.
- No eyebrow or kicker labels above headings; no emoji or glyphs as icons (the menu icon is an SVG).
- Phones: a sticky top bar with the menu, on-page contents folded into "On this page", and dropdowns instead of rows of more than five buttons. Touch targets are at least 36–44px.
- Selection, focus rings, caret and scrollbars are themed from the palette.
- Data files are versioned per build (`data/hub.js?v=…`) so readers never see stale numbers.

## Claim pages, replay, quiz and share cards

- **Shuffle the universe** (claim page): chance worlds are `--muted` dots; worlds at least as striking as reality are `--accent-2`; the
  real result is an `--ink` line. No verdict colours, because a single draw is not a verdict. With `prefers-reduced-motion` the 1,000 worlds
  appear at once instead of streaming in.
- **Share cards** are 1080×1080 PNGs drawn on a canvas with a fixed light palette, so they look the same wherever they are posted. The verdict
  word is the only coloured element. Hindi uses system Devanagari fonts (Noto Sans Devanagari, Kohinoor Devanagari, Mangal).
- **Quiz:** three equal buttons (one row of three on wide screens, stacked on phones), a confidence slider, and the verdict revealed
  only after the guess is locked in. Answers stay in `localStorage`.
- **Cross pages** sit in their own sidebar group, "Across dashboards", and in their own section on the hub; their meta claims (about the
  site's methods) are left out of the hub's claim counts.
