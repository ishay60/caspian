---
name: Caspian
description: Harmonic analysis for Israeli songs, set as a cassette J-card inlay.
colors:
  label-stock: "#EDF1F2"
  label-stock-light: "#F8FAFA"
  label-stock-shade: "#E3E9EB"
  hairline: "#D3DCDE"
  hairline-strong: "#AEBBBF"
  ink: "#122127"
  ink-secondary: "#2E4148"
  ink-muted: "#56666B"
  staff-line: "#A9B7BB"
  oxide: "#2B1A14"
  oxide-raised: "#3A251D"
  oxide-rule: "#4D3328"
  on-oxide: "#F3EEE9"
  on-oxide-muted: "#C4B2A7"
  function-diatonic: "#1C7254"
  function-secondary-dom: "#7A3FB0"
  function-borrowed: "#8F5309"
  function-diminished: "#B83325"
  function-deceptive: "#1B68A0"
  stripe-diatonic: "#5FC39B"
  stripe-secondary-dom: "#B48BEA"
  stripe-borrowed: "#E3A24A"
  stripe-diminished: "#F07A6B"
  stripe-deceptive: "#5FAEE6"
  stripe-other: "#9C8F88"
  night-bg: "#0E1A1F"
  night-surface: "#14242A"
  night-surface-2: "#1B2F36"
  night-border: "#273C44"
  night-border-strong: "#3E565E"
  night-text: "#E3ECEE"
  night-text-secondary: "#B7C6CA"
  night-neutral: "#8FA3A9"
  night-oxide: "#33201A"
  night-oxide-raised: "#422A21"
  night-oxide-rule: "#5A3D31"
typography:
  display:
    fontFamily: "Karantina, Rubik, system-ui, sans-serif"
    fontSize: "6rem"
    fontWeight: 700
    lineHeight: 0.86
    letterSpacing: "0em"
  headline:
    fontFamily: "Karantina, Rubik, system-ui, sans-serif"
    fontSize: "3.25rem"
    fontWeight: 700
    lineHeight: 0.86
    letterSpacing: "0em"
  title:
    fontFamily: "Rubik, Noto Sans Hebrew, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.4
  body:
    fontFamily: "Rubik, Noto Sans Hebrew, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
    fontFeature: "'kern', 'liga'"
  lead:
    fontFamily: "Rubik, Noto Sans Hebrew, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 400
    lineHeight: 1.6
  control:
    fontFamily: "Rubik, Noto Sans Hebrew, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 500
    lineHeight: 1
  label:
    fontFamily: "Rubik, Noto Sans Hebrew, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.3
  chord:
    fontFamily: "Rubik, Noto Sans Hebrew, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 600
    lineHeight: 1.25
  rehearsal:
    fontFamily: "Rubik, Noto Sans Hebrew, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
    lineHeight: 1
  lead-sheet:
    fontFamily: "JetBrains Mono, ui-monospace, monospace"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  mark: "2px"
  spine: "3px"
  sm: "4px"
  md: "6px"
  lg: "8px"
  2xl: "10px"
  3xl: "12px"
spacing:
  band-gap: "3px"
  xs: "4px"
  sm: "8px"
  md: "16px"
  gutter: "24px"
  section: "32px"
  column-gap: "48px"
  header: "56px"
  container: "76rem"
