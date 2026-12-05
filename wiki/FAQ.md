# FAQ

### Is it allowed?

The map only reads files: what the addon saves when you `/reload` or log out (the game's own
SavedVariables, which any addon writes), OpenMap's files, and the game's map and terrain files, which
it never changes. It doesn't read the game's memory, inject anything, automate anything or press keys
for you. Routes go back to the game by you pasting them. The addon is an ordinary addon, with its code
open for anyone to read.

Two optional features are **grey areas**, and both are **off unless you turn them on**, in game, after
a box explains the risk and you tick *I understand and accept the risk*:

- **[[Live position]]** reads a strip of coloured squares the addon draws, off the screen. That doesn't
  touch the game, but it is the technique "pixel bots" use, and Blizzard's terms bar software it hasn't
  authorised from reading information from the game. Blizzard hasn't said whether this counts.
- **[[Pins]] in game**: the map writes your pins into the addon's folder for it to load, the way the TSM
  and Raider.IO apps update their addons. Blizzard has never said it's allowed.

Leave both off and nothing it does is unusual for an addon and a companion app. This isn't legal
advice, and Blizzard has the last word.

### Does it need the internet?

No. Everything is read from your own computer. (Installing fetches its packages; that's all.)

### Why do I need OpenMap?

The map *is* OpenMap's art and data: its stitched world, zone maps, the places that count for the
Explorer achievements and its rules for what's explored. The map reads them from your installed copy,
so it always matches the OpenMap you have, and none of Blizzard's art is shipped in this package.

### Does it work without TomTom?

Yes: the addon can point with the game's own map pin instead (`/there` → Options). TomTom's arrow is
better at it.

### Which characters does it show?

Every character you've logged in with the addon on and `/reload`ed. Their names sit above the Zones
list; click one to see the map as that character.

### What happened to the overlay?

1.8 could put the map over the game. It didn't work well on niri, and the map is meant for a screen of
its own beside the game, so 1.9 took it out. Its key and launcher entry now just show or hide the map.

### Does it work on macOS?

Not yet. The map runs on Qt, so it could; nobody has tried.

### Is my data shared?

No. It stays in the map's folder (`~/.local/share/tabaf` on Linux, `%LOCALAPPDATA%\tabaf` on Windows)
and the game's own SavedVariables.

### What does the name mean?

*There and Back Again* is Bilbo's book: a hobbit's walk across the map and home again. The logo is the
Loop Road.
