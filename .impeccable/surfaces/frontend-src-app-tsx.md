---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/App.tsx"
related_targets: []
---

# Surface: Rutinas app shell (library, routine editor, recorder, player)

Mode: Operate. Audience: non-technical Windows / Debian-family Linux users recording PC routines. Task: record, review, tune and replay routines; stop anytime.

## Direction contract

THESIS: A routine is a player-piano roll: recording punches it, playback lets it play itself. Refuses the category default of a grey settings table with a blue accent.

OWN-WORLD: Kraft roll paper ground (#D9C7A3 family, tinted neutrals derived from it), dark fallboard-wood band (#2A1F1A) for header and nav, sepia ink text, rust red (#B4442C) for recording and the tracker-bar playhead, felt green (#4C6B5A) for waits and playing state. Libre Franklin throughout, tabular numerals for every time. Rounded slot shapes like roll perforations; cards are paper leaves on the kraft, not floating white boxes.

STORY: The visitor sees their shelf of rolls, opens one, reads it as steps and as a punched timeline, sets repetitions (1, 2, N, infinite), and presses play knowing exactly how to stop (F10).

FIRST VIEWPORT: Dark wood header with "Rutinas" and the rust "Grabar nueva rutina" action at right; below, a horizontal shelf of routine rolls (name, steps, duration); below that the open roll: title, play controls, and the lane timeline (Ratón / Teclado / Esperas) with slots positioned by time and a rust playhead.

FORM: Pick card (own top grounded candidate, position 1 of 7). seed:f0cc026d065fdaf1. Signature interaction: the tracker-bar playhead sweeps the roll during playback and the current slot fills; hovering a slot highlights its step and its spot on the monitor map.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
