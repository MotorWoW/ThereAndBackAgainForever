# There and Back Again Forever

**The in-game half of There and Back Again Forever**, a free desktop map for WoW Forever (Linux and
Windows) meant for a second screen beside the game. The map shows what each of your characters has
explored and every place still left for the Explorer achievements, plans the quickest route through
them over the real ground, and hands that route back to the game, where this addon follows it with
TomTom's arrow.

**This addon needs the desktop map** to be much use. The map, its install guide and its source are on
the project's GitHub page (the *Source* link on this page), along with the wiki.

## What the addon does

- **Records what you explore**, by OpenMap's own rules, so the map and OpenMap always agree. Also
  where you are, your level, the flight paths you know, where your hearthstone is bound and when it's
  ready, and your mount's speed, so the map's routes and times fit your character.
- **Follows the map's routes.** On the map, press *Copy for the game*; in game, type **/there**, press
  **Ctrl+V** and click *Follow route*. TomTom's arrow leads you round what's in the way, stop by stop,
  and moves on by itself: when you explore a place, take a flight, reach a dock or cast your
  hearthstone.
- **A minimap button** for the route window (right-click: options).
- **Options in game** (**/there** → Options, or the game's AddOns settings): TomTom's arrow or the
  game's own map pin, a chat line for each stop, and the two optional features below.

The game only lets addons write to disk when you /reload or log out, so that's when the map updates.
The addon sends nothing anywhere: the desktop map reads the file the game writes.

## Commands

| | |
|---|---|
| **/there** | paste a route; the window's other tab has the options |
| **/there minimap** | hide or show the minimap button |
| **/there next** / **back** | skip a stop / go back one |
| **/there status** | what's next, and your Explorer count |
| **/there stop** | drop the route |
| **/there live on** / **off** | live position (off by default) |
| **/there pins on** / **off** | the map's pins as TomTom waypoints (off by default) |

## Two optional features, off by default

Both are grey areas with Blizzard, so each stays off until you turn it on, in game, after a box
explains the risk and you tick *I understand and accept the risk*:

- **Live position**: the addon draws a small strip of coloured squares at the corner of the screen,
  which the desktop map reads off the screen so its arrow follows you. It doesn't touch the game, but
  reading the screen is what pixel bots do, and Blizzard has never said whether this counts.
- **Desktop pins**: the map writes your own map pins into this addon's folder, and the addon shows
  them as TomTom waypoints, the way the TSM and Raider.IO apps update their addons.

Everything else works without them.

## You'll also want

- **OpenMap** (required by the desktop map: the map is drawn from its files).
- **TomTom** (recommended: the arrow).

## Updating with the CurseForge app

Fine to do. The desktop map fills in the addon's list of places to explore (and your pins, if they're
on) by itself after an update; /reload afterwards.

---

Free and open source under the GPL-3.0. Bugs and ideas: the *Issues* link on this page. Not made or
endorsed by Blizzard Entertainment.
