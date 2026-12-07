-- Tilemap 'Game Map' script.
-- This script will be called for every instance of the map during gameplay.
--
-- GenerateMap generates the playfield: a randomly shaped mountain in the middle and the stone
-- foundations of the two castles at the ends. The mountain has its widest row (the foot) at the level of the
-- bottom of the foundations and narrows from there towards the bottom and the centre of the scene (a diamond
-- shaped base), which gives the illusion of depth. There are no tiles for the ground around them: the meadow of
-- the background shows through. The layer palette index is the same as the tile
-- index in the "Terrain Tiles" sheet.

-- The environments (the look of the ground: the tile sheet, the background layers, the roads), see environments.lua.
local Environments = require('ws://lua/environments.lua')

-- Palette indices (== tile indices in the sheet, 8 tiles per row)
local Tile = {
    Earth       = {0, 1, 2},
    DeepEarth   = 3,
    Stone       = {4, 5, 5, 6}, -- the stone tiles of the castle foundations: rough, cut blocks (twice as common), cracked
    GrassCap    = {8, 9, 10},
    GrassCapL   = 11, -- grass cap with a rounded left corner
    GrassCapR   = 12, -- grass cap with a rounded right corner
    GrassSideL  = 13, -- exposed left cliff side
    GrassSideR  = 14, -- exposed right cliff side
}

-- Terrain shape parameters. Measured in tiles. The map is 64 x 48.
local kGroundRow       = 36    -- the row of the ground level, where the castles stand (sunk a little below it). There are
                               -- no tiles in the ground.
local kCastleWidth     = 16    -- flat ground reserved at both ends for the castles (the castle is 16 tiles wide)
local kMountainMargin  = 0     -- flat ground between the castle area and the end of the foothills
-- (the height of the mountain is in kMountainKinds below)
local kMinMountainHeight = 1  -- the mountain is the columns between the first and the last one that is this high (tiles)
local kSlopePower      = 1.7   -- the slopes flare out towards the foot (1 is a straight slope, more is more concave)

-- The kinds of mountain: every game has one of them, picked at random (weight: the chance in percent). 'height' is the height of the peak above the ground
-- level in tiles and 'variation' the +- random variation of it. A tile is 16 units: the peak of a 'single' mountain is about 340 units high.
--   single  the classic single peak
--   tall    a high and steep single peak: the balls have to go very high (the top of it stays under the HUDs)
--   low     a broad low hill with a flat top: flat and fast shots can go over it
--   double  two peaks of different heights with a saddle between them: a shot can go through the gap
local kMountainKinds = {
    { name = 'single', weight = 34, height = 21, variation = 4, power = kSlopePower },
    { name = 'tall',   weight = 18, height = 25, variation = 1, power = 1.5 },
    { name = 'low',    weight = 18, height = 11, variation = 3, power = 1.6 },
    { name = 'double', weight = 30, height = 21, variation = 3, power = 1.5 },
}
local kLowPlateau = 2.4   -- the low hill: how fast it rises to the flat top (the top is flat from this part of the way in)
local kDoubleSeparation = { 0.38, 0.50 } -- the double peak: the distance of each of the peaks from the middle (part of the half width), min and max
local kDoubleWidth = 0.80 -- the width of the lobe of a peak (part of the half width): the wider it is the shallower the saddle between them

local function PickMountainKind()
    local roll = util.Random(1, 100)
    for _, kind in ipairs(kMountainKinds) do
        if roll <= kind.weight then
            return kind
        end
        roll = roll - kind.weight
    end
    return kMountainKinds[1]
end
local kTaperRows       = 4     -- how many rows the base of the mountain tapers down below the foot, towards the centre
local kFoothillHeight  = 5     -- the height of the low foothills at the foot of the mountain
local kDecorSpacing    = 11    -- the average distance between the bushes and boulders along the foot, in units
local kCastleTiles     = 12    -- the width of the castle entity in tiles
local kCastleSink      = 1     -- how many tiles below the ground surface the castles are placed
local kFoundationRows  = 2     -- the rows of stone blocks under the castle
local kFoundationExtra = 1     -- how many tiles the foundation extends past the castle at the far end (away from the mountain)
local kPlatformTiles   = 2     -- how many tiles the foundation extends towards the mountain. The front cannon of the
                               -- castle stands on this platform, in front of the castle.