components:
  button:
    backgroundColor: "{colors.label-stock-light}"
    textColor: "{colors.ink}"
    typography: "{typography.control}"
    rounded: "{rounded.md}"
    padding: "0 0.85rem"
    height: "2.25rem"
  button-hover:
    backgroundColor: "{colors.label-stock-shade}"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.label-stock-light}"
    typography: "{typography.control}"
    rounded: "{rounded.md}"
    padding: "0 0.85rem"
    height: "2.25rem"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink-secondary}"
    typography: "{typography.control}"
    rounded: "{rounded.md}"
    padding: "0 0.85rem"
    height: "2.25rem"
  button-quiet-hover:
    backgroundColor: "{colors.label-stock-shade}"
  button-lg:
    padding: "0 1.25rem"
    height: "2.75rem"
  segmented:
    backgroundColor: "{colors.label-stock-shade}"
    rounded: "9px"
    padding: "3px"
  segmented-option:
    backgroundColor: "transparent"
    textColor: "{colors.ink-muted}"
    typography: "{typography.control}"
    rounded: "{rounded.md}"
    padding: "0 0.8rem"
    height: "2rem"
  segmented-option-selected:
    backgroundColor: "{colors.label-stock-light}"
    textColor: "{colors.ink}"
  field:
    backgroundColor: "{colors.label-stock-light}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "0.55rem 0.75rem"
  popover:
    backgroundColor: "{colors.label-stock-light}"
    rounded: "{rounded.2xl}"
  cover:
    backgroundColor: "{colors.oxide}"
    textColor: "{colors.on-oxide}"
  rehearsal-mark:
    textColor: "{colors.ink}"
    typography: "{typography.rehearsal}"
    rounded: "{rounded.mark}"
    padding: "0 0.6rem"
    height: "1.9rem"
  chord-badge:
    backgroundColor: "transparent"
    typography: "{typography.chord}"
    rounded: "{rounded.md}"
    padding: "6px 10px 4px"
  harmony-band:
    backgroundColor: "{colors.oxide}"
    height: "3.5rem"
  spine:
    backgroundColor: "{colors.oxide}"
    rounded: "{rounded.spine}"
    width: "28px"
  workspace:
    backgroundColor: "{colors.label-stock-light}"
    rounded: "{rounded.3xl}"
    padding: "24px"
---

# Design System: Caspian

## Overview

**Creative North Star: "The Cassette Inlay"**

Every song is a tape in your hand. Its J-card cover, a tape-oxide brown field, carries the title at poster scale, the key, and a stripe band that prints the whole harmony at once: one stripe per chord, coloured by harmonic function, grouped by section. Below the cover sits cool label stock: a tabular tracklist of sections, the chord inspector, and the sections themselves, each opened by a boxed rehearsal mark as in a printed score.

The system is quiet so the harmony can be loud. The interface itself is ink on pale blue-grey stock with hairline rules and almost no shadow; the only hues on screen are the five harmonic-function colours, so any colour a musician sees means something. Density is a workbench's, not a brochure's: tables, small sentence-case labels, tabular figures, controls at 36px. Display type is Karantina, a condensed Hebrew-and-Latin poster face, used only where a cassette label would shout (wordmark, song title, key, the selected chord). Hebrew content is first-class inside an English shell: titles take `dir="auto"`, the wipe-in of the stripe band reverses for RTL, and chord rows stay LTR.

Two themes share the world: Day ("label stock under lamp light") and Night ("dim room, low glare"). The oxide cover persists in both; Night darkens the stock and lifts the function colours to their stripe tints.

**Key Characteristics:**
- Oxide cover field owns the top of every page; label stock below.
- Five function colours are the only hues, always paired with a shape mark.
- Karantina condensed for titles; Rubik for everything you read and press; JetBrains Mono only for chord-over-lyrics.
- Small tiered radii (controls 6px, panels 10px); flat surfaces; shadow only on floating layers.
- The stripe band is the signature: on the cover, pinned under the header, and as a vertical spine minimap on wide screens.

## Colors

A two-material world, oxide brown and cool label stock, with five functional inks that carry all the meaning.

### Primary
- **Tape Oxide** (`oxide`): the cover field. Header, landing hero, song cover, the pinned compact band and the spine all sit on it. Inside `.cover` every semantic token is re-pointed (text becomes `on-oxide`, borders become `oxide-rule`, raised surfaces become `oxide-raised`, function colours become stripe tints), so any component placed on the cover adapts without its own variant.
- **Oxide Raised** (`oxide-raised`) and **Oxide Rule** (`oxide-rule`): raised controls and dividers on the cover.
- **Bone** (`on-oxide`) and **Faded Bone** (`on-oxide-muted`): text on oxide; the muted one for artist name, legend definitions and counts.

