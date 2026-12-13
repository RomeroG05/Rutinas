# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React (Vite + TypeScript) frontend, Django backend, Python engine (pynput) that captures and replays global mouse and keyboard input. The UI runs in the user's own browser at a local address (127.0.0.1); there is no cloud component. User-confirmed: React + Django, browser-local UI.

## Users

Non-technical people on a personal Windows or Debian-family Linux PC (Ubuntu, Linux Mint) who repeat the same sequence of actions on their computer and want to record it once and replay it. Example job: open the browser, search YouTube, play music, close the browser.

## Product Purpose

Record a routine of real PC actions (clicks, typing, shortcuts, scrolls, mouse paths) with one button, then replay it faithfully, once, a chosen number of times, or indefinitely until stopped. Success: a routine recorded on one monitor setup still lands on the right spot when replayed on another.

## Positioning

Monitor-independent replay: every pointer position is stored with the monitor it happened on and its position relative to that monitor's edges, so routines survive a different resolution, monitor count, or arrangement.

## Operating Context

- The UI lives in a browser tab; recording and replay act on the whole desktop, so the UI must never be required mid-routine. Global hotkeys stop recording and abort playback.
- Linux requires an X11 session (Linux Mint default; Ubuntu via "Ubuntu on Xorg"). On Wayland the app shows a clear warning with instructions.
- Started by one-click scripts (Windows .bat, Linux .sh) that set up everything for a non-technical user.

## Capabilities and Constraints

- Record with countdown; stop with a global hotkey.
- Routine editor: steps can be deleted, reordered, re-timed; insertable steps: wait, open web address, open program, type text, key shortcut.
- Playback options: repetitions (1, 2, N, infinite), speed, target monitor, coordinate adaptation, mouse path replay.
- Emergency stop hotkey during playback.
- Run history per routine.

## Product Principles

1. Never trap the user: there is always a visible, global way to stop.
2. Speak plainly: no developer jargon in the interface.
3. Recorded routines must be trustworthy across screen setups.
4. Show what will happen before it happens.

## Accessibility & Inclusion

Spanish-language interface. Keyboard operable; clear focus; readable at default zoom.
