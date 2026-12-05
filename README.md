<p align="center"><img src="docs/images/logo-400.png" width="160" alt="There and Back Again Forever"></p>

<h1 align="center">There and Back Again Forever</h1>

<p align="center"><b>A desktop map for WoW Forever: what you've explored, what's left, and the quickest way round it.</b><br>
For Linux and Windows, on a second screen beside the game, with a small addon in game.</p>

<p align="center">
<a href="https://github.com/MotorWoW/ThereAndBackAgainForever/releases/latest">Download</a> ·
<a href="https://github.com/MotorWoW/ThereAndBackAgainForever/wiki">Wiki</a> ·
<a href="https://www.curseforge.com/wow/addons/there-and-back-again-forever">The addon on CurseForge</a> ·
<a href="CHANGELOG.md">Changelog</a>
</p>

![The map, zoomed in on Elwynn Forest: the places you haven't explored shaded, the ones left in gold](docs/images/zone.jpg)

## What it does

- **OpenMap's world map, in a window of its own.** The stitched world, the zone maps, the sea and the
  "darken unexplored" shading, read from your own copy of [OpenMap](https://github.com/openmap-world/openmap),
  with the game's own minimap blended in up close.
- **What each of your characters has explored**, and every place still left for the Explorer
  achievements, zone by zone, with a progress list sorted by what's nearest to done.
- **Routes through everything you tick**: the quickest order, traced over the real ground (round
  mountains and cliffs, over bridges, through caves), with flight paths, boats and zeppelins where
  they're quicker, your hearthstone, and your mount's real speed. Every stop gets a time.
- **Back to the game in one paste.** Copy the route, type `/there` in game and press Ctrl+V. TomTom's
  arrow then leads you round what's in the way, stop by stop, and moves on by itself as you explore.
- **Search, pins, danger by level** (each zone tinted against your level, the way the game colours
  quests), and the dungeon and raid entrances.
- **Live position** and **pins in game**, if you want them: both off by default, each behind a
  disclaimer in game (see [Is it allowed?](#is-it-allowed)).
- **No terminal after install.** The map's Setup tab sets it up, rebuilds it, checks it, and sets a
  key that shows or hides the map from anywhere. The map rebuilds itself when OpenMap updates.

| | |
|:---:|:---:|
| ![A route over the ground in Elwynn Forest](docs/images/route.jpg) | ![Danger by level](docs/images/danger.jpg) |
| **Routes** over the real ground, timed | **Danger by level**, as the game colours quests |
| ![Progress, nearest to done](docs/images/progress.jpg) | ![The Setup tab](docs/images/setup.jpg) |
| **Progress**, zone by zone | **Setup**, all in the map |

## Get it

There are two halves, and you want both:

- **The desktop map** (this repository): download it from
  [Releases](https://github.com/MotorWoW/ThereAndBackAgainForever/releases/latest).
  - **Linux:** `tabaf-<version>-linux.tar.gz`, then `./install.sh`. Made for CachyOS / Arch with
    niri; any Wayland desktop works. See [Install on Linux](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/Install-on-Linux).
  - **Windows 10 / 11 (beta):** `tabaf-<version>-windows.zip`, extract it, double-click
    `Install.cmd`. See [Install on Windows](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/Install-on-Windows).
- **The addon**, *There and Back Again Forever*: the desktop installer puts it in the game for you.
  It's also on [CurseForge](https://www.curseforge.com/wow/addons/there-and-back-again-forever), and
  as `ThereAndBackAgainForever-<version>.zip` in Releases.

In game you also need **[OpenMap](https://github.com/openmap-world/openmap)** (the map is drawn from
its files) and, for the arrow, **TomTom**.

Then start the game, make sure *There and Back Again Forever* is ticked in the AddOns list, log in
and type `/reload`. Your explored areas appear on the map, and update every time you `/reload` or
log out.

## Using it

The [wiki](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki) has it all:
[the map](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/Using-the-map),
[routes](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/Routes),
[the addon and `/there`](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/The-addon),
[the Setup tab](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/The-Setup-tab),
[live position](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/Live-position),
[pins](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/Pins) and
[when something's off](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/Troubleshooting).

## Is it allowed?

The map itself only reads files: what the addon saves when you `/reload` or log out (the game's own
SavedVariables), OpenMap's files, and the game's map and terrain files, which it never changes. It
doesn't read the game's memory, inject anything, or press keys for you. The route goes back to the
game by you pasting it.

Two optional features are **grey areas** with Blizzard, and both are **off unless you turn them on**,
in game, after a box explains the risk and you tick *I understand and accept the risk*:

- **Live position** has the addon draw a small strip of coloured squares at the corner of the screen,
  which the map reads off the screen. It doesn't touch the game, but reading the screen is what
  "pixel bots" do, and Blizzard has never said whether this counts.
- **Pins in game** has the map write your pins into the addon's folder for it to load, the way the
  TSM and Raider.IO apps update their addons. Blizzard has never said it's allowed either.

Everything else works without them. More in the [FAQ](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/FAQ).

## Building, testing, contributing

Everything runs from a checkout: see
[Building from source](https://github.com/MotorWoW/ThereAndBackAgainForever/wiki/Building-from-source)
and [tests/README.md](tests/README.md). Releases are made by pushing a tag (see [RELEASING.md](RELEASING.md)).
Bugs and ideas: [Issues](https://github.com/MotorWoW/ThereAndBackAgainForever/issues).

## Credits and license

- **[OpenMap](https://github.com/openmap-world/openmap)** by jiforever and contributors (MIT): its data
  tables, art pipeline, close-up minimap recipe, game-file reader (`app/tabaf/casc.py`, vendored), its
  way of placing buildings and its rules for what counts as explored make this possible. The map
  art is © Blizzard Entertainment, read from your installed OpenMap and game; none of it is in this
  package.
- **TomTom** by Cladhaire and contributors, for the arrow in game (the addon only talks to it).
- **Marcellus** by Brian J. Bonislawsky, Astigmatic (SIL Open Font License), for the map's lettering
  when Friz Quadrata isn't installed.
- Route planning uses **SciPy**'s graph search. The Windows map uses **Qt for Python** (PySide6).
- Details: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

There and Back Again Forever is free software under the **GNU General Public License v3.0**
([LICENSE](LICENSE)). It isn't made or endorsed by Blizzard Entertainment. World of Warcraft and WoW
Forever are trademarks of Blizzard Entertainment, Inc.
