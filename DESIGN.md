---
name: Rutinas
description: Record a PC routine once, replay it like a player-piano roll.
colors:
  rust: "#b4442c"
  rust-deep: "#923522"
  rust-wash: "#ecd2bf"
  rust-ink: "#5e2416"
  felt: "#4c6b5a"
  felt-deep: "#3b5546"
  felt-wash: "#d3dcc8"
  felt-ink: "#233a2e"
  kraft: "#d9c7a3"
  kraft-deep: "#cdb98f"
  kraft-line: "#bfa97c"
  leaf: "#f1e7d0"
  leaf-hover: "#f7efdc"
  leaf-2: "#e8dbbd"
  leaf-line: "#d8c7a2"
  field-paper: "#fbf6ea"
  wood: "#2a1f1a"
  wood-2: "#3a2c24"
  wood-3: "#4a382d"
  wood-text: "#ede2c8"
  wood-muted: "#bba786"
  ink: "#2a1f1a"
  ink-2: "#57432f"
  ink-3: "#6b5541"
  hole: "#2a1f1a"
typography:
  display:
    fontFamily: "Libre Franklin Variable, Libre Franklin, system-ui, sans-serif"
    fontSize: "6rem"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.04em"
    fontFeature: "tnum"
  headline:
    fontFamily: "Libre Franklin Variable, Libre Franklin, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 800
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Libre Franklin Variable, Libre Franklin, system-ui, sans-serif"
    fontSize: "1.375rem"
    fontWeight: 800
    letterSpacing: "-0.015em"
  title-sm:
    fontFamily: "Libre Franklin Variable, Libre Franklin, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Libre Franklin Variable, Libre Franklin, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.45
  body-sm:
    fontFamily: "Libre Franklin Variable, Libre Franklin, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Libre Franklin Variable, Libre Franklin, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 700
    letterSpacing: "0.06em"
rounded:
  sm: "6px"
  md: "10px"
  lg: "14px"
  slot: "999px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "14px"
  lg: "18px"
  xl: "28px"
  gutter: "32px"
components:
  button:
    backgroundColor: "{colors.leaf}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 14px"
    height: "38px"
  button-hover:
    backgroundColor: "{colors.leaf-hover}"
  button-rust:
    backgroundColor: "{colors.rust}"
    textColor: "#ffffff"
    rounded: "{rounded.sm}"
    padding: "0 14px"
    height: "38px"
  button-rust-hover:
    backgroundColor: "{colors.rust-deep}"
  button-felt:
    backgroundColor: "{colors.felt}"
    textColor: "#ffffff"
    rounded: "{rounded.sm}"
    padding: "0 14px"
    height: "38px"
  button-felt-hover:
    backgroundColor: "{colors.felt-deep}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 14px"
    height: "38px"
  button-ghost-hover:
    backgroundColor: "{colors.leaf-2}"
  button-danger:
    backgroundColor: "{colors.rust-wash}"
    textColor: "{colors.rust-deep}"
    rounded: "{rounded.sm}"
  button-danger-hover:
    backgroundColor: "{colors.rust}"
    textColor: "#ffffff"
  button-lg:
    rounded: "{rounded.md}"
    padding: "0 22px"
    height: "46px"
    typography: "{typography.title-sm}"
  input:
    backgroundColor: "{colors.field-paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "7px 11px"
    height: "38px"
  topbar:
    backgroundColor: "{colors.wood}"
    textColor: "{colors.wood-text}"
    padding: "0 32px"
    height: "64px"
  roll-card:
    backgroundColor: "{colors.leaf}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "14px 14px 12px"
    width: "236px"
  panel:
    backgroundColor: "{colors.leaf}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "18px"
  slot:
    backgroundColor: "{colors.hole}"
    rounded: "{rounded.slot}"
    height: "22px"
  slot-current:
    backgroundColor: "{colors.felt}"
  chip:
    backgroundColor: "{colors.leaf-2}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.slot}"
    padding: "2px 10px"
  chip-completed:
    backgroundColor: "{colors.felt-wash}"
    textColor: "{colors.felt-ink}"
  chip-error:
    backgroundColor: "{colors.rust-wash}"
    textColor: "{colors.rust-ink}"
  playbar:
    backgroundColor: "{colors.felt-deep}"
    textColor: "#eef3ea"
    padding: "10px 32px"
  toast:
    backgroundColor: "{colors.wood}"
    textColor: "{colors.wood-text}"
    rounded: "{rounded.md}"
    padding: "12px 14px"
---

# Design System: Rutinas

## Overview

**Creative North Star: "Rollo de pianola"**

