# The addon

*There and Back Again Forever* is the in-game half. On its own it does little; with the desktop map
it's what tells the map what you've explored, and what follows the map's routes in game.

## Getting it

- **With the desktop map** (the easiest): the installer, and the Setup tab's *Set up*, put it in the
  game's `Interface/AddOns` for you, and keep it in step with the map.
- **From CurseForge**: [There and Back Again Forever](https://www.curseforge.com/wow/addons/there-and-back-again-forever),
  in the CurseForge app with **WoW Forever** picked. If the app updates it, the desktop map fills its
  places to explore (and your pins, if they're on) back in by itself within half a minute; `/reload`
  afterwards.
- **By hand**: `ThereAndBackAgainForever-<version>.zip` from
  [Releases](https://github.com/MotorWoW/ThereAndBackAgainForever/releases/latest), extracted into
  `World of Warcraft/_forever_/Interface/AddOns`.

At character select, open **AddOns** and make sure it's ticked, with **OpenMap** and **TomTom**.

## What it records

The game only lets addons write to disk when you `/reload` or log out (their *SavedVariables*), so
that's when the map updates. For each character the addon saves:

- what you've explored, by OpenMap's own rules (so the map and OpenMap agree),
- where every zone sits on the map of Azeroth (once, so the map can place things),
- where you are, your level and class, which flight paths you know (open a flight master's map once),
  where your hearthstone is bound and when it's ready, and your mount's speed (while you ride),
- your route, and which stop you're on.

It sends nothing anywhere: the desktop map reads the file the game writes.

## Following a route

On the map, plan a route and press **Copy for the game**. In game, type **`/there`**, press
**Ctrl+V** and click **Follow route**. TomTom's arrow points at the first waypoint; see [[Routes]]
for how it moves on.

## Commands

| | |
|---|---|
| `/there` | the addon's window: paste a route (its other tab has the options) |
| `/there options` | the options |
| `/there minimap` | hide or show the minimap button |
| `/there next` / `back` | skip a stop / go back one |
| `/there status` | what's next, and your Explorer count |
| `/there stop` | drop the route |
| `/there save` | record now (then `/reload` to write it out) |
| `/there live on` / `off` / `size 4` | [[Live position]]'s strip (off by default) |
| `/there pins on` / `off` | the map's [[Pins]] as TomTom waypoints (off by default) |

The **minimap button** opens the same window (right-click: the options); drag it round the minimap's edge.

## Options

`/there` → **Options**, or the game's **Options → AddOns → There and Back Again Forever**:

- **Use TomTom's arrow** (or the game's own map pin, without TomTom),
- **Tell me each stop in chat**,
- **Minimap button**,
- **Live position**, and the size of its squares,
- **Desktop pins**.

Live position and desktop pins are grey areas with Blizzard: the first time you turn either on, a
box explains why and asks you to tick *I understand and accept the risk*. It remembers that for your
account. Both also have to be turned on on the desktop map (its Map tab); the addon says so when you
turn them on. See the [[FAQ]].
