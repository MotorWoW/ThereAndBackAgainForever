--------------------------------------------------------------------------------
-- There and Back Again Forever: the game's half of the desktop map.
--
-- 1. Records, for the desktop map, where every zone sits on Azeroth's map and what this
--    character has explored. The game writes it to SavedVariables/ThereAndBackAgainForever.lua when you
--    /reload or log out; the desktop map picks it up from there.
-- 2. Follows a route planned on the desktop map: paste it into /there and it sets TomTom's
--    arrow on each stop in turn, moving on by itself as each area is explored. A route over the
--    ground has turn points ("via ...") that lead the arrow round what's in the way, and flights and
--    boats to take ("Fly: ...", "Boat: ...").
-- 3. Notes which flight paths this character has (when a flight master's map is open), so the
--    desktop map plans only with flights you can take; where your hearthstone takes you and when
--    it's ready, and how fast your mount is, so it can time routes and use the hearthstone.
-- 4. Live position, only if you turn it on (in /there's options, after a disclaimer): a strip of
--    coloured squares at the screen's top-left that the desktop map reads off the screen, so its arrow
--    follows you. Reading the screen from outside the game is a grey area with Blizzard: off by
--    default, on at your own risk.
-- 5. Desktop pins, only if you turn it on (the same way): the pins you made on the desktop map, as
--    TomTom waypoints. The desktop map writes them into this addon's folder (Pins.lua), which is a
--    grey area too.
--
-- What counts as explored follows OpenMap's own rules (Map/Explore.lua, MIT): the game's
-- explored textures, the same piece in a zone's other art, or the ground where its pin is.
-- Nothing here reads anything the game doesn't hand to every addon.
--------------------------------------------------------------------------------

local ADDON, ns = ...

local WORLD = 947
local CONTINENTS = { [0] = 1415, [1] = 1414 }   -- instance -> continent map (Eastern Kingdoms, Kalimdor)
local NEAR = 8                                  -- px a piece may sit from its place in a zone's other art
local WINDOW = 12                               -- TomTom waypoints shown at a time: this stop and the next ones
local ARRIVE = 12                               -- yards: a stop that isn't an area is reached this close
local VIA_REACH = 40                            -- ... a turn point (it only shows the way)
local FLY_REACH = 20                            -- ... a flight master (or once you're in the air)
local BOAT_REACH = 25                           -- ... a dock
local HEARTH_REACH = 60                         -- ... where the hearthstone takes you
local HEARTHSTONE = 6948                        -- the item
local HEARTH_SPELL = 8690                       -- ... and its spell
local LOOKAHEAD = 12                            -- stops past the current one checked for being reached
local ACCENT = "e6b85c"

local DB, CHAR, charKey
local R = { uids = {} }
ns.R = R

local function Print(fmt, ...)
	local msg = select("#", ...) > 0 and fmt:format(...) or tostring(fmt)
	DEFAULT_CHAT_FRAME:AddMessage("|cff" .. ACCENT .. "TABAF|r: " .. msg)
end

-- the options (account-wide, in TabafDB.options): what's on unless you turn it off
local DEFAULTS = { chat = true, tomtom = true }
local function Opt(key)
	local o = DB and DB.options
	if o and o[key] ~= nil then return o[key] end
	return DEFAULTS[key]
end
local function SetOpt(key, value)
	DB.options = type(DB.options) == "table" and DB.options or {}
	DB.options[key] = value
end
-- a stop's news in chat (route done, and anything you asked for, always shows)
local function Say(...) if Opt("chat") then Print(...) end end

--------------------------------------------------------------------------------
-- secret-safe reads (WoW Forever hands some values back as secrets in combat / instances)
--------------------------------------------------------------------------------

local function Secret(v) return issecretvalue ~= nil and issecretvalue(v) or false end
local function Plain(v) if Secret(v) then return nil end return v end
local function Num(v)
	v = Plain(v)
	if type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge then return v end
end
local function Pack(...) return { n = select("#", ...), ... } end
local function Call(fn, ...)
	if type(fn) ~= "function" then return end
	local r = Pack(pcall(fn, ...))
	if not r[1] then return end
	return unpack(r, 2, r.n)
end
local function XY(vec)
	if Secret(vec) or type(vec) ~= "table" then return end
	local x, y
	if vec.GetXY then
		local ok, gx, gy = pcall(vec.GetXY, vec)
		if ok then x, y = gx, gy end
	else
		x, y = vec.x, vec.y
	end
	return Num(x), Num(y)
end
local function Vec(x, y)
	if CreateVector2D then return CreateVector2D(x, y) end
	return { x = x, y = y }
end

--------------------------------------------------------------------------------
-- where the zones sit (for the desktop map's stitched world)
--------------------------------------------------------------------------------

local function ArtSize(mapID)
	local layers = Call(C_Map.GetMapArtLayers, mapID)
	local l = type(layers) == "table" and layers[1]
	if type(l) == "table" then return Num(l.layerWidth), Num(l.layerHeight) end
end

function ns.Geometry()
	local maps = {}
	local function Add(id, info)
		local l, r, t, b
		if id == WORLD then
			l, r, t, b = 0, 1, 0, 1
		else
			l, r, t, b = Call(C_Map.GetMapRectOnMap, id, WORLD)
		end
		l, r, t, b = Num(l), Num(r), Num(t), Num(b)
		if not (l and r and t and b) or r <= l or b <= t then return end
		local w, h = ArtSize(id)
		local lo, hi = Call(C_Map.GetMapLevels, id)
		lo, hi = Num(lo), Num(hi)
		maps[id] = {
			n = type(info) == "table" and Plain(info.name) or nil,
			t = type(info) == "table" and Num(info.mapType) or nil,
			p = type(info) == "table" and Num(info.parentMapID) or nil,
			r = { l, r, t, b },
			a = (w and h) and { w, h } or nil,
			lv = (lo and hi and lo > 0 and hi >= lo) and { lo, hi } or nil,   -- (its level range, where the game gives one)
		}
	end
	Add(WORLD, Call(C_Map.GetMapInfo, WORLD))
	for _, info in ipairs(Call(C_Map.GetMapChildrenInfo, WORLD, nil, true) or {}) do
		local id, t = Num(info.mapID), Num(info.mapType)
		if id and (t == 2 or t == 3) then Add(id, info) end   -- continents and zones (cities are zones)
	end
	for id in pairs(ns.targets or {}) do
		if not maps[id] then Add(id, Call(C_Map.GetMapInfo, id)) end
	end
	local conts = {}
	for cont, mapID in pairs(CONTINENTS) do
		local _, p0 = Call(C_Map.GetWorldPosFromMapPos, mapID, Vec(0, 0))
		local _, p1 = Call(C_Map.GetWorldPosFromMapPos, mapID, Vec(1, 1))
		local x0, y0 = XY(p0)
		local x1, y1 = XY(p1)
		if x0 and y0 and x1 and y1 then conts[cont] = { map = mapID, c = { x0, y0, x1, y1 } } end
	end
	local ww, wh = ArtSize(WORLD)
	local version, _, _, iface = GetBuildInfo()
	DB.geometry = {
		time = time(), version = version, interface = iface,
		world = { w = ww or 1002, h = wh or 668 },
		maps = maps, continents = conts,
	}
	return maps
end

--------------------------------------------------------------------------------
-- what's explored (OpenMap's rules)
--------------------------------------------------------------------------------

-- the game's explored pieces of a zone: their keys ("w:h:x:y") and corners
local function ExploredList(mapID)
	local keys, at = {}, {}
	local list = Call(C_MapExplorationInfo.GetExploredMapTextures, mapID)
	if type(list) ~= "table" then return keys, at end
	for _, info in ipairs(list) do
		local w, h = Num(info.textureWidth), Num(info.textureHeight)
		local x, y = Num(info.offsetX), Num(info.offsetY)
		if w and h and x and y then
			keys[#keys + 1] = ("%d:%d:%d:%d"):format(w, h, x, y)
			at[#at + 1] = { x, y }
		end
	end
	return keys, at
end

local function GroundExplored(mapID, x, y, areas)
	if not (areas and #areas > 0 and x and y) then return false end
	local got = Call(C_MapExplorationInfo.GetExploredAreaIDsAtPosition, mapID, Vec(x, y))
	if type(got) ~= "table" then return false end
	for _, a in ipairs(got) do
		a = Plain(a)
		for _, own in ipairs(areas) do
			if a == own then return true end
		end
	end
	return false
end

-- a place to explore ({ key, x, y, areas }) is explored when the game lists its piece, or one at its
-- place in the zone's other art, or says its own ground is explored where its pin is
local function PieceExplored(mapID, piece, set, at)
	local key = piece[1]
	if set[key] then return true end
	local _, _, px, py = strsplit(":", key)
	px, py = tonumber(px), tonumber(py)
	if px and py then
		for _, p in ipairs(at) do
			if math.abs(p[1] - px) <= NEAR and math.abs(p[2] - py) <= NEAR then return true end
		end
	end
	return GroundExplored(mapID, piece[2], piece[3], piece[4])
end

local function ZoneState(mapID)
	local keys, at = ExploredList(mapID)
	local set = {}
	for _, k in ipairs(keys) do set[k] = true end
	return keys, set, at
end

function ns.Snapshot()
	if not CHAR then return end
	local zones = {}
	for id, m in pairs(DB.geometry and DB.geometry.maps or {}) do
		if m.t == 3 then zones[id] = true end
	end
	for id in pairs(ns.targets or {}) do zones[id] = true end
	local explored, done = {}, {}
	for mapID in pairs(zones) do
		local keys, set, at = ZoneState(mapID)
		if #keys > 0 then explored[mapID] = table.concat(keys, ";") end
		local pieces = ns.targets and ns.targets[mapID]
		if pieces then
			local got = {}
			for _, p in ipairs(pieces) do
				if PieceExplored(mapID, p, set, at) then got[#got + 1] = p[1] end
			end
			done[mapID] = table.concat(got, ";")
		end
	end
	CHAR.explored = explored
	if ns.targets and next(ns.targets) then
		CHAR.done, CHAR.targets = done, ns.openmapVersion or "?"
	else
		CHAR.done, CHAR.targets = nil, nil
	end
	local m = Num(Call(C_Map.GetBestMapForUnit, "player"))
	if m then
		local x, y = XY(Call(C_Map.GetPlayerMapPosition, m, "player"))
		if x and y then CHAR.pos = { m = m, x = x, y = y, f = Num(Call(GetPlayerFacing)) } end
	end
	pcall(ns.Hearth)
	CHAR.level = Num(UnitLevel("player"))
	CHAR.class = select(2, UnitClass("player"))
	CHAR.faction = UnitFactionGroup("player")
	CHAR.time = time()
end

-- this character's progress over every zone (for /there status)
local function Progress()
	local done, all = 0, 0
	for mapID, pieces in pairs(ns.targets or {}) do
		local _, set, at = ZoneState(mapID)
		for _, p in ipairs(pieces) do
			all = all + 1
			if PieceExplored(mapID, p, set, at) then done = done + 1 end
		end
	end
	return done, all
end

--------------------------------------------------------------------------------
-- the hearthstone and the mount (for the desktop map's route times)
--------------------------------------------------------------------------------

local function Here()
	local m = Num(Call(C_Map.GetBestMapForUnit, "player"))
	if not m then return end
	local x, y = XY(Call(C_Map.GetPlayerMapPosition, m, "player"))
	if x and y then return { m = m, x = x, y = y } end
end

local function ItemCooldown(id)
	local fn = C_Container and C_Container.GetItemCooldown or GetItemCooldown
	return Call(fn, id)
end

-- where it takes you (the inn's name; the spot itself once you've bound or used it with this
-- addon on), whether you have one, and when it's ready (epoch seconds) and its cooldown
function ns.Hearth(boundHere)
	if not CHAR then return end
	local h = type(CHAR.hearth) == "table" and CHAR.hearth or {}
	local name = Plain(Call(GetBindLocation))
	if type(name) == "string" and name ~= "" then
		if h.name and h.name ~= name then h.pos = nil end      -- (bound somewhere else)
		h.name = name
	end
	if boundHere then h.pos = Here() or h.pos end      -- (still on a loading screen: keep what we had)
	local count = Num(Call(GetItemCount, HEARTHSTONE))
	if count then h.have = count > 0 end
	local start, dur = ItemCooldown(HEARTHSTONE)
	start, dur = Num(start), Num(dur)
	local now = Num(Call(GetTime))
	if start and dur and now then
		if start > 0 and dur > 1.5 then
			h.ready = math.floor(time() + start + dur - now + 0.5)
			if dur >= 60 then h.cd = math.floor(dur + 0.5) end
		else
			h.ready = time()
		end
	end
	CHAR.hearth = h
end

-- your mount's ground speed (yards a second), noted while you ride: the same reading twice running
local lastRide
local function NoteSpeed()
	if not CHAR or not IsMounted or Plain(Call(IsMounted)) ~= true or Plain(Call(UnitOnTaxi, "player")) == true then
		lastRide = nil
		return
	end
	local _, run = Call(GetUnitSpeed, "player")
	run = Num(run)
	if not run or run <= 7.5 or run > 40 then return end
	run = math.floor(run * 10 + 0.5) / 10
	if lastRide == run then
		local sp = type(CHAR.speed) == "table" and CHAR.speed or {}
		sp.mount, sp.at = run, time()
		CHAR.speed = sp
	end
	lastRide = run
end
ns.NoteSpeed = NoteSpeed

--------------------------------------------------------------------------------
-- following a route (TomTom's arrow, or the game's own waypoint without TomTom)
--------------------------------------------------------------------------------

local function TomTomHere()
	return type(TomTom) == "table" and type(TomTom.AddWaypoint) == "function" and TomTom or nil
end
-- TomTom for routes, unless you'd rather have the game's own map pin
local function TT()
	return Opt("tomtom") and TomTomHere() or nil
end

local function MapName(m)
	local info = Call(C_Map.GetMapInfo, m)
	return type(info) == "table" and Plain(info.name) or ("map " .. tostring(m))
end

local function Label(s)
	return s.t or ("%s %.1f, %.1f"):format(MapName(s.m), s.x * 100, s.y * 100)
end

local function YardsTo(s)
	local x, y = XY(Call(C_Map.GetPlayerMapPosition, s.m, "player"))
	if not x then return end
	local w, h = Call(C_Map.GetMapWorldSize, s.m)
	w, h = Num(w), Num(h)
	if not (w and h) then return end
	local dx, dy = (x - s.x) * w, (y - s.y) * h
	return math.sqrt(dx * dx + dy * dy)
end

-- what a stop is, from its title: "via ..." a turn point, "Fly: ..." a flight master, "Boat: ..." /
-- "Zeppelin: ..." a dock, "Hearth: ..." where the hearthstone takes you; anything else a stop of the
-- route itself
local function KindOf(t)
	if type(t) ~= "string" then return nil end
	if t:match("^[Vv]ia ") then return "v" end
	if t:match("^Fly: ") then return "f" end
	if t:match("^Boat: ") or t:match("^Zeppelin: ") or t:match("^Ship: ") then return "b" end
	if t:match("^Hearth: ") then return "h" end
end

local function Remaining(route)
	local n = 0
	for _, s in ipairs(route.stops) do if not s.d and s.w ~= "v" then n = n + 1 end end
	return n
end

function R.ClearMarks()
	local tt = TomTomHere()
	for i, uid in pairs(R.uids) do
		if tt then pcall(tt.RemoveWaypoint, tt, uid) end
		R.uids[i] = nil
	end
	if R.blizzard and C_Map.ClearUserWaypoint then pcall(C_Map.ClearUserWaypoint) end
	R.blizzard = false
end

local function Blizzard(s)
	if not (C_Map.SetUserWaypoint and UiMapPoint and UiMapPoint.CreateFromCoordinates) then return end
	if C_Map.CanSetUserWaypointOnMap and not Call(C_Map.CanSetUserWaypointOnMap, s.m) then return end
	local pt = Call(UiMapPoint.CreateFromCoordinates, s.m, s.x, s.y)
	if not pt then return end
	if pcall(C_Map.SetUserWaypoint, pt) then
		R.blizzard = true
		if C_SuperTrack and C_SuperTrack.SetSuperTrackedUserWaypoint then pcall(C_SuperTrack.SetSuperTrackedUserWaypoint, true) end
	end
end

-- the waypoints for the stops in view (this one and the next few), the arrow on this one
function R.Mark()
	local route = CHAR and CHAR.route
	if not route then R.ClearMarks() return end
	local tt = TT()
	local want, shown = {}, 0
	for i = route.cur or 1, #route.stops do
		local s = route.stops[i]
		if not s.d then
			want[i] = true
			shown = shown + 1
			if shown >= WINDOW then break end
		end
	end
	for i, uid in pairs(R.uids) do
		if not want[i] then
			if tt then pcall(tt.RemoveWaypoint, tt, uid) end
			R.uids[i] = nil
		end
	end
	local cur = route.stops[route.cur]
	if not tt then
		if cur then Blizzard(cur) end
		return
	end
	local fresh = {}
	for i in pairs(want) do
		if not R.uids[i] then
			fresh[i] = true
			local s = route.stops[i]
			local ok, uid = pcall(tt.AddWaypoint, tt, s.m, s.x, s.y, {
				title = Label(s), persistent = false, minimap = true, world = true,
				crazy = (i == route.cur), from = "There and Back Again Forever", silent = true,
			})
			if ok and uid then R.uids[i] = uid end
		end
	end
	local uid = R.uids[route.cur]
	if uid and cur and not fresh[route.cur] then
		local arrival = 15
		local ok = pcall(tt.SetCrazyArrow, tt, uid, arrival, Label(cur))
		if not ok then
			pcall(tt.RemoveWaypoint, tt, uid)
			local ok2, again = pcall(tt.AddWaypoint, tt, cur.m, cur.x, cur.y, { title = Label(cur), persistent = false,
				minimap = true, world = true, crazy = true, from = "There and Back Again Forever", silent = true })
			R.uids[route.cur] = ok2 and again or nil
		end
	end
end

function R.Advance(quiet)
	local route = CHAR and CHAR.route
	if not route then return end
	route.cur = nil
	for i, s in ipairs(route.stops) do
		if not s.d then route.cur = i break end
	end
	if not route.cur then
		Print("Route done: every stop reached. Nice work, explorer!")
		if SOUNDKIT and SOUNDKIT.UI_QUEST_ROLLING_FORWARD_01 then pcall(PlaySound, SOUNDKIT.UI_QUEST_ROLLING_FORWARD_01) end
		CHAR.route = nil
		R.ClearMarks()
		return
	end
	R.Mark()
	if not quiet then
		local s = route.stops[route.cur]
		if s.w == "v" then return end
		if s.w == "h" then
			Say("Next: use your hearthstone (|cffffd100%s|r)", (Label(s):gsub("^Hearth: ", "")))
		elseif s.w == "f" then
			Say("Next: take the flight, |cffffd100%s|r", (Label(s):gsub("^Fly: ", "")))
		elseif s.w == "b" then
			Say("Next: |cffffd100%s|r (go to the dock and wait for it)", Label(s))
		else
			Say("Next: |cffffd100%s|r  (%d to go)", Label(s), Remaining(route))
		end
	end
end

local function OnTaxi() return Plain(Call(UnitOnTaxi, "player")) == true end

-- moves on when this stop (or a later one) is explored or reached; reaching a stop ticks off the turn
-- points, flights and boats before it (you went another way, or past them)
function R.Check()
	local route = CHAR and CHAR.route
	if not route or not route.stops then return end
	local here = Num(Call(C_Map.GetBestMapForUnit, "player"))
	local cur = route.cur or 1
	local cache, changed, last = {}, false, nil
	for i, s in ipairs(route.stops) do
		if not s.d and (i == cur or s.m == here or (i > cur and i <= cur + LOOKAHEAD)) then
			local reached = false
			if s.k then
				local c = cache[s.m]
				if not c then
					local _, set, at = ZoneState(s.m)
					c = { set, at }
					cache[s.m] = c
				end
				reached = PieceExplored(s.m, { s.k, s.x, s.y, s.a }, c[1], c[2])
				if reached then Say("Explored |cffffd100%s|r.", Label(s)) end
			elseif s.w == "f" and i == cur and OnTaxi() then
				reached = true
			else
				local yards = YardsTo(s)
				local reach = s.w == "v" and VIA_REACH or s.w == "f" and FLY_REACH or s.w == "b" and BOAT_REACH
					or s.w == "h" and HEARTH_REACH or ARRIVE
				reached = yards ~= nil and yards <= reach
				if reached and not s.w then Say("Reached |cffffd100%s|r.", Label(s)) end
			end
			if reached then
				s.d = true
				changed = true
				last = math.max(last or 0, i)
			end
		end
	end
	if last then
		for i = 1, last - 1 do
			local s = route.stops[i]
			if not s.d and s.w then s.d = true end
		end
	end
	if changed then R.Advance() end
end

local pending = false
local function CheckSoon()
	if pending then return end
	pending = true
	C_Timer.After(0.6, function() pending = false R.Check() end)
end

--------------------------------------------------------------------------------
-- the flight paths this character has (read when a flight master's map is open)
--------------------------------------------------------------------------------

function ns.KnownFlights()
	if not CHAR then return end
	local known = type(CHAR.flights) == "table" and CHAR.flights or {}
	local before = 0
	for _ in pairs(known) do before = before + 1 end
	local got = 0
	if C_TaxiMap and C_TaxiMap.GetAllTaxiNodes then
		local maps, seen = {}, {}
		for _, m in ipairs({ Num(Call(GetTaxiMapID)), 1415, 1414 }) do
			if m and not seen[m] then seen[m] = true maps[#maps + 1] = m end
		end
		for _, m in ipairs(maps) do
			local nodes = Call(C_TaxiMap.GetAllTaxiNodes, m)
			for _, n in ipairs(type(nodes) == "table" and nodes or {}) do
				local id, st = Num(n.nodeID), Num(n.state)
				-- (Enum.FlightPathState: 0 where you are, 1 one you can fly to, 2 one you don't have)
				if id and (st == 0 or st == 1) then
					known[id] = true
					got = got + 1
				end
			end
		end
	end
	if got == 0 and NumTaxiNodes and TaxiNodeName then
		-- (the older calls give names: OpenMap's names for each node; one name can be two nodes, a faction's each)
		local ids = {}
		for id, name in pairs(ns.flightNames or {}) do
			ids[name] = ids[name] or {}
			table.insert(ids[name], id)
		end
		for i = 1, Num(Call(NumTaxiNodes)) or 0 do
			local t = Plain(Call(TaxiNodeGetType, i))
			if t == "CURRENT" or t == "REACHABLE" then
				for _, id in ipairs(ids[Plain(Call(TaxiNodeName, i)) or ""] or {}) do
					known[id] = true
					got = got + 1
				end
			end
		end
	end
	CHAR.flights = known
	local after = 0
	for _ in pairs(known) do after = after + 1 end
	if after > before and before > 0 then
		Print("Noted %d new flight path%s for route planning.", after - before, after - before == 1 and "" or "s")
	elseif after > 0 and before == 0 then
		Print("Noted your %d flight paths for route planning (|cffffd100/reload|r to send them to the desktop map).", after)
	end
	return got
end

--------------------------------------------------------------------------------
-- reading a pasted route: one stop a line, as TomTom's /way takes them
--   /way #1429 41.95 65.73 Goldshire      (a map ID)
--   /way Elwynn Forest 41.95 65.73 Goldshire
--   41.95 65.73 Goldshire                  (the zone you're in)
--------------------------------------------------------------------------------

local function FindMap(name)
	name = name:lower():gsub("^%s+", ""):gsub("%s+$", "")
	for id, m in pairs(DB.geometry and DB.geometry.maps or {}) do
		if type(m.n) == "string" and m.n:lower() == name then return id end
	end
	for id in pairs(ns.targets or {}) do
		if MapName(id):lower() == name then return id end
	end
end

local function Attach(s)
	for _, p in ipairs(ns.targets and ns.targets[s.m] or {}) do
		if math.abs(p[2] - s.x) < 0.0025 and math.abs(p[3] - s.y) < 0.0025 then
			s.k, s.a = p[1], p[4]
			return
		end
	end
end

function ns.ParseLine(line)
	line = line:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("^%s+", ""):gsub("%s+$", "")
	if line == "" or line:sub(1, 1) == "#" and not line:match("^#%d") or line:sub(1, 2) == "--" then return end
	line = line:gsub("^/[%a]*way%s+", "")
	local m, rest
	local id, r = line:match("^#(%d+)%s+(.*)$")
	if id then
		m, rest = tonumber(id), r
	else
		local zone, rr = line:match("^(.-)%s*([%d%.]+[,%s]+[%d%.]+.*)$")
		if zone and zone ~= "" then m, rest = FindMap(zone), rr end
		if not m and zone == "" then m, rest = Num(Call(C_Map.GetBestMapForUnit, "player")), rr end
	end
	if not (m and rest) then return nil, line end
	local x, y, desc = rest:match("^([%d%.]+)[,%s]+([%d%.]+)%s*(.*)$")
	x, y = tonumber(x), tonumber(y)
	if not (x and y) or x > 100 or y > 100 then return nil, line end
	local s = { m = m, x = x / 100, y = y / 100, t = (desc and desc ~= "") and desc or nil }
	s.w = KindOf(s.t)
	if not s.w then Attach(s) end
	return s
end

function ns.Follow(text)
	local stops, bad = {}, {}
	for line in (text or ""):gmatch("[^\r\n]+") do
		local s, err = ns.ParseLine(line)
		if s then stops[#stops + 1] = s elseif err then bad[#bad + 1] = err end
	end
	if #stops == 0 then
		Print("Nothing to follow: paste the route the desktop map copied (lines like |cffffd100/way #1429 41.95 65.73 Goldshire|r).")
		return false
	end
	R.ClearMarks()
	CHAR.route = { stops = stops, cur = 1, time = time() }
	-- (any stop already explored is ticked off at once)
	local cache = {}
	for _, s in ipairs(stops) do
		if s.k then
			local c = cache[s.m]
			if not c then
				local _, set, at = ZoneState(s.m)
				c = { set, at }
				cache[s.m] = c
			end
			if PieceExplored(s.m, { s.k, s.x, s.y, s.a }, c[1], c[2]) then s.d = true end
		end
	end
	local areas, vias, rides = 0, 0, 0
	for _, s in ipairs(stops) do
		if s.k then areas = areas + 1 end
		if s.w == "v" then vias = vias + 1 elseif s.w then rides = rides + 1 end
	end
	local function n(k, one, many) return ("%d %s"):format(k, k == 1 and one or many) end
	Print("Following a route of %s (%d to explore%s%s)%s.", n(#stops - vias - rides, "stop", "stops"), areas,
		vias > 0 and (", " .. n(vias, "turn point", "turn points")) or "",
		rides > 0 and (", " .. n(rides, "flight or boat", "flights and boats")) or "",
		TT() and "" or "; no TomTom: using the game's map pin")
	if #bad > 0 then Print("Skipped %d line(s) I couldn't read, e.g. %q", #bad, bad[1]) end
	R.Advance()
	return true
end

--------------------------------------------------------------------------------
-- live position (off unless you turn it on: /there live on)
--
-- A strip of coloured squares at the screen's top-left, each square a whole number of screen
-- pixels: 4 marker squares (magenta, magenta, cyan, yellow), then 24 squares of 3 bits each (red,
-- green, blue: on or off), most significant first: format (2 bits, 1), a counter (4), the map ID
-- (16), x and y on that map (16 each, 0..65535), facing (8, a turn = 256), a CRC-8 of those 62 bits
-- (polynomial 7), then 2 bits of padding. The desktop map's tabaf/live.py reads it back.
--------------------------------------------------------------------------------

local LIVE = { cell = 3, every = 0.2, seq = 0, acc = 0 }
local LIVE_BOTH = "Now tick |cffffd100Live position|r on the desktop map too (its Map tab): it has to be on in both places."
local LIVE_MARK = { { 1, 0, 1 }, { 1, 0, 1 }, { 0, 1, 1 }, { 1, 1, 0 } }
local LIVE_CELLS = #LIVE_MARK + 24

local function PushBits(out, v, n)
	for i = n - 1, 0, -1 do
		out[#out + 1] = math.floor(v / 2 ^ i) % 2
	end
end

local function Crc8(bits)
	local crc = 0
	for _, b in ipairs(bits) do
		local top = math.floor(crc / 128) % 2
		crc = (crc * 2) % 256
		if top ~= b then
			local low = crc % 8          -- (crc xor 7, without the bit library)
			crc = crc - low + (7 - low)
		end
	end
	return crc
end

-- the strip's squares: { r, g, b } (0 or 1 each), left to right
function ns.LiveCells(map, x, y, facing, seq)
	local bits = {}
	local function clamp(v) return math.max(0, math.min(1, v or 0)) end
	PushBits(bits, 1, 2)
	PushBits(bits, (seq or 0) % 16, 4)
	PushBits(bits, (map or 0) % 65536, 16)
	PushBits(bits, math.floor(clamp(x) * 65535 + 0.5), 16)
	PushBits(bits, math.floor(clamp(y) * 65535 + 0.5), 16)
	PushBits(bits, math.floor((facing or 0) / (2 * math.pi) * 256 + 0.5) % 256, 8)
	PushBits(bits, Crc8(bits), 8)
	while #bits < 72 do bits[#bits + 1] = 0 end
	local cells = {}
	for _, m in ipairs(LIVE_MARK) do cells[#cells + 1] = m end
	for i = 1, #bits, 3 do cells[#cells + 1] = { bits[i], bits[i + 1], bits[i + 2] } end
	return cells
end

-- where you are: map, x, y, facing (map 0 where the game won't say: in an instance, in combat there)
local function LiveNow()
	local m = Num(Call(C_Map.GetBestMapForUnit, "player"))
	if not m then return 0, 0, 0, 0 end
	local x, y = XY(Call(C_Map.GetPlayerMapPosition, m, "player"))
	if not (x and y) then return 0, 0, 0, 0 end
	return m, x, y, Num(Call(GetPlayerFacing)) or 0
end

local function LiveTick(self, elapsed)
	LIVE.acc = LIVE.acc + (elapsed or 0)
	if LIVE.acc < LIVE.every then return end
	LIVE.acc = 0
	LIVE.seq = (LIVE.seq + 1) % 16
	local m, x, y, f = LiveNow()
	local cells = ns.LiveCells(m, x, y, f, LIVE.seq)
	for i, t in ipairs(self.tex) do
		local c = cells[i]
		t:SetColorTexture(c[1], c[2], c[3], 1)
	end
end

-- size and place the strip so each square is LIVE.cell screen pixels, at the very top-left
local function LiveLayout()
	local f = LIVE.frame
	if not f then return end
	local _, ph = Call(GetPhysicalScreenSize)
	ph = Num(ph) or 1080
	local c = LIVE.cell * 768 / ph          -- (768 interface units to the screen's height, at scale 1)
	f:SetScale(1)
	f:ClearAllPoints()
	f:SetPoint("TOPLEFT", WorldFrame, "TOPLEFT", 0, 0)
	f:SetSize(LIVE_CELLS * c, c)
	for i, t in ipairs(f.tex) do
		t:ClearAllPoints()
		t:SetPoint("TOPLEFT", f, "TOPLEFT", (i - 1) * c, 0)
		t:SetSize(c, c)
	end
end

function ns.Live(on)
	DB.live = type(DB.live) == "table" and DB.live or {}
	if on ~= nil then DB.live.on = on and true or nil end
	LIVE.cell = math.max(2, math.min(8, math.floor(tonumber(DB.live.cell) or 3)))
	if not DB.live.on then
		if LIVE.frame then
			LIVE.frame:SetScript("OnUpdate", nil)
			LIVE.frame:Hide()
		end
		return
	end
	if not LIVE.frame then
		-- (no parent: it stays up with the interface hidden, Alt+Z)
		local f = CreateFrame("Frame", nil, nil)
		f:SetFrameStrata("TOOLTIP")
		f.tex = {}
		for i = 1, LIVE_CELLS do
			local t = f:CreateTexture(nil, "OVERLAY")
			t:SetColorTexture(0, 0, 0, 1)
			f.tex[i] = t
		end
		LIVE.frame = f
	end
	LiveLayout()
	LIVE.frame:SetScript("OnUpdate", LiveTick)
	LIVE.frame:Show()
end

local function LiveCommand(arg)
	local word, n = arg:match("^(%S*)%s*(%S*)")
	if word == "on" then
		ns.Consent("live", function()
			ns.Live(true)
			Print("Live position |cff60ff60on|r: the coloured strip at the top-left of your screen tells the desktop map where you are. %s  /there live off  turns it off.", LIVE_BOTH)
			if R.frame and R.frame.refresh then R.frame.refresh() end
		end)
	elseif word == "off" then
		ns.Live(false)
		Print("Live position off.")
	elseif word == "size" and tonumber(n) then
		DB.live = type(DB.live) == "table" and DB.live or {}
		DB.live.cell = math.max(2, math.min(8, math.floor(tonumber(n))))
		ns.Live()
		Print("Live strip squares: %d screen pixels.", DB.live.cell)
	else
		local on = DB.live and DB.live.on
		Print("Live position is %s.  /there live on | off | size 2-8 (screen pixels a square, now %d)", on and "|cff60ff60on|r" or "off", LIVE.cell)
	end
end

--------------------------------------------------------------------------------
-- the window (/there): follow a route (paste it here), and the options
--------------------------------------------------------------------------------

local function Make(kind, parent, template)
	if template then
		local ok, f = pcall(CreateFrame, kind, nil, parent, template)
		if ok then return f end
	end
	return CreateFrame(kind, nil, parent)
end

local function Dialog(f)
	if f.SetBackdrop then
		f:SetBackdrop({
			bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background-Dark",
			edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Gold-Border",
			tile = true, tileSize = 32, edgeSize = 24,
			insets = { left = 6, right = 6, top = 6, bottom = 6 },
		})
	end
end

local function Note(parent, x, y, width, font)
	local t = parent:CreateFontString(nil, "OVERLAY", font or "GameFontHighlightSmall")
	t:SetPoint("TOPLEFT", x, y)
	t:SetWidth(width)
	t:SetJustifyH("LEFT")
	if t.SetWordWrap then t:SetWordWrap(true) end
	return t
end

local function Heading(parent, x, y, text)
	local t = parent:CreateFontString(nil, "OVERLAY", "GameFontNormal")
	t:SetPoint("TOPLEFT", x, y)
	t:SetText(text)
	return t
end

-- a tick box with its label; onClick(on) when you click it
local function Check(parent, x, y, label, onClick)
	local b = Make("CheckButton", parent, "UICheckButtonTemplate")
	b:SetSize(26, 26)
	b:SetPoint("TOPLEFT", x, y)
	local t = parent:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
	t:SetPoint("LEFT", b, "RIGHT", 2, 1)
	t:SetText(label)
	b.label = t
	b:SetScript("OnClick", function(self) onClick(self:GetChecked() and true or false) end)
	return b
end

local function Button(parent, w, text, onClick)
	local b = Make("Button", parent, "UIPanelButtonTemplate")
	b:SetSize(w, 24)
	b:SetText(text)
	b:SetScript("OnClick", onClick)
	return b
end

--------------------------------------------------------------------------------
-- the disclaimer: live position and desktop pins are grey areas, so each asks once (per account)
-- for a tick in "I understand and accept the risk" before it turns on
--------------------------------------------------------------------------------

local CONSENT = {
	live = {
		title = "Live position: on at your own risk",
		text = "Live position makes this addon draw a small strip of coloured squares at the top-left of your "
			.. "screen. The desktop map reads that strip off your screen, so its arrow can follow you.\n\n"
			.. "Blizzard's license agreement forbids programs it hasn't approved that gather information from "
			.. "the game. Reading pixels off the screen doesn't touch the game itself, and other addons do the "
			.. "same, but Blizzard has never said it's allowed. It's a grey area: if Blizzard decides it's "
			.. "against the rules, your account could be at risk.\n\n"
			.. "It stays off unless you turn it on, and you can turn it off at any time. It has to be on in two "
			.. "places: here, and on the desktop map (tick \"Live position\" in its Map tab).",
	},
	pins = {
		title = "Desktop pins: on at your own risk",
		text = "Desktop pins shows the pins you made on the desktop map here, as TomTom waypoints. To get them "
			.. "here, the desktop map writes them into this addon's folder, and the addon loads them when you "
			.. "log in or /reload.\n\n"
			.. "The TSM and Raider.IO apps update their addons the same way, and nothing reads or controls the "
			.. "game, but Blizzard has never said this is allowed. It's a grey area: if Blizzard decides it's "
			.. "against the rules, your account could be at risk.\n\n"
			.. "It stays off unless you turn it on, and you can turn it off at any time.",
	},
}

function ns.Consented(kind)
	return type(DB.consent) == "table" and DB.consent[kind] ~= nil
end

-- runs onAccept now if you've accepted this before, else once you tick the box and press Turn on;
-- onCancel if you close the box without accepting
function ns.Consent(kind, onAccept, onCancel)
	if ns.Consented(kind) then onAccept() return end
	local d = R.consent
	if not d then
		d = Make("Frame", UIParent, "BackdropTemplate")
		d:SetSize(470, 400)
		d:SetPoint("CENTER", 0, 80)
		d:SetFrameStrata("FULLSCREEN_DIALOG")
		d:EnableMouse(true)
		d:SetClampedToScreen(true)
		Dialog(d)
		d.title = d:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
		d.title:SetPoint("TOP", 0, -18)
		d.body = Note(d, 26, -50, 418, "GameFontHighlight")
		d.check = Check(d, 22, -250, "I understand and accept the risk", function(on) d.ok:SetEnabled(on) end)
		d.check:ClearAllPoints()
		d.check:SetPoint("TOPLEFT", d.body, "BOTTOMLEFT", -4, -14)       -- (under the text, however long)
		d.ok = Button(d, 120, "Turn on", function()
			if not d.check:GetChecked() then return end
			DB.consent = type(DB.consent) == "table" and DB.consent or {}
			DB.consent[d.kind] = time()
			local fn = d.onAccept
			d.onAccept, d.onCancel = nil, nil
			d:Hide()
			if fn then fn() end
		end)
		d.ok:SetPoint("BOTTOMRIGHT", -20, 18)
		d.cancel = Button(d, 90, CANCEL or "Cancel", function() d:Hide() end)
		d.cancel:SetPoint("RIGHT", d.ok, "LEFT", -6, 0)
		d:SetScript("OnHide", function()
			local fn = d.onCancel
			d.onAccept, d.onCancel = nil, nil
			if fn then fn() end
		end)
		tinsert(UISpecialFrames, "TabafConsent")
		_G.TabafConsent = d
		R.consent = d
	end
	local c = CONSENT[kind]
	d.kind, d.onAccept, d.onCancel = kind, onAccept, onCancel
	d.title:SetText(c.title)
	d.body:SetText(c.text)
	-- (the box sits under the text, however long it wraps)
	local h = Num(d.body:GetStringHeight()) or 190
	d.check:ClearAllPoints()
	d.check:SetPoint("TOPLEFT", 22, -(50 + h + 14))
	d:SetHeight(50 + h + 14 + 26 + 62)
	d.check:SetChecked(false)
	d.ok:SetEnabled(false)
	d:Show()
end

--------------------------------------------------------------------------------
-- desktop pins (off unless you turn it on): the pins from the desktop map's Pins.lua, as TomTom
-- waypoints
--------------------------------------------------------------------------------

local PINS = { uids = {} }

local function PinCount()
	local n = 0
	for _, p in ipairs(type(ns.pins) == "table" and ns.pins or {}) do
		if type(p) == "table" and Num(p.m) and Num(p.x) and Num(p.y) then n = n + 1 end
	end
	return n
end

function ns.ShowPins()
	local tt = TomTomHere()
	for i, uid in ipairs(PINS.uids) do
		if tt then pcall(tt.RemoveWaypoint, tt, uid) end
		PINS.uids[i] = nil
	end
	if not (DB.pins and DB.pins.on) or not tt then return 0 end
	for _, p in ipairs(type(ns.pins) == "table" and ns.pins or {}) do
		local m, x, y = type(p) == "table" and Num(p.m), type(p) == "table" and Num(p.x), type(p) == "table" and Num(p.y)
		if m and x and y then
			local ok, uid = pcall(tt.AddWaypoint, tt, m, x, y, {
				title = type(p.t) == "string" and p.t ~= "" and p.t or "Pin", persistent = false,
				minimap = true, world = true, crazy = false, from = "There and Back Again Forever", silent = true,
			})
			if ok and uid then PINS.uids[#PINS.uids + 1] = uid end
		end
	end
	return #PINS.uids
end

function ns.Pins(on)
	DB.pins = type(DB.pins) == "table" and DB.pins or {}
	if on ~= nil then DB.pins.on = on and true or nil end
	return ns.ShowPins()
end

local function PinsText()
	if not TomTomHere() then return "|cffff9050Needs TomTom.|r" end
	local n = PinCount()
	if n == 0 then
		return "No pins from the desktop map yet: turn on \"Pins in game\" there (Map tab), then /reload."
	end
	local on = DB.pins and DB.pins.on
	return ("%d pin%s from the desktop map%s."):format(n, n == 1 and "" or "s", on and ", shown" or "")
end

--------------------------------------------------------------------------------
-- the window
--------------------------------------------------------------------------------

local function RoutePane(f, pane)
	local hint = Note(pane, 4, -2, 430, "GameFontHighlightSmall")
	hint:SetText("On the desktop map press \"Copy for the game\", then Ctrl+V here.")

	local box = Make("Frame", pane, "BackdropTemplate")
	box:SetPoint("TOPLEFT", 0, -22)
	box:SetPoint("BOTTOMRIGHT", 0, 36)
	if box.SetBackdrop then
		box:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
		box:SetBackdropColor(0, 0, 0, 0.5)
		box:SetBackdropBorderColor(0.55, 0.42, 0.2, 0.8)
	end
	local sf = Make("ScrollFrame", box, "UIPanelScrollFrameTemplate")
	sf:SetPoint("TOPLEFT", 6, -6)
	sf:SetPoint("BOTTOMRIGHT", -26, 6)
	local eb = CreateFrame("EditBox", nil, sf)
	eb:SetMultiLine(true)
	eb:SetMaxLetters(0)
	eb:SetAutoFocus(false)
	eb:SetFontObject(ChatFontNormal)
	eb:SetWidth(400)
	eb:SetHeight(200)
	eb:SetScript("OnEscapePressed", function() f:Hide() end)
	eb:SetScript("OnTextChanged", function(self)
		local n = 0
		for _ in self:GetText():gmatch("[^\r\n]+") do n = n + 1 end
		f.count:SetText(n > 0 and (n .. " lines") or "")
	end)
	sf:SetScrollChild(eb)
	sf:EnableMouseWheel(true)
	sf:SetScript("OnMouseWheel", function(self, d)
		self:SetVerticalScroll(math.max(0, math.min(self:GetVerticalScrollRange(), self:GetVerticalScroll() - d * 40)))
	end)
	box:EnableMouse(true)
	box:SetScript("OnMouseDown", function() eb:SetFocus() end)
	f.edit = eb

	local count = pane:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
	count:SetPoint("BOTTOMLEFT", 4, 8)
	f.count = count

	local go = Button(pane, 130, "Follow route", function()
		if ns.Follow(eb:GetText()) then f:Hide() end
	end)
	go:SetPoint("BOTTOMRIGHT", 0, 0)
	local cancel = Button(pane, 90, CANCEL or "Cancel", function() f:Hide() end)
	cancel:SetPoint("RIGHT", go, "LEFT", -6, 0)
	pane:SetScript("OnShow", function() eb:SetText("") eb:SetFocus() end)
end

local function OptionsPane(f, pane)
	local o = {}
	Heading(pane, 4, -2, "Following a route")
	o.tomtom = Check(pane, 0, -20, "Use TomTom's arrow (when TomTom is installed)", function(on)
		R.ClearMarks()
		SetOpt("tomtom", on)
		R.Mark()
	end)
	o.chat = Check(pane, 0, -44, "Tell me each stop in chat", function(on) SetOpt("chat", on) end)
	o.minimap = Check(pane, 250, -44, "Minimap button", function(on) ns.ShowMinimapButton(on) end)
	o.minimap:SetChecked(not Opt("minimapHide"))

	Heading(pane, 4, -80, "Live position")
	o.live = Check(pane, 0, -98, "Live position (a grey area: on at your own risk)", function(on)
		if on then
			o.live:SetChecked(false)
			ns.Consent("live", function()
				ns.Live(true)
				Print("Live position |cff60ff60on|r. %s", LIVE_BOTH)
				f.refresh()
			end, f.refresh)
		else
			ns.Live(false)
			Print("Live position off.")
			f.refresh()
		end
	end)
	o.liveBoth = Note(pane, 30, -122, 400)
	o.liveBoth:SetText("|cffffd100Tick \"Live position\" on the desktop map too (its Map tab): it has to be on in both places.|r")
	local sizeLabel = pane:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	sizeLabel:SetPoint("TOPLEFT", 30, -156)
	o.sizeLabel = sizeLabel
	local function Size(d)
		DB.live = type(DB.live) == "table" and DB.live or {}
		DB.live.cell = math.max(2, math.min(8, (tonumber(DB.live.cell) or 3) + d))
		ns.Live()
		f.refresh()
	end
	local minus = Button(pane, 26, "-", function() Size(-1) end)
	minus:SetPoint("TOPLEFT", 250, -150)
	local plus = Button(pane, 26, "+", function() Size(1) end)
	plus:SetPoint("LEFT", minus, "RIGHT", 4, 0)
	o.liveNote = Note(pane, 30, -176, 400)
	o.liveNote:SetText("Bigger squares help if the desktop map can't find the strip.")

	Heading(pane, 4, -200, "Desktop pins")
	o.pins = Check(pane, 0, -218, "Show the desktop map's pins (a grey area too)", function(on)
		if on then
			o.pins:SetChecked(false)
			ns.Consent("pins", function()
				local n = ns.Pins(true)
				Print("Desktop pins |cff60ff60on|r: %d shown as TomTom waypoints.", n)
				f.refresh()
			end, f.refresh)
		else
			ns.Pins(false)
			Print("Desktop pins off.")
			f.refresh()
		end
	end)
	o.pinsNote = Note(pane, 30, -246, 400)

	local close = Button(pane, 90, CLOSE or "Close", function() f:Hide() end)
	close:SetPoint("BOTTOMRIGHT", 0, 0)
	f.opts = o
	pane:SetScript("OnShow", function() f.refresh() end)
end

function ns.Window()
	if R.frame then return R.frame end
	local f = Make("Frame", UIParent, "BackdropTemplate")
	f:SetSize(480, 400)
	f:SetPoint("CENTER")
	f:SetFrameStrata("DIALOG")
	f:EnableMouse(true)
	f:SetMovable(true)
	f:RegisterForDrag("LeftButton")
	f:SetScript("OnDragStart", f.StartMoving)
	f:SetScript("OnDragStop", f.StopMovingOrSizing)
	f:SetClampedToScreen(true)
	Dialog(f)
	tinsert(UISpecialFrames, "TabafWindow")
	_G.TabafWindow = f

	local title = f:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
	title:SetPoint("TOP", 0, -16)
	title:SetText("There and Back Again Forever")

	f.panes, f.tabs = {}, {}
	local function Pane(key, label, x)
		local pane = CreateFrame("Frame", nil, f)
		pane:SetPoint("TOPLEFT", 22, -78)
		pane:SetPoint("BOTTOMRIGHT", -22, 18)
		pane:Hide()
		f.panes[key] = pane
		local tab = Button(f, 130, label, function() ns.Open(key) end)
		tab:SetPoint("TOPLEFT", x, -42)
		f.tabs[key] = tab
		return pane
	end
	RoutePane(f, Pane("route", "Follow a route", 22))
	OptionsPane(f, Pane("options", "Options", 156))

	function f.refresh()
		local o = f.opts
		o.tomtom:SetChecked(Opt("tomtom") and true or false)
		o.chat:SetChecked(Opt("chat") and true or false)
		o.live:SetChecked(DB.live and DB.live.on and true or false)
		o.sizeLabel:SetText(("Strip squares: %d screen pixels"):format(LIVE.cell))
		o.pins:SetChecked(DB.pins and DB.pins.on and true or false)
		o.pinsNote:SetText(PinsText())
	end
	f:Hide()
	R.frame = f
	return f
end

-- opens the window on a tab: "route" (paste a route) or "options"
-- ---------------------------------------------------------------- the minimap button
-- On the minimap's edge, like other addons': click for the route window, right-click for the options,
-- drag it round the edge. Hidden with the options' checkbox or /there minimap.
function ns.MinimapButton()
	if ns.mmb or not Minimap or not CreateFrame then return end
	local b = CreateFrame("Button", "TabafMinimapButton", Minimap)
	b:SetSize(31, 31)
	b:SetFrameStrata("MEDIUM")
	b:SetFrameLevel(8)
	b:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	b:RegisterForDrag("LeftButton")
	b:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")
	local icon = b:CreateTexture(nil, "BACKGROUND")
	icon:SetSize(20, 20)
	icon:SetPoint("TOPLEFT", 7, -5)
	icon:SetTexture("Interface\\AddOns\\ThereAndBackAgainForever\\icon")
	local border = b:CreateTexture(nil, "OVERLAY")
	border:SetSize(53, 53)
	border:SetPoint("TOPLEFT")
	border:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
	local atan2 = math.atan2 or math.atan
	local function place()
		local a = math.rad(Opt("minimapAngle") or 200)
		b:ClearAllPoints()
		b:SetPoint("CENTER", Minimap, "CENTER", math.cos(a) * 80, math.sin(a) * 80)
	end
	b:SetScript("OnDragStart", function(self)
		self:SetScript("OnUpdate", function()
			local mx, my = Minimap:GetCenter()
			local px, py = GetCursorPosition()
			local sc = Minimap:GetEffectiveScale()
			if mx and px then
				SetOpt("minimapAngle", math.deg(atan2(py / sc - my, px / sc - mx)))
				place()
			end
		end)
	end)
	b:SetScript("OnDragStop", function(self) self:SetScript("OnUpdate", nil) end)
	b:SetScript("OnClick", function(_, button) ns.Open(button == "RightButton" and "options" or "route") end)
	b:SetScript("OnEnter", function(self)
		if not GameTooltip then return end
		GameTooltip:SetOwner(self, "ANCHOR_LEFT")
		GameTooltip:AddLine("There and Back Again Forever")
		GameTooltip:AddLine("Click: paste or follow a route", 1, 1, 1)
		GameTooltip:AddLine("Right-click: options", 1, 1, 1)
		GameTooltip:AddLine("Drag: move it round the minimap", 0.7, 0.7, 0.7)
		GameTooltip:Show()
	end)
	b:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
	place()
	ns.mmb = b
	b:SetShown(not Opt("minimapHide"))
end

function ns.ShowMinimapButton(on)
	SetOpt("minimapHide", not on)
	if ns.mmb then ns.mmb:SetShown(on) end
	local f = ns.Window and ns.Window()
	local o = f and f.opts
	if o and o.minimap then o.minimap:SetChecked(on) end
end

-- (newer clients' addon list on the minimap: the .toc's AddonCompartmentFunc)
function ThereAndBackAgainForever_OnCompartmentClick(_, button)
	ns.Open(button == "RightButton" and "options" or "route")
end

function ns.Open(tab)
	local f = ns.Window()
	tab = f.panes[tab] and tab or "route"
	for key, pane in pairs(f.panes) do
		if key == tab then pane:Show() else pane:Hide() end
		if f.tabs[key].LockHighlight then
			if key == tab then f.tabs[key]:LockHighlight() else f.tabs[key]:UnlockHighlight() end
		end
	end
	f.tab = tab
	f:Show()
	return f
end

-- in the game's own settings (Options > AddOns): a page that opens the window's options
local function RegisterSettings()
	local panel = CreateFrame("Frame")
	panel.name = "There and Back Again Forever"
	local t = panel:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
	t:SetPoint("TOPLEFT", 16, -16)
	t:SetText("There and Back Again Forever")
	local d = Note(panel, 16, -46, 560, "GameFontHighlight")
	d:SetText("The options are in the addon's own window: type /there in chat, or press the button.")
	local b = Button(panel, 170, "Open the options", function()
		if SettingsPanel and SettingsPanel.Close then pcall(SettingsPanel.Close, SettingsPanel, true)
		elseif InterfaceOptionsFrame and HideUIPanel then pcall(HideUIPanel, InterfaceOptionsFrame) end
		ns.Open("options")
	end)
	b:SetPoint("TOPLEFT", 16, -76)
	if Settings and Settings.RegisterCanvasLayoutCategory and Settings.RegisterAddOnCategory then
		local cat = Settings.RegisterCanvasLayoutCategory(panel, panel.name)
		Settings.RegisterAddOnCategory(cat)
	elseif InterfaceOptions_AddCategory then
		InterfaceOptions_AddCategory(panel)
	end
end
ns.RegisterSettings = RegisterSettings

--------------------------------------------------------------------------------
-- slash commands
--------------------------------------------------------------------------------

local function Status()
	local route = CHAR and CHAR.route
	if route and route.cur then
		Print("Route: |cffffd100%s|r next, %d of %d stops to go.", Label(route.stops[route.cur]), Remaining(route), #route.stops)
	else
		Print("No route. Plan one on the desktop map, press \"Copy for the game\", then |cffffd100/there|r here.")
	end
	if ns.targets and next(ns.targets) then
		local done, all = Progress()
		Print("Explorer: %d of %d places explored.", done, all)
	end
end

SLASH_TABAF_THERE1 = "/there"
SlashCmdList.TABAF_THERE = function(msg)
	local cmd, rest = (msg or ""):lower():match("^%s*(%S*)%s*(.-)%s*$")
	local route = CHAR and CHAR.route
	if cmd == "" or cmd == "paste" or cmd == "route" then
		ns.Open("route")
	elseif cmd == "options" or cmd == "option" or cmd == "o" or cmd == "settings" or cmd == "config" then
		ns.Open("options")
	elseif cmd == "next" or cmd == "skip" then
		if route and route.cur then
			route.stops[route.cur].d = true
			R.Advance()
		else Status() end
	elseif cmd == "back" or cmd == "prev" then
		if route then
			local cur = route.cur or (#route.stops + 1)
			for i = cur - 1, 1, -1 do
				if route.stops[i].d then route.stops[i].d = nil break end
			end
			R.Advance()
		end
	elseif cmd == "stop" or cmd == "clear" then
		R.ClearMarks()
		if CHAR then CHAR.route = nil end
		Print("Route cleared.")
	elseif cmd == "status" then
		Status()
	elseif cmd == "live" then
		LiveCommand(rest or "")
	elseif cmd == "minimap" then
		ns.ShowMinimapButton(Opt("minimapHide") and true or false)
		Print("The minimap button is %s.", Opt("minimapHide") and "hidden (/there minimap shows it)" or "shown")
	elseif cmd == "pins" then
		if rest == "on" then
			ns.Consent("pins", function()
				Print("Desktop pins |cff60ff60on|r: %d shown as TomTom waypoints.", ns.Pins(true))
				if R.frame and R.frame.refresh then R.frame.refresh() end
			end)
		elseif rest == "off" then
			ns.Pins(false)
			Print("Desktop pins off.")
		else
			Print("Desktop pins are %s. %s  /there pins on | off", DB.pins and DB.pins.on and "|cff60ff60on|r" or "off", PinsText())
		end
	elseif cmd == "save" or cmd == "sync" then
		ns.Geometry()
		ns.Snapshot()
		Print("Recorded. |cffffd100/reload|r to write it out for the desktop map.")
	else
		Print("/there: paste a route  ·  options  ·  next / back: skip or go back a stop  ·  status  ·  stop  ·  save  ·  live on / off  ·  pins on / off")
	end
end

--------------------------------------------------------------------------------
-- events
--------------------------------------------------------------------------------

local frame = CreateFrame("Frame")
local events = {}

function events.ADDON_LOADED(name)
	if name ~= ADDON then return end
	TabafDB = type(TabafDB) == "table" and TabafDB or {}
	DB = TabafDB
	DB.version = 1
	DB.chars = DB.chars or {}
	pcall(RegisterSettings)
end

function events.PLAYER_LOGIN()
	ns.MinimapButton()
	local name, realm = UnitName("player"), GetRealmName()
	charKey = ("%s - %s"):format(name or "?", realm or "?")
	DB.chars[charKey] = DB.chars[charKey] or {}
	CHAR = DB.chars[charKey]
	CHAR.name, CHAR.realm = name, realm
	C_Timer.After(3, function()
		ns.Geometry()
		ns.Snapshot()
		if DB.pins and DB.pins.on then ns.ShowPins() end
		local route = CHAR.route
		if route and route.stops then
			R.Advance(true)
			if CHAR.route and CHAR.route.cur then
				Print("Still on your route: |cffffd100%s|r next (%d to go). /there status", Label(CHAR.route.stops[CHAR.route.cur]), Remaining(CHAR.route))
			end
		end
	end)
	C_Timer.NewTicker(2, function()
		if CHAR and CHAR.route then R.Check() end
		pcall(NoteSpeed)
	end)
	-- (live position and desktop pins stay off until their disclaimer is accepted: live position
	-- could be on from before there was one)
	for _, kind in ipairs({ "live", "pins" }) do
		local t = DB[kind]
		if type(t) == "table" and t.on and not ns.Consented(kind) then
			t.on = nil
			Print("%s is off until you accept its disclaimer: |cffffd100/there options|r.", kind == "live" and "Live position" or "Desktop pins")
		end
	end
	if DB.live and DB.live.on then ns.Live() end
end

function events.DISPLAY_SIZE_CHANGED()
	if LIVE.frame and LIVE.frame:IsShown() then LiveLayout() end
end
events.UI_SCALE_CHANGED = events.DISPLAY_SIZE_CHANGED

function events.PLAYER_LOGOUT()
	if not CHAR then return end
	if not (DB.geometry and DB.geometry.maps and next(DB.geometry.maps)) then pcall(ns.Geometry) end
	pcall(ns.Snapshot)
end

function events.TAXIMAP_OPENED()
	C_Timer.After(0.2, function() pcall(ns.KnownFlights) end)
end

function events.HEARTHSTONE_BOUND()
	-- (bound at an innkeeper: this is the spot it takes you to)
	C_Timer.After(0.5, function() pcall(ns.Hearth, true) end)
end

function events.UNIT_SPELLCAST_SUCCEEDED(unit, _, spellID)
	if unit ~= "player" or Plain(spellID) ~= HEARTH_SPELL then return end
	-- (a hearthstone stop is done; where you land is where it takes you)
	local route = CHAR and CHAR.route
	local cur = route and route.cur and route.stops[route.cur]
	if cur and cur.w == "h" then
		cur.d = true
		R.Advance()
	end
	C_Timer.After(6, function() pcall(ns.Hearth, true) end)
end

function events.PLAYER_CONTROL_LOST()
	-- (taking off: a flight stop is done)
	if CHAR and CHAR.route then C_Timer.After(1, R.Check) end
end

events.MAP_EXPLORATION_UPDATED = CheckSoon
events.ZONE_CHANGED = CheckSoon
events.ZONE_CHANGED_INDOORS = CheckSoon
events.ZONE_CHANGED_NEW_AREA = CheckSoon

frame:SetScript("OnEvent", function(_, event, ...) events[event](...) end)
for event in pairs(events) do frame:RegisterEvent(event) end