A routine is a player-piano roll. Recording punches it; playback lets it play itself. The whole interface is built from the materials of that instrument: kraft roll paper as the ground, lighter paper leaves laid on it as cards, a dark fallboard-wood band carrying the app chrome, sepia ink for every word, and holes punched through the paper wherever a step or a moment is marked. The timeline is not a chart dressed up as a roll: it is the roll, with lanes for Ratón, Teclado and Esperas, capsule perforations placed by time, sprocket holes along both edges, and a rust tracker bar that sweeps across while the routine plays.

Density is calm and operational. The user is a non-technical person who must always know what will happen and how to stop it, so the surface favors large hit targets (38px default controls, 46px primary actions), plain Spanish labels, tabular numerals for every time, and exactly two chromatic voices: rust for what punches or interrupts, felt green for what plays itself. Everything else is paper, wood and ink.

The system refuses the category default for this kind of tool: a grey settings table with a blue accent and floating white cards.

**Key Characteristics:**
- Warm, tinted neutrals derived from kraft paper; no grey and no pure-white surfaces.
- Two accents with fixed meanings: rust (record, playhead, destructive, alert, "you are here") and felt (play, playing, waits, done).
- One typeface, Libre Franklin, carried by weight (400 to 800) and tight negative tracking on headings.
- Perforations as the recurring form: pill capsules with an inset "punch" shadow.
- Paper leaves lift on hover; wood chrome is the only dark surface.

## Colors

A paper-and-wood palette with two inks of meaning: warm kraft neutrals throughout, rust and felt green used only where they carry state.

### Primary
- **Pianola Rust** (rust): the record action ("Grabar nueva rutina"), the tracker-bar playhead, the countdown numerals, the recording dot, freshly punched holes, the active-section underline in the nav, the active marker on the monitor map, caret and text selection. Its deep shade (rust-deep) is hover and pressed fills; its wash (rust-wash) grounds warnings, error chips and the destructive button at rest; rust-ink is text on that wash.

### Secondary
- **Felt Green** (felt): everything that plays itself. The play button, the quick-play disc on each roll card, the "on" state of switches, the current slot while playing. Felt-deep paints the playing band and the Esperas lane perforations; felt-wash grounds the current step row, the playback summary and completed chips; felt-ink is text on that wash.

### Neutral
- **Kraft Roll** (kraft): the page ground. Kraft-deep fills recessed wells (segmented control track, monitor shapes, sprocket holes); kraft-line is the default 1px border, the shelf rule and the scrollbar thumb.
- **Paper Leaf** (leaf): cards, panels, dialogs, the roll sheet. Leaf-hover is the hovered leaf; leaf-2 is the secondary paper (icon tiles, ghost-button hover, mini-roll ground, record-card footer); leaf-line divides inside a leaf (panel heads, table rows, lane rules).
- **Field Paper** (field-paper): the lightest paper, reserved for writable or opened things: inputs, kbd keys, the open step row, the focused title.
- **Fallboard Wood** (wood): the header band, mobile bottom nav, save bar, toasts, slot tooltips and the "running" chip. Wood-2 and wood-3 are hover steps on wood; wood-text and wood-muted are the inks on wood.
- **Sepia Ink** (ink, ink-2, ink-3): primary text, secondary text (meta, descriptions, labels), tertiary text (ruler numbers, lane labels, footers). Hole shares ink's value but names the punched perforation.

### Named Rules
**The Two Inks Rule.** Rust means "this punches or interrupts": recording, the playhead, destruction, alerts, and the marker of where you are. Felt means "this plays by itself": play, playing, waits, done. No other hue appears, and neither accent is ever decoration.

**The No White Leaf Rule.** Cards, panels and dialogs are paper leaves on kraft (leaf), never white boxes. Pure white appears only as text on rust or felt fills.

**The Wood Is Chrome Rule.** The dark wood surface belongs to app chrome and transient overlays (header, bottom nav, save bar, toasts, tooltips). Content never sits in a wood panel.

## Typography

**Display Font:** Libre Franklin Variable (with Libre Franklin, system-ui, sans-serif)
**Body Font:** Libre Franklin Variable (same stack)

**Character:** A single sturdy grotesque doing all the work, its heavy 800 weight with slight negative tracking giving headings the stamped, printed feel of a roll label while body text stays plain and readable for non-technical users.

### Hierarchy
- **Display** (800, 6rem, line-height 1, -0.04em, tabular): the recording countdown only, in rust.
- **Headline** (800, 1.75rem, -0.02em): page titles, the editable routine title, empty-state and recording-card headings.
- **Title** (800, 1.375rem): shelf heading, dialog headings, recording stats values.
- **Title small** (700, 1.125rem): panel headings, step numbers, large-button labels.
- **Body** (400, 0.9375rem, 1.45): default text and controls (buttons at 600). Prose caps at 46 to 80ch depending on context (hints 62ch, page intros 70ch).
- **Body small** (400 to 600, 0.8125rem): meta lines, field labels (600, ink-2), hints, step details, chips.
- **Label** (700, 0.75rem, 0.06em, uppercase): timeline lane names and table column headers only.

