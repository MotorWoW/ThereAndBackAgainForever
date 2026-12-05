# Pins

Right-click the map and choose **Pin a note here**: a rare spawn, a good herb spot, anything. Pins are
notes on the map, not route stops (for those, add a waypoint). The **Map** tab lists them: click one
to go to it, ✕ to remove it. The search box finds them too.

![Pins on the map](https://raw.githubusercontent.com/MotorWoW/ThereAndBackAgainForever/main/docs/images/pins.jpg)

## Pins in game

*Off by default, and at your own risk.* To see them in game as TomTom waypoints, turn it on in two
places:

1. **On the map**: the **Map** tab → **Pins in game (as TomTom waypoints)**. The map writes your pins
   into the addon's folder (`Pins.lua`) whenever they change.
2. **In game**: `/there` → **Options** → **Desktop pins** (or `/there pins on`), accepting its
   disclaimer the first time. Then `/reload` whenever you want the latest pins: the game only loads
   an addon's files when you log in or `/reload`.

**Writing into an addon's folder is a grey area too.** The TSM and Raider.IO apps update their addons
the same way, and nothing reads or controls the game, but Blizzard has never said it's allowed. Use it
at your own risk, or leave it off: pins on the map work either way.
