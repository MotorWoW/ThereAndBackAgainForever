# Routes

Tick zones on the Zones tab (or right-click a zone on the map, *plan a route for this zone*), add
waypoints of your own if you like, and press **Plan route**. Planning takes a few seconds: it orders
the stops by real travel time and traces every leg over the ground.

![A route over the ground in Elwynn Forest](https://raw.githubusercontent.com/MotorWoW/ThereAndBackAgainForever/main/docs/images/route.jpg)

## The Route tab

- **Start**: where you last were (your last `/reload`, or live), a spot you pick on the map, or anywhere.
- **Speed**: *My mount* uses your mount's real speed, which the addon reads while you ride (then
  `/reload`). Or pick on foot, 60% mount or 100% mount.
- **Flights**: off, only the ones this character has, or all of your faction's. (Open any flight
  master's map once with a character, then `/reload`, and the addon notes the ones it has.)
- **Follow the ground**: plan over the real terrain (on by default once the ground has been read).
  Off, routes are straight lines.
- **Boats and zeppelins**: between continents, and on one continent where they're quicker
  (Feathermoon, Rut'theran, Grom'gol and the rest).
- **Jump down safe drops**: lets a route take drops of up to about 15 yards (40 into deep water). It
  never plans a climb back up one.
- **Use my hearthstone where it's quicker** (on by default): on a leg where that's quicker, waiting for
  the cooldown only if waiting is still quicker, and at most once per cooldown. It can also take you
  to the other continent instead of a boat. The exact spot is learned when you bind at an inn, or use
  the hearthstone, with the addon on; until then it's a guess from the inn's name, and the route says
  so.
- **Keep away from danger** (off by default): routes go round zones where every monster is 5 or more
  levels above you, and round the other faction's towns and cities, where that isn't much longer. A
  zone or town where you have a stop is left alone: you chose to go there.
- **Pick up the flight paths I'm missing**: adds every flight master of your faction (and class) this
  character hasn't got as a stop of its own.
- **Times tuned to your pace**: with [[Live position]] on, the map times each leg you travel and sets
  it against the estimate. After three legs, every time on the panel follows your pace. *Reset*
  forgets it.

The panel then shows the total time and how it splits (riding, swimming, flying, boats, the
hearthstone), with each stop's time from the start. Flights and boats are listed between the stops.
Click any row to fly there; ✕ takes a stop out and plans again.

On the map the route is drawn along the ground (solid red), with flights in blue, boats in sea
green, the hearthstone dotted purple and turn points as small dots. A dashed red line is a leg that
couldn't be traced, drawn straight.

## Back to the game

**Copy for the game** copies the route as `/way` lines: the stops, and before each one its turn
points (`via …`), flight masters (`Fly: A → B`), docks (`Boat: …`) and the hearthstone
(`Hearth: Goldshire`). TomTom's own `/ttpaste` takes the same text.

In game, type **`/there`**, press **Ctrl+V** and click **Follow route**. TomTom's arrow points at the
first waypoint, and moves on by itself:

- turn points, when you come within 40 yards, or as soon as you reach anything after them,
- a flight when you take off, a dock when you reach it, the hearthstone when you cast it,
- a place to explore when it's explored, your own waypoints when you get there,
- places you explore out of order are ticked off as you go.

`/there next` skips a stop, `/there back` goes back one, `/there stop` drops the route.

## Limits

- Routes know the ground, water and buildings' floors, but not walls, fences, trees or rocks (the
  game's small objects), lifts, or monsters. Through towns a route may cut through a building.
- Times are estimates: boat waits vary, and nothing allows for fights or stopping to loot (until the
  map has learned your pace).
- Flight paths come from OpenMap's flight data; flight times use the real paths at flight speed, so
  they come out close to the game's.
- A leg that *couldn't be traced on the ground* is usually a lift (Thunder Bluff, Undercity) or a
  door. Those legs are drawn straight; add a waypoint of your own at the lift if you like.