### Secondary: the harmonic functions
Each function has two printings. The **ink** printing is used on label stock (chord symbols, inspector headings, lead-sheet chords); the **stripe** printing is used on oxide and is also the Night theme's ink.
- **Diatonic Green** (`function-diatonic` / `stripe-diatonic`): chords built only from the key. The baseline; it carries no shape mark.
- **Lean Violet** (`function-secondary-dom` / `stripe-secondary-dom`): secondary dominants. Mark: arrow.
- **Borrowed Amber** (`function-borrowed` / `stripe-borrowed`): modal-interchange chords. Mark: open square.
- **Tension Red** (`function-diminished` / `stripe-diminished`): diminished readings. Mark: small circle. Also reused for errors and alerts.
- **Swerve Blue** (`function-deceptive` / `stripe-deceptive`): deceptive resolutions. Mark: wave.
- **Tape Grey** (`stripe-other`): other non-diatonic chords on the band (on stock they fall back to `ink-muted`). Mark: dot.

### Neutral
- **Label Stock** (`label-stock`): page background below the cover.
- **Bright Stock** (`label-stock-light`): surfaces: toolbar, fields, buttons, popovers, workspace card.
- **Stock Shade** (`label-stock-shade`): hover fills, pressed buttons, segmented-control track, chord hover.
- **Hairline** (`hairline`) and **Hairline Strong** (`hairline-strong`): row rules, control borders; strong for hover borders and table heads.
- **Ink** (`ink`): text, primary button fill, focus ring. The UI "accent" is ink itself; there is no brand hue.
- **Ink Secondary** (`ink-secondary`) and **Ink Muted** (`ink-muted`): supporting copy and labels.
- **Staff Line** (`staff-line`): notation staves.
- **Night** (`night-*`): the Night theme's equivalents of the stock, hairline and ink roles, and a slightly warmer, lighter oxide.

### Named Rules
**The Colour Means Something Rule.** The five function colours are the only hues in the product. They never decorate a control, a heading or an empty state; errors borrow Tension Red because it already means "tension".

**The Two Printings Rule.** On oxide use the stripe tint; on label stock use the ink. Never put an ink-printing function colour on the cover or a stripe tint on stock in Day.

**The Never Colour Alone Rule.** Every function colour appears with its FunctionMark shape or its name (legend, inspector label, aria-label). Diatonic is the one function with no mark, because it is the baseline.

## Typography

**Display Font:** Karantina (with Rubik, system-ui)
**Body Font:** Rubik (with Noto Sans Hebrew, system-ui)
**Label/Mono Font:** JetBrains Mono (with ui-monospace), lead sheets only

**Character:** Karantina is a condensed poster face with real Hebrew, so a Hebrew song title reads like a hand-lettered tape spine. Rubik's soft geometry carries every word you read and every control you press, in both scripts.

### Hierarchy
- **Display** (Karantina 700, 3.75rem mobile / 5.5rem / 6rem desktop, line-height 0.86): the song title on the cover; the landing tagline at 2.75 / 4.4 / 5rem.
- **Headline** (Karantina 700, 2.75 to 3.25rem, 0.86): the key on the cover; the selected chord symbol in the inspector at 3.5rem, in its function colour; the wordmark at 2.1rem.
- **Title** (Rubik 600, 1rem): in-page headings ("Sections", fretboard explorer); 0.875rem for inspector subheads.
- **Body** (Rubik 400, 1rem, 1.55): reading text; the landing lead runs at 1.125rem with a 46ch measure.
- **Lead** (Rubik 400, 1.25rem): the larger lead step of the scale; artist line uses 1.125rem.
- **Control** (Rubik 500, 0.875rem, 1): buttons and segmented options; primary buttons step to 600.
- **Label** (Rubik 500, 0.8125rem, 1.3, `ink-muted`): figure captions, table heads. Sentence case, never uppercase.
- **Chord** (Rubik 600, 1.0625rem): chord symbols in badges, with the roman numeral at 0.75rem beneath.
- **Lead sheet** (JetBrains Mono, 0.9375rem, 1.5): chord-over-lyrics lines; chords at 700 in their function colour, lyrics in `ink-secondary`.

