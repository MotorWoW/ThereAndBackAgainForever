# Using the map

The map always shows OpenMap's world. Your explored areas, the places still to explore and where
you are appear after your first `/reload` in game with the addon on, and update every time you
`/reload` or log out.

That first `/reload` also tells the map where the continents sit, so it then makes the **minimap
detail** in the background: about 1,700 tiles from your game files, a minute or two. The Map tab says
when it's ready.

## On the map

- Drag to pan, scroll to zoom (to 48×, as OpenMap). Double-click zooms in.
- **Right-click** for *add a waypoint here*, *pin a note here*, *plan a route for this zone* (every
  place in it you haven't explored), *start the route here* and *copy /way for this spot*.
  Shift+click also adds a waypoint.
- The **search box** at the top-left finds zones, places to explore, flight masters, dungeons and your
  pins: Enter goes to the first, or click one.
- `F` or a middle-click finds you; `Home` shows the whole world.
- `P` folds the side panel to a slim rail (or its `›` button). The rail keeps your progress and the
  route's time in view, and its buttons open the panel at a tab.
- The bottom-left corner shows the zone and coordinates under the cursor, as TomTom writes them.
- If you have more than one character, their names sit above the Zones list: click one to see the
  map as that character.

## Zones tab

Your progress, zone by zone. Each zone is an Explorer achievement, and each continent's header
counts the zones you've finished. **Order: Nearest to done** puts the zones with the fewest places
left at the top of each continent. Tick the zones you want to clear (*All unfinished* and *In view*
help), then **Plan route** (see [[Routes]]). Click a zone's name to fly there.

![Progress, nearest to done](https://raw.githubusercontent.com/MotorWoW/ThereAndBackAgainForever/main/docs/images/progress.jpg)

## Map tab

Layers on and off: the shade over what you haven't explored, places to explore (gold), dungeon and
raid entrances, flight masters, boats and zeppelins, TomTom's waypoints, the continent and sea names,
and the minimap detail (with OpenMap's own settings for it: strength 45%, from 20× zoom, 85% at
most; for the detailed look at every zoom, set *from zoom* to 1).

- **Show where routes can go** tints the ground the planner sees: walkable green, too steep red,
  swimming blue, lava orange, bridges and floors yellow.
- **Danger by level** (off by default) tints each zone by its levels against your character's, the
  way the game colours quests: red 5+ levels above you, orange above, yellow your level, green below,
  grey far below. The other faction's towns are ringed in red and its cities shaded. Zone levels come
  from OpenMap, or from the game for zones OpenMap doesn't list.
- **Live position** and **Pins** have their own sections: see [[Live position]] and [[Pins]].

![Danger by level](https://raw.githubusercontent.com/MotorWoW/ThereAndBackAgainForever/main/docs/images/danger.jpg)

## Waypoints by hand

Your own waypoints can be typed, the way TomTom takes them: `/way Elwynn Forest 42.1 65.3 Herbs`, or
`/way #1429 42.1 65.3`.