### Named Rules
**The Tabular Time Rule.** Every time, count, step number and duration renders with tabular numerals, so a running clock never jitters.

**The One Family Rule.** Hierarchy comes from weight and size inside Libre Franklin; no second family, no system display face.

## Layout

A single centered column (max 1440px) with 28px top and 32px side padding and 120px bottom clearance for the floating save bar. The library view stacks three bands: a horizontally scrolling shelf of 236px roll cards (scroll-snap, closed by a 2px kraft-line rule), the open roll's head and timeline at full width, and a two-column grid of the step list (fluid) beside a sticky 380px options column (stuck 84px from top, under the header). The playing band is sticky directly under the 64px header.

Spacing runs on a small set of steps: 6, 10, 14, 18, 28 and 32px. 18px is the gap between panels and inside panel bodies; 14px is card padding and shelf gap; 6 to 10px separates controls within a row.

Responsive: at 1100px the editor and history grids collapse to one column and the options column stops sticking. At 760px the nav leaves the header and becomes a 62px wood bottom bar (icons over labels, the rust indicator flipping to the top edge), side padding drops to 14px, the record button shortens to "Grabar", and the save bar and toasts rise above the bottom bar. At 480px the repetitions control becomes a 2x2 grid. With `hover: none`, step tools are always visible instead of appearing on hover.

## Elevation & Depth

A hybrid: paper leaves carry soft, low, warm-tinted shadows (ink-colored, never black-grey at rest), and holes are cut into the paper with an inset shadow. Depth reads as paper on a desk, not as floating panels. Overlays (dialogs, the recording card, save bar, toasts) use a deeper ambient shadow and a translucent wood scrim with a slight blur.

### Shadow Vocabulary
- **Leaf** (`box-shadow: 0 1px 0 rgba(42,31,26,0.06), 0 3px 10px -4px rgba(42,31,26,0.28)`): every card and panel at rest.
- **Lift** (`box-shadow: 0 2px 0 rgba(42,31,26,0.06), 0 10px 24px -10px rgba(42,31,26,0.45)`): hovered or selected roll card, menus, tooltips.
- **Punch** (`box-shadow: inset 0 1.5px 1.5px rgba(0,0,0,0.55), 0 1px 0 rgba(255,252,240,0.55)`): perforations: timeline slots, monitor-map marks, empty-state step holes, switch tracks.
- **Overlay** (`box-shadow: 0 30px 60px -20px rgba(0,0,0,0.6)`): dialogs and the recording card; `0 14px 30px -12px rgba(0,0,0,0.6)` for the save bar and toasts.

### Named Rules
**The Punched Hole Rule.** The inset punch shadow is only for things cut through the paper: perforations, markers, holes. It never sits on a raised surface.

**The Leaves Lift Rule.** Leaves rest on the leaf shadow and rise 2px to the lift shadow on hover or selection; they never float at rest.

## Shapes

Gently rounded paper (6px for controls and rows, 10px for cards, panels, menus and large buttons, 14px for dialogs, the empty state and the save bar) set against fully round capsules for anything punched: timeline slots, chips, switch tracks, step holes and progress bars (999px). The roll sheet carries a 1px ink-3 border and a row of sprocket holes along its top and bottom edges, drawn as a repeating radial pattern of kraft-deep dots at 14px pitch. kbd keys are paper keycaps with a 2px bottom border.

**The Perforation Rule.** A capsule (999px) always means a hole or a token in the roll; rectangles with soft corners are paper. Do not round paper into pills.

## Components

### Buttons
Tactile paper keys that press down 1px when clicked.
- **Shape:** gently rounded (6px); large variant 10px at 46px height with 22px padding.
- **Default:** leaf fill, kraft-line border, ink text, 600 weight, 38px tall, 14px padding, 8px gap to an inline SVG icon. Hover lightens to leaf-hover and darkens the border to ink-3.
- **Rust:** the record and "Terminar y guardar" actions; rust fill, white text, rust-deep border, hairline drop. Hover fills rust-deep.
- **Felt:** the play action; felt fill, white text, felt-deep border. Hover fills felt-deep.
- **Ghost:** transparent; hover takes leaf-2. On wood it takes wood-text ink and a wood-3 hover.
- **Danger:** rust-wash ground with rust-deep text at rest, flipping to solid rust with white text on hover.
- **Icon button:** 32px square, transparent, ink-2 icon; hover leaf-2; danger variant hovers rust-wash.
- **Focus / Disabled:** 2px ink outline at 2px offset (wood-text on the header); disabled drops to 50% opacity without the press.