### Named Rules
**The Poster Only Rule.** Karantina appears only at headline size or above and only for names: product, song, key, selected chord. Never for buttons, body copy or labels.

**The Monospace Is Alignment Rule.** JetBrains Mono is reserved for the chord-over-lyrics block, where column alignment is the function. Nowhere else.

**The Tabular Figures Rule.** Counts, track numbers, confidence percentages and transposed keys use tabular numerals so columns line up like an inlay tracklist.

## Layout

A single 76rem container, padded 16px on mobile and 24px from 640px. The sticky oxide header is 56px tall. On an analysis the first viewport is the cover: nav row, display-scale title with the key opposite it (bottom-aligned, wrapping on narrow screens), the full-width stripe band at 48 to 56px tall, then the legend with counts. A single-row toolbar on bright stock follows (transpose, view switch, Show menu, actions pushed to the inline end).

Below, from 1024px the content is two columns: sections on the left, a sticky chord inspector on the right (22rem, 24rem from 1280px) with a 48px gap. Under 1024px the inspector becomes a bottom sheet. Sections are separated by a top hairline and 32px vertical padding; anchors carry an 80px scroll margin to clear the sticky header and band.

Navigation by harmony: under 1400px a thin 24px compact band is pinned beneath the header; from 1400px the band becomes a 28px vertical spine fixed in the inline-start margin. Both mark the section in view and dim the rest to 35%.

The landing keeps the whole first screen oxide: a 5:7 grid holds the tagline, lead and function legend on one side and the input workspace on the other.

Logical properties (`inset-inline-start`, `ms-auto`, `text-start`) are used throughout so the Hebrew interface mirrors cleanly.

## Elevation & Depth

Flat by default. Depth comes from the two materials (oxide over stock) and from tonal steps within stock (`label-stock` → `label-stock-light` → `label-stock-shade`), divided by 1px hairlines. `--shadow-sm` and `--shadow-md` are effectively a 4% hairline, not lift.

### Shadow Vocabulary
- **Pop** (`box-shadow: 0 12px 32px -12px rgba(18, 33, 39, 0.28), 0 0 0 1px rgba(18, 33, 39, 0.08)`; Night `0 16px 40px -12px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(227, 236, 238, 0.08)`): popovers, menus, the mobile inspector sheet.
- **Workspace lift** (`box-shadow: 0 18px 40px -24px rgba(18, 33, 39, 0.35)`): the input workspace card where it sits on the oxide landing.
- **Selected segment** (`box-shadow: 0 1px 2px rgba(18, 33, 39, 0.12)`): the chosen option inside a segmented control.

### Named Rules
**The Floating Only Rule.** A shadow means "this floats above the page": popovers, sheets, the workspace on the cover. Panels, cards, sections and buttons stay flat.

## Shapes

Small, tiered corners that read as printed card stock rather than app chrome: 6px for controls (buttons, fields, chord badges, menu items), 10px for panels and popovers, 12px for the input workspace. The rehearsal mark is nearly square (2px) with a 2px ink border, like the boxed letter in a score; the spine and checkboxes take 3px. Stripes themselves are unrounded rectangles separated by 3px gaps between sections and a 1px oxide inset between chords. Focus is a 2px ink outline offset 2px with a 4px radius (Bone on the cover).

## Components

### Buttons
Restrained and tactile: bordered stock tiles, ink type.
- **Shape:** gently squared (6px), 36px tall; large 44px; square icon button 36×36.
- **Default:** bright stock fill, hairline border, ink text, Rubik 500 0.875rem, 7px icon gap.
- **Hover:** border to Hairline Strong, fill mixes 60% toward Stock Shade; 120ms colour transitions.
- **Pressed / expanded** (`aria-pressed`, `aria-expanded`): Stock Shade fill with strong border.
- **Primary:** ink fill, bright stock text, weight 600; hover lightens ink 14% toward the page.
- **Quiet:** no border, transparent, Ink Secondary text; hover Stock Shade. Used for toolbar and header actions.
- **Disabled:** 45% opacity, not-allowed cursor.

