# Changelog

There and Back Again Forever has two halves that ship together and share one version number: the
**desktop map** (Linux and Windows) and the **in-game addon**. Newest first.

## 1.9.0 (first public release)

- **Windows 10 / 11 (beta).** The same map, in a small Qt window instead of Quickshell. `Install.cmd`
  sets everything up with no administrator rights: Python if you don't have it (it asks first), the
  map's own copy of its packages, Start menu entries, and an uninstall entry in Settings → Apps.
  Closing the window leaves the map in the tray. Live position reads the screen with Windows' own
  screen copy (set WoW to *Windowed (Fullscreen)*).
- **One key** that shows or hides the map from anywhere, the game too. Set it in the Setup tab: on
  niri it goes in a file of its own beside your config; on Windows the map holds it while it runs.
- **The overlay is gone.** The map is meant for a second screen; the over-the-game window didn't
  work well on niri and isn't needed. 1.8's over-the-game key and launcher entry just show or hide
  the map now, and installing removes the extra launcher entry.
- A **minimap button** in game: click it for the route window, right-click for the options, drag it
  round the edge. The options' *Minimap button* box or `/there minimap` hides it. (Newer clients also
  list the addon in the minimap's addon menu.)
- The addon is on **CurseForge** too. If the CurseForge app updates it, the map fills its places to
  explore (and your pins, if they're on) back in by itself.
- Licensed under the GPL-3.0. Source, releases and the wiki on GitHub.

## 1.8.0

- **No terminal after install.** A new **Setup** tab does everything a command used to: set up (and
  asks for the game's folder if it can't find it), rebuild the map, run the whole setup again,
  check the setup, make the minimap detail and read the ground again, and add the map's keys to
  niri (checked by niri first, your config backed up).
- The map **rebuilds itself when OpenMap updates**.
- An empty map shows a **Set up** button instead of a command to type.
- The installer offers grim (only live position needs it) with the other packages.
- Live position says plainly that it has to be on in two places, in game and on the map, and the
  Map tab tells you when it's on in game but not there.

## 1.7.1

- Fix: from 1.5.0 the installer put the app in `~/.local/share/there` while the map was built in
  `~/.local/share/tabaf`, so the map window said "No map yet". Installing moves it back, with your
  settings and pins.

## 1.7.0

- **Danger by level**: each zone tinted by its levels against your character's, in the game's own
  quest colours, with the other faction's towns and cities marked. Off by default; routes can steer
  round it.
- **Progress**: the areas left in each zone, towards the Explorer achievements.

## 1.6.0

- **Hearthstone in routes**: where it's bound, its cooldown, and whether waiting for it is quicker.
- **Mount speed** read from the game, so times fit how you travel.
- **Flight path collector**: routes that pick up the flight masters you haven't met.
- **Learns your pace**: with live position on, each leg you travel tunes the planner's times.

## 1.5.0

- The in-game command is **`/there`**.
- An **options window** in game (also in the game's AddOns settings), with a disclaimer you have to
  accept before live position turns on.
- **Pins**: your own notes on the map, optionally shown in game as TomTom waypoints (off by default,
  with its own disclaimer).
- **Search** for a zone, area, flight master, dungeon or pin.
- **Plan a route for this zone** from the map's right-click menu.

## 1.4.0 and 1.4.1

- Renamed from Wayfarer to **There and Back Again Forever**; an earlier install, its map data and the
  addon's saved data are carried across. New logo and launcher icon.

## Before 1.4 (as Wayfarer)

The map itself in OpenMap's style, your explored areas and the places left for the Explorer
achievements, the game's minimap up close, routes over the real ground with flight paths and boats
handed to TomTom's arrow, and live position.