### Chips
- **Style:** capsule, 0.8125rem at 650 weight, leaf-2 with ink-2 at rest.
- **State:** completed in felt-wash/felt-ink, error in rust-wash/rust-ink, running in wood/wood-text.

### Cards / Containers
- **Roll card:** a 236px paper leaf (10px corners, 14px padding) with the routine name, steps and duration in tabular numerals, a mini roll of capsules (ink for actions, felt-deep for waits), a footer line, and a 30px round felt quick-play disc at top right. The whole card is the link; selected takes a 1px ink border and the lift shadow.
- **Panel:** leaf, 10px corners, leaf shadow, a 14px by 18px head divided by leaf-line, 18px body with 20px gaps.
- **Notice:** rust-wash with a muted rust border and rust-ink text, 10px corners, for system warnings (such as Wayland).

### Inputs / Fields
- **Style:** field-paper fill, 1px kraft-line border, 6px corners, 38px tall; placeholders in a muted sepia; labels above in 600 ink-2 small text; hints in ink-3.
- **Focus:** border goes to ink with a 3px soft rust glow (rgba(180,68,44,0.22)); hover darkens the border to ink-3.
- **Segmented control:** a recessed kraft-deep well (inset shadow, 3px padding) holding transparent options; the pressed option becomes a raised leaf.
- **Switch:** a 40x24 punched track in kraft-line that turns felt when on, with a leaf knob sliding 16px.

### Navigation
- **Style:** the 64px sticky wood header holds the paper-roll mark and "Rutinas" (800, 1.25rem), then nav links in wood-muted 600 text with 17px icons. Hover lifts text to wood-text on a wood-2 ground; the current page gets wood-text and a 3px rust underline at the bottom edge. The rust record action sits alone at the right end.
- **Mobile:** below 760px the links move to a fixed wood bottom bar, stacked icon-over-label, with the rust indicator on the top edge.

### Timeline Roll (signature)
The open routine as a punched roll: a leaf sheet with sprocket perforations on both edges, uppercase lane labels at left (Ratón, Teclado, Esperas), a tabular time ruler, dashed lane dividers and faint tick rules. Each step is an ink capsule (22px tall, 12px minimum width) positioned and sized by its time; mouse moves are thin 8px capsules at 35% opacity; waits are felt-deep. Hovering a slot darkens it to ink-3, stretches it vertically, shows a wood tooltip and highlights the matching step row and monitor-map marker. During playback a 2px rust playhead with a small rust tab sweeps the roll on a per-frame linear transform; the current slot fills felt with a felt-wash halo and finished slots fade.

### Recording Card (signature)
A paper card over a wood scrim. During countdown it shows the huge rust tabular numeral. While recording it shows a pulsing rust dot beside the heading, a recessed punch strip where each captured burst of actions punches a new hole (scaling in from rust to hole-ink) behind a rust bar, a three-column stats row (time, actions, stop key as a kbd), and a leaf-2 footer with Descartar and the rust "Terminar y guardar".

### Playing Band and Save Bar
The playing band is a felt-deep strip sticky under the header, dropping in on start: routine name, tabular progress meta, a wood-text progress fill on a dark track, and a light "Detener" button carrying the stop key. The save bar is a floating wood capsule (14px corners) centered at the bottom that rises in when there are unsaved edits.

### Motion
One easing for the whole system, cubic-bezier(0.22, 1, 0.36, 1), at 120 to 260ms: buttons and fields 140 to 160ms, card lift 220ms, overlays and bars 200 to 260ms. Entrances fade and rise 4 to 16px. The playhead is the only linear, continuous motion. Reduced-motion collapses all animation and transitions.

## Do's and Don'ts

### Do:
- **Do** keep rust for record, the playhead, destructive actions, alerts and the "you are here" marker (nav underline, active map mark), and felt for play, playing, waits and done.
- **Do** lay content on paper leaves (leaf, #f1e7d0 family) over the kraft ground, with the leaf shadow at rest and the lift shadow on hover or selection.
- **Do** draw any step, event or marker that lives in the roll as a capsule perforation with the punch inset shadow.
- **Do** set every time, count and step number in tabular numerals.
- **Do** show the stop key as a kbd keycap wherever recording or playback is running, so the way out is always visible.
- **Do** keep controls at 38px minimum height and primary actions at 46px.

### Don't:
- **Don't** use a grey settings table with a blue accent, or floating white cards; the ground is kraft and the cards are paper.
- **Don't** introduce a third accent hue or use rust or felt as decoration.
- **Don't** put content panels on wood; wood is chrome and transient overlays only.
- **Don't** use the punch inset shadow on raised surfaces, or round paper surfaces into pills.
- **Don't** add a second typeface; build hierarchy with Libre Franklin weight and size.