-- random float in range [min, max] built on the integer overload of util.Random
-- so that there's no ambiguity about which overload gets picked for a Lua number.
local function RandomFloat(min, max)
    return min + (max - min) * (util.Random(0, 10000) / 10000.0)
end

local function PickOne(list)
    return list[util.Random(1, #list)]
end

-- Build the surface profile. Returns an array indexed by column (1-based)
-- of the surface row, i.e. the row of the topmost solid tile.
local function MakeHeightMap(num_cols, peak_height, bottom_row, kind)
    local first = kCastleWidth + kMountainMargin
    local last  = num_cols - 1 - kCastleWidth - kMountainMargin
    local center = (first + last) * 0.5
    local half = (last - first) * 0.5

    -- a few random low frequency sine waves give the slopes some character
    local waves = {}
    for i=1, 3 do
        waves[i] = {
            freq  = RandomFloat(1.0, 3.0) * (i + 1) * 0.5,
            phase = RandomFloat(0.0, 6.28),
            amp   = RandomFloat(0.02, 0.07) / i
        }
    end
    -- bias the peak a bit to one side
    local skew = RandomFloat(-0.15, 0.15)
    local foothill_phase = { RandomFloat(0.0, 6.28), RandomFloat(0.0, 6.28) }
    -- the double peak: the distance of the peaks from the middle and the heights of them (one is the higher, on a random side)
    local separation = RandomFloat(kDoubleSeparation[1], kDoubleSeparation[2])
    local low_peak = RandomFloat(0.68, 0.92)
    local left_is_higher = util.Random(0, 1) == 0

    local heights = {}
    for col=0, num_cols-1 do
        local height = 0
        if col >= first and col <= last then
            local t = (col - center) / half         -- -1 .. 1
            t = t + skew * (1.0 - t * t)            -- move the peak around
            local shape = math.max(0.0, 1.0 - math.abs(t))
            local edge = shape                      -- 1 at the middle, 0 at the ends
            if kind.name == 'low' then
                shape = math.min(1.0, edge * kLowPlateau) ^ kind.power             -- a broad hill with a flat top
            elseif kind.name == 'double' then
                local a_left = left_is_higher and 1.0 or low_peak
                local a_right = left_is_higher and low_peak or 1.0
                local left = math.max(0.0, 1.0 - math.abs(t + separation) / kDoubleWidth) ^ kind.power * a_left
                local right = math.max(0.0, 1.0 - math.abs(t - separation) / kDoubleWidth) ^ kind.power * a_right
                shape = math.max(left, right) * math.min(1.0, edge / 0.2)          -- (and down to the ground at the ends)
            else
                shape = shape ^ kind.power          -- concave slopes: they flare out gently at the foot
            end
            local ripple = 0.0
            for _, w in ipairs(waves) do
                ripple = ripple + math.sin(t * w.freq * math.pi + w.phase) * w.amp
            end
            -- the ripple is faded out at the base so that the mountain meets the ground
            local h = (shape + ripple * math.min(1.0, shape * 4.0))
            height = math.floor(math.max(0.0, h) * peak_height + 0.5)
            -- low foothills at the foot: bumps (only the positive parts of two waves, so there are gaps) that
            -- are strongest on the outer part of the mountain and fade out at the very ends
            local outer = math.max(0.0, math.min(1.0, (0.45 - edge) / 0.45))
            local fade  = math.min(1.0, edge / 0.12)
            local bump  = math.max(0.0, math.sin(col * 0.9 + foothill_phase[1]) * 0.6 + math.sin(col * 0.47 + foothill_phase[2]) * 0.5)
            height = height + math.floor(bump * kFoothillHeight * outer * fade + 0.5)
        end
        heights[col] = bottom_row - height
    end
    return heights
end

-- The columns that each castle covers. The castles are centred in the flat areas
-- at the two ends of the map.
local function GetCastleZones(num_cols)
    local half = kCastleTiles // 2
    local left_center  = kCastleWidth // 2
    local right_center = num_cols - kCastleWidth // 2
    return {
        { first = left_center  - half, last = left_center  + half - 1 },
        { first = right_center - half, last = right_center + half - 1 },
    }
end

-- How many tiles below the ground level each castle is, left castle first. Both are at
-- the same level.
local gCastleSinks = { kCastleSink, kCastleSink }
local gFoot = nil -- the foot of the mountain: the first and last column and the last row of the tiles. Set when the terrain is made.

-- Returns true when the tile at the row and column is part of the stone foundation
-- of a castle. The foundation is right under the castle and a bit wider than the castle.
local function IsFoundation(zones, row, col)
    for i, zone in ipairs(zones) do
        local first_row = kGroundRow + gCastleSinks[i] -- the row right under the castle
        -- the first zone is the left castle, the mountain is on its right side.
        local first_col = zone.first - kFoundationExtra
        local last_col  = zone.last  + kPlatformTiles
        if i == 2 then
            first_col = zone.first - kPlatformTiles
            last_col  = zone.last  + kFoundationExtra
        end
        if row >= first_row and row < first_row + kFoundationRows and col >= first_col and col <= last_col then
            return true
        end
    end
    return false
end

-- Choose the tile for the cell at the given row in a column.
-- top is the surface row of the column,
-- left_edge/right_edge tell whether the cell has empty space next to it.
local function PickTile(row, top, left_edge, right_edge)
    local depth = row - top
    if depth == 0 then
        -- the surface cap
        if left_edge and not right_edge then
            return Tile.GrassCapL
        elseif right_edge and not left_edge then
            return Tile.GrassCapR
        end
        return PickOne(Tile.GrassCap)
    end

    -- exposed cliff sides get a lip of grass
    if left_edge and not right_edge then
        return Tile.GrassSideL
    elseif right_edge and not left_edge then
        return Tile.GrassSideR
    end

    -- interior
    if depth > 5 and util.Random(0, 9) < 7 then
        return Tile.DeepEarth
    end
    return PickOne(Tile.Earth)
end

local function GenerateTerrain(layer, num_rows, num_cols)
    local empty = layer.EmptyTile
    -- The foot of the mountain, its widest row, is the last row of the foundations of the castles: the mountain
    -- stands on the same level as the castles. The peak is as high above the ground level as before.
    local foot = kGroundRow + kCastleSink + kFoundationRows - 1
    local kind = PickMountainKind()
    local peak_height = kind.height + (foot - kGroundRow) + util.Random(-kind.variation, kind.variation)
    Game:DebugPrint(string.format('Mountain: %s, peak %d tiles', kind.name, peak_height))
    local surface = MakeHeightMap(num_cols, peak_height, foot, kind)

    -- roughen the slopes by nudging some of the surface tiles up or down
    for col=1, num_cols-2 do
        if surface[col] < foot and util.Random(0, 99) < 25 then
            surface[col] = surface[col] + util.Random(-1, 1)
        end
    end

    -- the foundations of the castles
    local zones = GetCastleZones(num_cols)

    -- both castles are at the same level
    gCastleSinks = { kCastleSink, kCastleSink }

    -- The mountain, with its foothills, is the columns from the first one that is at least kMinMountainHeight high to the
    -- last one.
    local first_col, last_col = nil, nil
    for col=0, num_cols-1 do
        if foot - surface[col] >= kMinMountainHeight then
            first_col = first_col or col
            last_col = col
        end
    end

    -- The mountain has its widest row, the foot, at the level of the bottom of the castle foundations. Below the foot the
    -- base tapers down gently towards the centre (a shallow V, kTaperRows deep in the middle), which gives some depth.
    -- Below it there's nothing. The decorations along the lower edge (bushes, boulders) hide the edge.
    local bottoms = {}
    if first_col ~= nil then
        local centre = (first_col + last_col) * 0.5
        local half = math.max(1.0, (last_col - first_col) * 0.5)
        for col=first_col, last_col do
            local t = math.min(1.0, math.abs(col - centre) / half)
            bottoms[col] = foot + math.floor(kTaperRows * (1.0 - t) + 0.5)
        end
    end
    local function GetRows(col)
        if first_col == nil or col < first_col or col > last_col or surface[col] >= foot then
            return nil
        end
        return surface[col], bottoms[col]
    end
    -- the cell is solid when the column has the mountain at the row
    local function HasTile(col, row)
        local top, bottom = GetRows(col)
        return top ~= nil and row >= top and row <= bottom
    end
    gFoot = { first = first_col, last = last_col, row = foot, bottoms = bottoms }

    for col=0, num_cols-1 do
        local top = GetRows(col)
        for row=0, num_rows-1 do
            local tile = empty
            if HasTile(col, row) then
                -- a cell is exposed on a side when the neighbouring column has nothing at this row.
                tile = PickTile(row, top, not HasTile(col - 1, row), not HasTile(col + 1, row))
            end
            if IsFoundation(zones, row, col) then
                tile = PickOne(Tile.Stone)
            end
            layer:SetTilePaletteIndex(row, col, tile)
        end
    end
end

-- Called to generate the map contents, before the map begins play.
function GenerateMap(map, scene)
    -- Seed the random numbers: every game has a different mountain (and wind and opponent). The engine calls this before the BeginPlay of the game script,
    -- so the seed is set here. To replay a game set the state value 'seed' (State:SetValue('seed', n)) before it starts; the seed of every game is in the log.
    local seed = math.floor(State:GetValue('seed', 0))
    if seed == 0 then
        seed = (os.time() * 1000 + math.floor(os.clock() * 1000)) % 2147483647
    end
    util.RandomSeed(seed)
    Game:DebugPrint('Random seed: ' .. seed)
    -- the environment of this game: a random one, or the one in State 'force_environment' (a name; for tests). The tile sheet of the terrain is the one of the
    -- environment (the layer has a tilemap palette: the tile indices are the same in all of the sheets); the game script sets the rest (the background, the roads).
    local name = State:GetValue('force_environment', '')
    if Environments.kEnvironments[name] == nil then
        name = Environments.Pick()
    end
    State:SetValue('environment', name)
    -- the time of the day: day or night (State 'force_time' for tests; night is one game in three). The game script shows the night (art/build_night.py).
    local time = State:GetValue('force_time', '')
    if time ~= 'day' and time ~= 'night' then
        time = (util.Random(1, 100) <= 34) and 'night' or 'day'
    end
    State:SetValue('time_of_day', time)
    State:SetValue('crumble_seq', 0.0) -- no landslides yet in this game (the game script shows a new one when this number changes)
    Game:DebugPrint('Environment: ' .. name .. ', ' .. time)
    local layer = map:GetLayer(0)
    layer:SetTilemapMaterialId(Environments.Get(name).materials.terrain)
    GenerateTerrain(layer, layer:GetHeight(), layer:GetWidth())
    Game:DebugPrint('Generated the terrain.')
end

-- Move an entity to the given position in the scene. The entities have a root
-- node (node 0) that is the parent of all the other nodes. Moving the root node
-- moves the whole entity.
local function MoveEntityTo(entity, x, y)
    entity:GetNode(0):SetTranslation(x, y)
end

-- The cannon spots of a castle are marker nodes in the castle entity.
-- Cannon entities are named <prefix>_Cannon_<n>, and each owner lists which castle
-- spot cannon n goes to. The cannons are numbered from the left on the screen, so the
-- keys 1, 2, 3 select them in the order that they appear.
-- The front spot is on the foundation platform in front of the castle on the side of the mountain.
-- The castle entity has it on the right side, so it's mirrored for the castle on the right.
local kFrontSpot = 'cannon_front'
local kCannonSpots = {
    -- the castle is on the left, the front spot is on the right of it
    Player = {'cannon_L1_left', 'cannon_L1_right', kFrontSpot},
    -- the castle is on the right, the front spot is on the left of it
    Cpu    = {kFrontSpot, 'cannon_L1_left', 'cannon_L1_right'},
}

-- Move the cannon entities of the owner to the cannon spots of the castle.
local function PlaceCannons(scene, owner, castle)
    local castle_pos = castle:GetNode(0):GetTranslation()
    for i, spot_name in ipairs(kCannonSpots[owner]) do
        local name = owner .. '_Cannon_' .. (i - 1)
        local cannon = scene:FindEntity(name)
        local spot = castle:FindNode(spot_name)
        if cannon == nil then
            Game:DebugPrint('No cannon entity: ' .. name)
        elseif spot ~= nil then
            -- the spot is a child of the castle root node, its translation is relative to the root
            local pos = spot:GetTranslation()
            local x = pos.x
            if spot_name == kFrontSpot and owner == 'Cpu' then
                x = -x
            end
            MoveEntityTo(cannon, castle_pos.x + x, castle_pos.y + pos.y)
        end
    end
end

-- Place bushes, tufts and boulders along the foot of the mountain, in front of the tiles, to hide the hard edge where the
-- tiles meet the meadow. They are 'Foot Decor' entities (a sprite that draws a tile of the terrain sheet).
local kDecorTiles = {29, 30, 31, 29, 30, 24, 25, 26} -- bushes, tufts, boulders. Some are more common than others.
local function PlaceFootDecor(map, scene)
    if gFoot == nil or gFoot.first == nil then
        return
    end
    if ClassLib:FindEntityClass('Foot Decor') == nil then
        return
    end
    local terrain_material = Environments.Get(State:GetValue('environment', Environments.kDefault)).materials.terrain
    local tile_width  = map:GetTileWidth()
    local tile_height = map:GetTileHeight()
    local x = gFoot.first * tile_width
    local last_x = (gFoot.last + 1) * tile_width
    while x < last_x do
        -- the lower edge of the mountain at this column (the columns without a mountain are skipped)
        local col = math.min(gFoot.last, math.floor(x / tile_width))
        local ground_y = ((gFoot.bottoms[col] or gFoot.row) + 1) * tile_height
        local tile = PickOne(kDecorTiles)
        local size = RandomFloat(22.0, 36.0)
        if tile >= 24 and tile <= 26 then
            size = RandomFloat(22.0, 38.0)
        end
        local decor = scene:SpawnEntity('Foot Decor', { pos = glm.vec2:new(x, ground_y + RandomFloat(-2.0, 7.0)), layer = 1 })
        local node = decor:FindNode('Decor')
        node:SetSize(size, size)
        node:SetTranslation(0.0, -size * 0.5)
        local drawable = node:GetDrawable()
        drawable:SetMaterialId(terrain_material) -- (the tile sheet of the environment; before the uniform: setting the material forgets the material parameters)
        drawable:SetUniform('kTileIndex', tile + 0.0)
        x = x + RandomFloat(kDecorSpacing * 0.5, kDecorSpacing * 1.5)
    end
end

-- Called when the map begins play.
-- Place the player castles on the flat ground at the ends of the map and the
-- cannons on the cannon spots of the castles.
-- The mountain crumbles. When a ball blasts a crater into the mountain (the ball script calls Crumble) the tiles that were above the crater are left hanging in the
-- air: they fall down, one row at a time (a step every kStepTime seconds, so the cascade rolls down like a landslide), a whole stack of tiles at a time, until they
-- rest on something. The falling tiles break: pieces and dust fly from them (EarthFx). When it is over the new surface of the mountain gets its grass (cap tiles) back.
-- When enough tiles have fallen the game script is told (the state values 'crumble_seq', 'crumble_x', 'crumble_y' and 'crumble_tiles') and it shakes the screen and shows
-- the text.
-- Only the columns that were blasted are checked (gCrumble.cols). The tiles of the foundations of the castles and the tiles from the ground level down stay where they are.
local EarthFx = require('ws://lua/earthfx.lua')
local kBaselineRow     = kGroundRow + 1   -- the rows from this row down are the ground: never blasted, never moving (the same as in the ball script)
local kIndestructible  = { [4] = true, [5] = true, [6] = true } -- the stone of the foundations
local kStepTime        = 0.075            -- seconds between the steps of the fall
local kMaxBursts       = 5                -- the most tiles that break (pieces and dust) in a step: there can be many falling tiles
local kRumbleTiles     = 9                -- the number of tiles that have to fall for the big effect (the shake, the text)
local gScene = nil
local gCrumble = { cols = {}, touched = {}, stack = {}, timer = 0.0, seq = 0, fired = false, top_row = nil }

-- Called by the ball script after a crater: the columns around it (reach tiles to both sides) are checked for tiles that hang in the air.
function Crumble(map, row, col, reach)
    local width = map:GetLayer(0):GetWidth()
    for c = math.max(0, col - reach), math.min(width - 1, col + reach) do
        gCrumble.cols[c] = true
    end
end

-- The cell of the tile (row, col) in the scene: its middle.
local function TileCenter(map, row, col)
    return (col + 0.5) * map:GetTileWidth(), (row + 0.5) * map:GetTileHeight()
end

-- When the cascade is over: the new top tile of every column that was affected gets the grass cap (the old cap fell down with its tile and is earth under the new
-- top). The foundations (stone) are left alone.
local function Recap(map)
    local layer = map:GetLayer(0)
    local empty = layer.EmptyTile
    local is_cap = function(tile) return tile >= 8 and tile <= 14 end
    for col in pairs(gCrumble.touched) do
        local top = nil
        for row = 0, kBaselineRow - 1 do
            if layer:GetTilePaletteIndex(row, col) ~= empty then
                top = row
                break
            end
        end
        if top ~= nil then
            for row = top, kBaselineRow - 1 do
                local tile = layer:GetTilePaletteIndex(row, col)
                if tile ~= empty and not kIndestructible[tile] then
                    if row == top and not is_cap(tile) then
                        local left_edge  = col > 0 and layer:GetTilePaletteIndex(row, col - 1) == empty
                        local right_edge = col < layer:GetWidth() - 1 and layer:GetTilePaletteIndex(row, col + 1) == empty
                        layer:SetTilePaletteIndex(row, col, PickTile(row, top, left_edge, right_edge))
                    elseif row ~= top and tile >= 8 and tile <= 12 then
                        layer:SetTilePaletteIndex(row, col, PickOne(Tile.Earth)) -- (a cap that is buried now)
                    end
                end
            end
        end
    end
end

-- One step of the fall: every tile that has nothing under it (in the columns that are still moving) falls down one row. The rows are checked from the bottom up so
-- that a whole stack falls together.
local function CrumbleStep(map)
    local layer = map:GetLayer(0)
    local empty = layer.EmptyTile
    local moves = {}
    for col in pairs(gCrumble.cols) do
        local moved = 0
        for row = kBaselineRow - 2, 0, -1 do
            local tile = layer:GetTilePaletteIndex(row, col)
            if tile ~= empty and not kIndestructible[tile] and layer:GetTilePaletteIndex(row + 1, col) == empty then
                layer:SetTilePaletteIndex(row + 1, col, tile)
                layer:SetTilePaletteIndex(row, col, empty)
                moved = moved + 1
                table.insert(moves, { row + 1, col })
                if gCrumble.top_row == nil or row < gCrumble.top_row then
                    gCrumble.top_row = row
                end
            end
        end
        if moved == 0 then
            gCrumble.cols[col] = nil -- (clearing a field while iterating is allowed)
        else
            gCrumble.stack[col] = math.max(gCrumble.stack[col] or 0, moved)
            gCrumble.touched[col] = true -- (the tiles of this column get their new top: only the columns where tiles fell, a fresh crater stays raw)
        end
    end
    -- some of the falling tiles break
    if gScene ~= nil then
        for i = 1, math.min(kMaxBursts, #moves) do
            local m = moves[util.Random(1, #moves)]
            local x, y = TileCenter(map, m[1], m[2])
            EarthFx.SpawnTileBurst(gScene, x, y, util.Random(0, 1) == 0)
        end
    end
    -- enough tiles have fallen for the big effect: tell the game (once for a crumble)
    if not gCrumble.fired then
        local tiles, x_sum, n = 0, 0.0, 0
        for col, count in pairs(gCrumble.stack) do
            tiles = tiles + count
            x_sum = x_sum + (col + 0.5) * map:GetTileWidth()
            n = n + 1
        end
        if tiles >= kRumbleTiles then
            gCrumble.fired = true
            gCrumble.seq = gCrumble.seq + 1
            State:SetValue('crumble_x', x_sum / n)
            State:SetValue('crumble_y', (gCrumble.top_row or 20) * map:GetTileHeight())
            State:SetValue('crumble_tiles', tiles + 0.0)
            State:SetValue('crumble_seq', gCrumble.seq + 0.0)
        end
    end
end

function BeginPlay(map, scene)
    gScene = scene
    local layer = map:GetLayer(0)
    local tile_width  = map:GetTileWidth()
    local tile_height = map:GetTileHeight()
    -- the castle origin is at the bottom centre. The ground is not changed under the
    -- castle, the castle is placed lower than the ground surface.
    local left_y  = (kGroundRow + gCastleSinks[1]) * tile_height
    local right_y = (kGroundRow + gCastleSinks[2]) * tile_height
    local castle_half = kCastleWidth * 0.5 * tile_width

    -- the castles of the sides were chosen by the game script (the castles of the other leaders are killed)
    local player = scene:FindEntity(State:GetValue('player_castle', 'Castle_Eagle'))
    local cpu    = scene:FindEntity(State:GetValue('cpu_castle', 'Castle_Bear'))
    -- the foreground roads start at the bottom edge of the castle foundations (the root of the road
    -- entity is the top centre of the road) and run to the bottom of the screen
    local foundation_height = kFoundationRows * tile_height
    -- the stairs go up the foundation in the middle of the castle, in line with the king slot (the root
    -- of the stairs entity is the top centre of the stairs, at the top of the foundation).
    local player_stairs = scene:FindEntity('Player_Stairs')
    if player_stairs ~= nil then
        MoveEntityTo(player_stairs, castle_half, left_y)
    end
    local cpu_stairs = scene:FindEntity('Cpu_Stairs')
    if cpu_stairs ~= nil then
        MoveEntityTo(cpu_stairs, layer:GetWidth() * tile_width - castle_half, right_y)
    end
    local player_road = scene:FindEntity('Player_Road')
    if player_road ~= nil then
        MoveEntityTo(player_road, castle_half, left_y + foundation_height)
    end
    local cpu_road = scene:FindEntity('Cpu_Road')
    if cpu_road ~= nil then
        MoveEntityTo(cpu_road, layer:GetWidth() * tile_width - castle_half, right_y + foundation_height)
    end
    if player ~= nil then
        MoveEntityTo(player, castle_half, left_y)
        PlaceCannons(scene, 'Player', player)
    end
    if cpu ~= nil then
        MoveEntityTo(cpu, layer:GetWidth() * tile_width - castle_half, right_y)
        PlaceCannons(scene, 'Cpu', cpu)
    end
    PlaceFootDecor(map, scene)
end

-- Called when the map ends play.
function EndPlay(map, scene)
    gScene = nil
    gCrumble = { cols = {}, touched = {}, stack = {}, timer = 0.0, seq = 0, fired = false, top_row = nil }
end

-- Called on every low frequency game tick.
-- Only called when 'Tick map script' is enabled for the tilemap.
function Tick(map, game_time, dt)
end

-- Called on every iteration of game loop.
-- Only called when 'Update map script' is enabled for the tilemap.
function Update(map, game_time, dt)
    if next(gCrumble.cols) == nil then
        return
    end
    gCrumble.timer = gCrumble.timer + dt
    if gCrumble.timer < kStepTime then
        return
    end
    gCrumble.timer = gCrumble.timer - kStepTime
    CrumbleStep(map)
    if next(gCrumble.cols) == nil then
        -- the last tile has landed
        Recap(map)
        gCrumble.touched, gCrumble.stack, gCrumble.fired, gCrumble.top_row = {}, {}, false, nil
    end
end
