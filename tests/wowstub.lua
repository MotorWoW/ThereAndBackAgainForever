-- A small stand-in for the parts of the WoW API ThereAndBackAgainForever uses, to run it outside the game.
-- The test (test_addon.py) sets W.maps / W.explored / W.player etc. and fires events.

W = { log = {}, timers = {}, tomtom = {}, uid = 0, explored = {}, groundExplored = {}, maps = {}, world = {} }

unpack = unpack or table.unpack
tinsert = table.insert
UISpecialFrames = {}
SlashCmdList = {}
CANCEL = "Cancel"
ChatFontNormal = {}
SOUNDKIT = { UI_QUEST_ROLLING_FORWARD_01 = 1 }
function PlaySound() end
function time() return W.now or 1700000000 end
function strsplit(sep, s)
	local out = {}
	for part in (s .. sep):gmatch("(.-)" .. sep:gsub("%p", "%%%0")) do out[#out + 1] = part end
	return unpack(out)
end
function GetBuildInfo() return "1.60.1", "70245", "Nov 1 2026", 16001 end
function UnitName() return W.name or "Tester" end
function GetRealmName() return W.realm or "Forever" end
function UnitLevel() return 42 end
function UnitClass() return "Hunter", "HUNTER" end
function UnitFactionGroup() return "Alliance" end
function GetPlayerFacing() return 1.5 end

DEFAULT_CHAT_FRAME = { AddMessage = function(_, msg) W.log[#W.log + 1] = msg end }

local function frameMethods(f)
	setmetatable(f, { __index = function(t, k)
		return function(self, ...)
			if k == "SetScript" then local ev, fn = ...; rawset(self, "_" .. ev, fn) return end
			if k == "RegisterEvent" then rawset(self, "_events", rawget(self, "_events") or {}); self._events[...] = true return end
			if k == "Show" then rawset(self, "shown", true); local s = rawget(self, "_OnShow"); if s then s(self) end return end
			if k == "Hide" then
				local was = rawget(self, "shown")
				rawset(self, "shown", false)
				local h = rawget(self, "_OnHide")
				if was and h then h(self) end
				return
			end
			if k == "SetChecked" then rawset(self, "checked", (...) and true or false) return end
			if k == "GetChecked" then return rawget(self, "checked") or false end
			if k == "SetEnabled" then rawset(self, "enabled", (...) and true or false) return end
			if k == "IsEnabled" then return rawget(self, "enabled") ~= false end
			if k == "GetStringHeight" then return 150 end
			if k == "GetText" then return rawget(self, "text") or "" end
			if k == "SetText" then rawset(self, "text", ...); local s = rawget(self, "_OnTextChanged"); if s then s(self) end return end
			if k == "CreateFontString" then return frameMethods({}) end
			if k == "CreateTexture" then
				local t = frameMethods({})
				rawset(self, "_textures", rawget(self, "_textures") or {})
				table.insert(self._textures, t)
				return t
			end
			if k == "SetColorTexture" then rawset(self, "rgb", { ... }) return end
			if k == "SetSize" then rawset(self, "size", { ... }) return end
			if k == "SetPoint" then rawset(self, "point", { ... }) return end
			if k == "IsShown" then return rawget(self, "shown") end
			if k == "SetShown" then if (...) then self:Show() else self:Hide() end return end
			if k == "GetVerticalScrollRange" or k == "GetVerticalScroll" then return 0 end
			return nil
		end
	end })
	return f
end
W.frames = {}
function CreateFrame(kind, name, parent, template)
	local f = frameMethods({ kind = kind })
	W.frames[#W.frames + 1] = f
	return f
end
-- a click, as the game does it: a tick box flips first; a disabled button does nothing
function W.Click(b)
	if rawget(b, "enabled") == false then return end
	if b.kind == "CheckButton" then rawset(b, "checked", not rawget(b, "checked")) end
	local fn = rawget(b, "_OnClick")
	if fn then fn(b) end
end
UIParent = CreateFrame("Frame")
WorldFrame = CreateFrame("Frame")
function GetPhysicalScreenSize() return W.screenW or 2560, W.screenH or 1440 end

C_Timer = {
	After = function(_, fn) W.timers[#W.timers + 1] = fn end,
	NewTicker = function(_, fn) W.ticker = fn return {} end,
}
function W.RunTimers()
	for _ = 1, 10 do
		local t = W.timers
		if #t == 0 then return end
		W.timers = {}
		for _, fn in ipairs(t) do fn() end
	end
end

function CreateVector2D(x, y)
	return { x = x, y = y, GetXY = function(self) return self.x, self.y end }
end

C_Map = {}
function C_Map.GetMapInfo(id)
	local m = W.maps[id]
	return m and { mapID = id, name = m.name, mapType = m.type, parentMapID = m.parent } or nil
end
function C_Map.GetMapChildrenInfo(id, kind, all)
	local out = {}
	for mid, m in pairs(W.maps) do
		if mid ~= id then out[#out + 1] = C_Map.GetMapInfo(mid) end
	end
	return out
end
function C_Map.GetMapRectOnMap(id, top)
	local m = W.maps[id]
	if not m or not m.rect then return nil end
	return unpack(m.rect)
end
function C_Map.GetMapArtLayers(id)
	return { { layerWidth = 1002, layerHeight = 668, tileWidth = 256, tileHeight = 256 } }
end
function C_Map.GetWorldPosFromMapPos(id, pos)
	local c = W.world[id]
	if not c then return nil end
	-- map x runs along world Y, map y along world X (as the game has it)
	local wx = c[1] + pos.y * (c[3] - c[1])
	local wy = c[2] + pos.x * (c[4] - c[2])
	return 0, CreateVector2D(wx, wy)
end
function C_Map.GetBestMapForUnit() return W.player and W.player.m end
function C_Map.GetPlayerMapPosition(m, unit)
	if W.player and W.player.m == m then return CreateVector2D(W.player.x, W.player.y) end
end
function C_Map.GetMapWorldSize(m) return 3000, 2000 end
function C_Map.SetUserWaypoint(pt) W.blizzard = pt end
function C_Map.ClearUserWaypoint() W.blizzard = nil end
function C_Map.CanSetUserWaypointOnMap() return true end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { m = m, x = x, y = y } end }

C_MapExplorationInfo = {}
function C_MapExplorationInfo.GetExploredMapTextures(m)
	local out = {}
	for _, k in ipairs(W.explored[m] or {}) do
		local w, h, x, y = strsplit(":", k)
		out[#out + 1] = { textureWidth = tonumber(w), textureHeight = tonumber(h), offsetX = tonumber(x), offsetY = tonumber(y), fileDataIDs = {} }
	end
	return out
end
function C_MapExplorationInfo.GetExploredAreaIDsAtPosition(m, pos)
	return W.groundExplored[m]
end

-- TomTom, as much of it as There and Back Again Forever calls
TomTom = {}
function TomTom:AddWaypoint(m, x, y, opts)
	W.uid = W.uid + 1
	local uid = { m, x, y, title = opts.title, id = W.uid }
	W.tomtom[uid] = true
	if opts.crazy then W.arrow = uid end
	return uid
end
function TomTom:RemoveWaypoint(uid) W.tomtom[uid] = nil if W.arrow == uid then W.arrow = nil end end
function TomTom:SetCrazyArrow(uid, dist, title) W.arrow = uid end
function W.CountTomTom() local n = 0 for _ in pairs(W.tomtom) do n = n + 1 end return n end

function W.Fire(event, ...)
	for _, f in ipairs(W.frames) do
		local ev = rawget(f, "_events")
		local fn = rawget(f, "_OnEvent")
		if ev and ev[event] and fn then fn(f, event, ...) end
	end
end

-- flights: W.taxi[uiMapID] = { { nodeID, state }, ... } (C_TaxiMap), or W.legacyTaxi = { { name, type }, ... }
function UnitOnTaxi() return W.onTaxi == true end
function GetTaxiMapID() return W.taxiMap end
C_TaxiMap = {}
function C_TaxiMap.GetAllTaxiNodes(m)
	if W.legacyTaxi then return {} end
	return W.taxi and W.taxi[m] or {}
end
function NumTaxiNodes() return W.legacyTaxi and #W.legacyTaxi or 0 end
function TaxiNodeName(i) return W.legacyTaxi[i][1] end
function TaxiNodeGetType(i) return W.legacyTaxi[i][2] end

-- the hearthstone and riding: W.bind (inn name), W.hearthCD = { start, duration } (GetTime() based),
-- W.mounted, W.runSpeed
function GetTime() return W.gameTime or 1000 end
function GetBindLocation() return W.bind end
function GetItemCount(id) return W.hearthCount or 1 end
function GetItemCooldown(id)
	local c = W.hearthCD
	if c then return c[1], c[2], 1 end
	return 0, 0, 1
end
function IsMounted() return W.mounted == true end
function GetUnitSpeed() return W.mounted and (W.runSpeed or 14) or 0, W.runSpeed or 7, 0, 4.72 end

-- zone levels, as the game gives them (W.levels[mapID] = { lo, hi })
function C_Map.GetMapLevels(id)
	local l = W.levels and W.levels[id]
	if l then return l[1], l[2], l[1], l[2] end
	return 0, 0, 0, 0
end
