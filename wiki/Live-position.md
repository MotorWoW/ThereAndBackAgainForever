# Live position

*Off by default, and at your own risk.*

Normally your arrow on the map is where you were at your last `/reload`. With live position on, it
follows you as you play, the map can stay centred on you (**Follow**, by *Find me*), and routes learn
your pace.

## Turning it on: two places

1. **In game**: `/there` → **Options** → **Live position** (or `/there live on`). The first time, a box
   explains the risk and asks you to tick *I understand and accept the risk*. The addon then draws a
   small strip of coloured squares (about 84 × 3 pixels) at the very top-left of the game's window,
   holding your zone, coordinates and facing. It updates five times a second.
2. **On the map**: the **Map** tab → **Live position: follow where I am**.

Both have to be on. If it's on in game and not on the map, the Map tab says so.

The line under the switch says what it's doing: *Reading: Elwynn Forest 42.1, 65.7* when it works.

## What it needs

- **The game on screen.** The map reads the strip off the screen, so the game has to be visible: the
  map on a second screen, or beside the game. The strip stays up with the interface hidden (Alt+Z).
- **Linux**: `grim` (the installer offers it), and a compositor with wlr-screencopy (niri, Sway and
  Hyprland have it).
- **Windows**: WoW's **Display Mode** set to **Windowed (Fullscreen)**; in true fullscreen Windows'
  screen copy can't see the game.
- In instances the game doesn't give addons your position, so the arrow waits until you're out.

## The risk

Reading the screen from outside the game doesn't touch the game, its memory or its files. But it is
the technique "pixel bots" use, and Blizzard's terms bar software it hasn't authorised from reading
information from the game. Blizzard hasn't said whether this counts. Use it at your own risk, or leave
it off: everything else works without it.

## Options

- `/there live off` turns the strip off.
- `/there live size 4` (or the − / + in the options) makes its squares bigger, 2–8 screen pixels each,
  if the map has trouble reading it.
- If live position was on before 1.5, it's off after the update until you accept the disclaimer.

## When it doesn't work

- **Nothing happens**: it has to be on in game *and* on the map.
- **"Looking for the strip"**: check the strip is on screen at the game's top-left corner, not
  covered by another window. If it's there but not read, try `/there live size 4`.
- **"Couldn't read the screen"**: on Linux, grim can't capture (your compositor needs
  wlr-screencopy); on Windows, see `%LOCALAPPDATA%\tabaf\map.log`.
- **"Reading, but the game isn't giving a position here"**: you're in an instance.