### Segmented control
A Stock Shade track (3px padding, 9px radius) holding transparent 32px options in Ink Muted; the selected option becomes bright stock with ink text and the 1px segment shadow. Used for view mode and input-mode tabs.

### Inputs / Fields
- **Style:** bright stock, hairline border, 6px radius, 0.55rem × 0.75rem padding, Rubik 0.9375rem.
- **Focus:** no glow; the border turns ink. Hover strengthens the border.

### Popovers and sheets
Bright stock, 10px radius, Pop shadow. Menus are 13rem with 6px items that fill Stock Shade on hover; checkbox items use a 16px 3px-radius box that fills ink when on. The mobile inspector enters with `sheet-in` (260ms, 16px rise).

### Navigation
The oxide header holds the Karantina wordmark and quiet buttons with 17px stroked icons; labels hide under 640px. A skip link appears on focus.

### Cover and Harmony Band (signature)
The cover is the oxide field with title, artist, key and the stripe band. The band is one stripe per chord in its stripe tint, flex-weighted by chord count per section, each section a button that jumps to it and announces its chords. On first render the band wipes in (`ribbon-in`, 900ms, reversed for RTL). The same band runs thin as the pinned compact map and vertical as the spine; the current section gets a Bone outline and the rest dim to 35% (160ms).

### Tracklist
The section index set like a tape inlay: label-styled head row over a strong hairline, 0.55rem rows divided by hairlines, end-aligned tabular numbers, section names as ink links, and a "colour chords" column listing up to six non-diatonic chords in their ink with marks, then a muted "+n".

### Rehearsal mark
The section heading: a boxed label with a 2px ink border, 2px radius, Rubik 600 0.9375rem, 30px tall, with a tabular chord count beside it.

### Chord badge
A transparent 6px tile: symbol in its function ink (Rubik 600 1.0625rem), roman numeral and FunctionMark beneath in Ink Muted. Hover fills Stock Shade; selected takes a 1px border in the function colour and a 12% function tint over stock.

### Chord inspector
Selected chord in Karantina at 3.5rem in its function ink, roman numeral and section context, then a 24×10px swatch, mark and function name, its one-line definition, piano and guitar figures captioned with labels, a fact list, interpretation confidences in tabular figures, and substitutions under a hairline.

### Function legend
Swatch bar (20 to 36px wide, 10 to 14px tall), FunctionMark, name, and either a count (cover) or a definition (landing).

## Do's and Don'ts

### Do:
- **Do** open every page with the oxide cover (`#2B1A14`) and put everything else on label stock.
- **Do** re-use `.cover` to restyle any component placed on oxide instead of writing an oxide variant.
- **Do** pair every function colour with its FunctionMark shape or its name.
- **Do** print function colours as stripe tints on oxide and as inks on stock.
- **Do** keep controls at 6px radius and panels at 10px; the rehearsal mark at 2px with a 2px ink border.
- **Do** set counts and numbers in tabular figures, and chord-over-lyrics in JetBrains Mono.
- **Do** use `dir="auto"` for song titles, artists and section names, and logical properties for placement.
- **Do** keep motion to the two named moments (band wipe-in, sheet rise) plus 120 to 240ms state transitions, all disabled under reduced motion.

### Don't:
- **Don't** introduce a brand hue or use a function colour for decoration, buttons or headings.
- **Don't** set labels, headings or buttons in uppercase or tracked-out caps; labels are sentence case.
- **Don't** use Karantina below headline size or for UI controls.
- **Don't** shadow resting surfaces; only floating layers (popovers, sheets, the landing workspace) get a shadow.
- **Don't** stack identical bordered cards per section; sections are divided by hairlines and opened by a rehearsal mark.
- **Don't** add glows around active or playing states; selection is shown with a function-colour border and tint.
