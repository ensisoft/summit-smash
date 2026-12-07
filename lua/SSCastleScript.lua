--
-- Castle script. Shared by the castle entities (the White House, St. Basil's Cathedral, the Temple of Heaven, Turku Castle and Persepolis).
--
-- The castle is made of tile nodes (named 'tile r<row> c<col>', 12 x 9 tiles of 16 units, the root of the castle is at the
-- bottom centre). Every tile has a damage level: 0 intact, 1 cracked and scorched, 2 crumbling and 3 destroyed. The cannon balls
-- call these functions with CallMethod:
--
--   FindSolidTile(castle, x, y)               the tile at the point (relative to the castle root), taking the damage into
--                                             account: returns a table {row, col} or nil if the point is not in a solid part
--   DamageCastle(castle, row, col, x, y)      a cannon ball hit the tile at the row and the column, at the point (x, y) in the scene:
--                                             damages the tile and the tiles around it and spawns the effects. When a tile collapses
--                                             all the tiles above it in the same column collapse too (nothing is left hanging in the air).
--                                             A cannon of the castle that stands on tiles that have collapsed is destroyed too: it falls with
--                                             the roof (the cannon entity is killed and the 'cannon_lost' game event is posted, see CheckCannons)
--   RepairCastle(castle)                      all the tiles are intact again
--
-- Keyboard (only in the preview mode of the editor, where the keys go to the entity script and the game doesn't get these
-- keys): 1 hit a random tile, 2 damage all the tiles by one level, 3 destroy a random tile (and everything above it),
-- 0 repair the castle.
-- This makes it possible to test the damage in the preview of the castle entity without having to shoot at it.
--
-- The tag of a tile node is '<index>;<stride>;<mask 0>;<mask 1>;<mask 2>;<r>,<g>,<b>' (see the castle generator): the tile
-- index of the intact tile, the number of tiles per damage level in the tile sheet, the collision masks (4 x 4 cells, row by
-- row, '1' for a solid cell) of the damage levels and the average colour of the tile. The tile index of the damage level L is
-- index + L * stride. The damage level of a tile node is in its kTileIndex material param, and level 3 is a hidden node.
--

local kTileSize   = 16.0
local kCastleCols = 12
local kCastleRows = 9
local kCastleLeft = -96.0  -- the left edge of the castle, relative to the root
local kCastleTop  = -144.0 -- the top edge of the castle, relative to the root

local kDestroyedLevel = 3

-- The cannons that stand on the castle: Player_Cannon_0..2 and Cpu_Cannon_0..2 (the scene instance names). The ones in the area
-- of this castle (the collision_area node) are its cannons. The cannons standing on the roof are on the tiles of the castle, the
-- front cannon stands on the stone foundation (not tiles of the castle script, it can't be destroyed) and is never checked: its
-- origin is at the level of the castle root, the origin of the roof cannons is above it.
local kCannonOwners       = { 'Player', 'Cpu' }
local kCannonsPerOwner    = 3
local kCannonHalfWidth    = 16.0 -- the width of the cannon base is 32
local kRoofCannonMinHeight = 8.0 -- a cannon this much above the root of the castle stands on the roof
-- The blast of a hit is 5 x 5 tiles around the tile that the ball hits. The damage by the distance (in tiles, the larger one of the row and the column distance)
-- from the hit tile: the tile that was hit and the 8 tiles around it are destroyed at once (level 3), the 16 tiles of the outer ring get 1 level (cracked).
local kBlastDamage    = { [0] = 3, [1] = 3, [2] = 1 }
local kBlastRadius    = 2
-- A ball that hits a cannon damages the castle under it too, with a smaller blast (3 x 3 tiles) around the tile that the cannon stood on: that tile is
-- destroyed at once, the 8 tiles around it get 1 level.
local kCannonHitDamage = { [0] = 3, [1] = 1 }
local kCannonHitRadius = 1
-- The king dies when the tiles of his area (the 6 tiles that cover him, a destroyed tile is 3 points, so 18 at the most) have taken this many damage points in
-- total, from any number of hits. The castles are built differently (the White House has its king high up in the building, so the blasts reach him
-- early; the king of St. Basil's is low and well covered), so the number is tuned by castle (by the entity class name) to make about 3 hits that land
-- kill any king (simulated with blasts that always land on his column, +- one column). The default is for a castle that isn't in the table.
local kKingKillDamage = 9
local kKingKillDamageByCastle = {
    ['White House'] = 18,
    ["St. Basil's Cathedral"] = 1,
    ['Temple of Heaven'] = 6,
    ['Turku Castle'] = 6,
    ['Persepolis'] = 6
}

-- The effects of a hit are entities that are spawned at the hit and emit their particles right away. The particle
-- colours are set after the spawn, from the colour of the tile.
local kDustEffect   = 'Hit Dust Effect'
local kDebrisEffect = 'Tile Debris Effect'
local kBlastEffect  = 'Cannon Blast Effect'
local kEffectLayer  = 1 -- in front of the map and the castles, same as the balls

local function Mix(a, b, t)
    return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
end

local function Scale(c, k)
    return { math.min(1.0, c[1] * k), math.min(1.0, c[2] * k), math.min(1.0, c[3] * k) }
end

-- Spawn an effect and emit the particles. The colours are optional, tables of {r, g, b} in 0..1.
local function SpawnEffect(scene, class_name, x, y, count, start_colour, mid_colour, end_colour)
    if ClassLib:FindEntityClass(class_name) == nil then
        Game:DebugPrint('No effect entity class: ' .. class_name)
        return
    end
    local effect = scene:SpawnEntity(class_name, { pos = glm.vec2:new(x, y), layer = kEffectLayer })
    local drawable = effect:FindNode('Particles'):GetDrawable()
    local function SetColour(name, c)
        if c ~= nil then
            drawable:SetUniform(name, base.Color4f:new(c[1], c[2], c[3], 1.0))
        end
    end
    SetColour('kParticleStartColor', start_colour)
    SetColour('kParticleMidColor',   mid_colour)
    SetColour('kParticleEndColor',   end_colour)
    drawable:Command('EmitParticles', { count = count })
end

-- A puff of dust and chips from a tile that was damaged and is still standing.
local function SpawnDust(scene, x, y, colour)
    local light = Mix(colour, { 0.85, 0.82, 0.78 }, 0.55)
    SpawnEffect(scene, kDustEffect, x, y, 14, light, Mix(colour, { 0.7, 0.68, 0.66 }, 0.4), Scale(colour, 0.55))
end

-- The chunks of a tile that collapsed, and the dust cloud that the collapse raises.
local function SpawnDebris(scene, x, y, colour, count)
    count = count or 16
    SpawnEffect(scene, kDebrisEffect, x, y, count, Scale(colour, 1.15), colour, Scale(colour, 0.6))
    SpawnEffect(scene, kDustEffect, x, y, math.floor(count * 0.75), Mix(colour, { 0.85, 0.82, 0.78 }, 0.6), Mix(colour, { 0.7, 0.68, 0.66 }, 0.5), Scale(colour, 0.5))
end

local gTileInfo = {} -- the parsed tags by tag string

local function GetTileInfo(tile)
    local tag = tile:GetClassTag()
    local info = gTileInfo[tag]
    if info == nil then
        local index, stride, m0, m1, m2, r, g, b = string.match(tag, '^(%d+);(%d+);([01]+);([01]+);([01]+);(%d+),(%d+),(%d+)$')
        if index == nil then
            return nil
        end
        info = { index = tonumber(index), stride = tonumber(stride), masks = { m0, m1, m2 },
                 colour = { tonumber(r) / 255.0, tonumber(g) / 255.0, tonumber(b) / 255.0 } }
        gTileInfo[tag] = info
    end
    return info
end

-- Returns the damage level of the tile node. Level 3 if the tile has been destroyed.
local function GetTileLevel(tile, info)
    local drawable = tile:GetDrawable()
    if not drawable:IsVisible() then
        return kDestroyedLevel
    end
    local current = drawable:FindUniform('kTileIndex') or info.index
    return math.floor((current - info.index) / info.stride + 0.5)
end

local function FindTile(castle, row, col)
    if col < 0 or row < 0 or col >= kCastleCols or row >= kCastleRows then
        return nil
    end
    return castle:FindNode(string.format('tile r%d c%d', row, col))
end

-- Destroy a tile: hide it. Returns the position (in the scene) and the colour of the tile.
local function DestroyTile(castle, tile, info)
    local root = castle:GetNode(0):GetTranslation()
    local pos = tile:GetTranslation()
    tile:GetDrawable():SetVisible(false)
    return root.x + pos.x, root.y + pos.y, info.colour
end

-- When a tile has collapsed everything above it in the same column collapses too, so that nothing is left hanging in the
-- air. Returns a list of the tiles that collapsed: tables with the position (x, y) in the scene and the colour.
local function CollapseAbove(castle, row, col)
    local collapsed = {}
    for r = row - 1, 0, -1 do
        local tile = FindTile(castle, r, col)
        if tile ~= nil then
            local info = GetTileInfo(tile)
            if info ~= nil and GetTileLevel(tile, info) < kDestroyedLevel then
                local x, y, colour = DestroyTile(castle, tile, info)
                table.insert(collapsed, { x = x, y = y, colour = colour })
            end
        end
    end
    return collapsed
end

-- Add damage to the tile. The tile changes to the sprite of the next damage level and is hidden when destroyed, and then
-- the tiles above it fall down too.
-- Returns 'damaged', 'collapsed' or nil if nothing happened, the position (in the scene) and the colour of the tile, and
-- for a collapse the list of the tiles above that collapsed with it (see CollapseAbove).
local function DamageTile(castle, row, col, amount)
    local tile = FindTile(castle, row, col)
    if tile == nil then
        return nil
    end
    local info = GetTileInfo(tile)
    if info == nil then
        return nil
    end
    local level = GetTileLevel(tile, info)
    local new_level = math.min(kDestroyedLevel, level + amount)
    if new_level == level then
        return nil
    end
    if new_level >= kDestroyedLevel then
        local x, y, colour = DestroyTile(castle, tile, info)
        return 'collapsed', x, y, colour, CollapseAbove(castle, row, col)
    end
    local root = castle:GetNode(0):GetTranslation()
    local pos = tile:GetTranslation()
    tile:GetDrawable():SetUniform('kTileIndex', info.index + new_level * info.stride + 0.0)
    return 'damaged', root.x + pos.x, root.y + pos.y, info.colour
end

-- Returns a table {row, col} if the point (relative to the castle root) is in a solid cell of a castle tile, taking the
-- damage into account (the collision mask of the damage level of the tile), otherwise nil.
function FindSolidTile(castle, x, y)
    local u = x - kCastleLeft
    local v = y - kCastleTop
    local col = math.floor(u / kTileSize)
    local row = math.floor(v / kTileSize)
    local tile = FindTile(castle, row, col)
    if tile == nil then
        return nil
    end
    local info = GetTileInfo(tile)
    if info == nil then
        return nil
    end
    local level = GetTileLevel(tile, info)
    if level >= kDestroyedLevel then
        return nil
    end
    local mask = info.masks[level + 1]
    local cx = math.min(3, math.floor((u - col * kTileSize) / (kTileSize / 4)))
    local cy = math.min(3, math.floor((v - row * kTileSize) / (kTileSize / 4)))
    local index = cy * 4 + cx + 1
    if string.sub(mask, index, index) == '1' then
        return { row = row, col = col }
    end
    return nil
end

-- Returns true when the cannon, at the position (x, y) in the scene (the bottom centre of the cannon), has something to stand on:
-- a tile of the castle that is still there under its base. Three points of the base are checked: one tile row under the base at
-- the left, the middle and the right, and if any of them has a tile the cannon stays.
local function HasSupport(castle, x, y)
    local root = castle:GetNode(0):GetTranslation()
    local row = math.floor((y + 2.0 - root.y - kCastleTop) / kTileSize)
    for _, dx in ipairs({ -kCannonHalfWidth * 0.75, 0.0, kCannonHalfWidth * 0.75 }) do
        local col = math.floor((x + dx - root.x - kCastleLeft) / kTileSize)
        local tile = FindTile(castle, row, col)
        if tile ~= nil then
            local info = GetTileInfo(tile)
            if info ~= nil and GetTileLevel(tile, info) < kDestroyedLevel then
                return true
            end
        end
    end
    return false
end

-- Can a cannon stand at the point (x, y) in the scene? A cannon on the roof needs a tile under it, the ones on the foundation always
-- have something to stand on. The shop uses this to find the free cannon spots that are usable.
function IsSlotUsable(castle, x, y)
    local root = castle:GetNode(0):GetTranslation()
    if y >= root.y - kRoofCannonMinHeight then
        return true
    end
    return HasSupport(castle, x, y)
end

-- The king. He lives in the king slot (32 x 36) at the king spot of the castle (the 'King' entities PlayerKing and CpuKing, see SSKingScript.lua)
-- and a ball can only hit him when the slot is open: when every tile that covers the slot has been destroyed (the tiles above them collapse
-- with them). Tiles that don't exist (the cells of the grid that have no tile) don't protect him.
local kKingSlotWidth  = 32.0
local kKingSlotHeight = 36.0
local kKingHalfWidth  = 12.0 -- the king himself is 24 x 30
local kKingHeight     = 30.0
local kKingBallRadius = 5.0  -- the radius of the cannon ball

local function GetKing(castle)
    local scene = castle:GetScene()
    if scene == nil then
        return nil
    end
    return scene:FindEntity(castle:GetName() == State:GetValue('player_castle', 'Castle_Eagle') and 'PlayerKing' or 'CpuKing')
end

-- The tiles that cover the king: the columns and the rows of the slot of the king (his feet are at the bottom of the lowest row).
local function GetKingSlot(castle, king)
    local root = castle:GetNode(0):GetTranslation()
    local feet = king:GetNode(0):GetTranslation()
    local col0 = math.floor((feet.x - kKingSlotWidth * 0.5 - root.x - kCastleLeft) / kTileSize)
    local col1 = math.floor((feet.x + kKingSlotWidth * 0.5 - 0.5 - root.x - kCastleLeft) / kTileSize)
    local row0 = math.floor((feet.y - kKingSlotHeight - root.y - kCastleTop) / kTileSize)
    local row1 = math.floor((feet.y - 0.5 - root.y - kCastleTop) / kTileSize)
    return col0, col1, row0, row1
end

-- The sum of the damage levels of the tiles in the slot of the king (a destroyed tile counts as level 3): any rise of it is damage to the king's area.
local function GetSlotDamage(castle, king)
    local col0, col1, row0, row1 = GetKingSlot(castle, king)
    local sum = 0
    for row = row0, row1 do
        for col = col0, col1 do
            local tile = FindTile(castle, row, col)
            if tile ~= nil then
                local info = GetTileInfo(tile)
                if info ~= nil then
                    sum = sum + GetTileLevel(tile, info)
                end
            end
        end
    end
    return sum
end

-- Is the slot of the king open: are all the tiles that cover it destroyed (except the bottom row of the slot, under the king)?
local function IsSlotOpen(castle, king)
    local col0, col1, row0, row1 = GetKingSlot(castle, king)
    -- the bottom row of the slot is the row under the king (his feet are on it): it doesn't have to be destroyed. The ball comes from above, so
    -- the player only has to open the tiles above and beside the king.
    local last_row = row1 > row0 and row1 - 1 or row1
    for row = row0, last_row do
        for col = col0, col1 do
            local tile = FindTile(castle, row, col)
            if tile ~= nil then
                local info = GetTileInfo(tile)
                if info ~= nil and GetTileLevel(tile, info) < kDestroyedLevel then
                    return false
                end
            end
        end
    end
    return true
end

-- Does the cannon ball at the point (x, y) in the scene hit the king? He has to be alive and his slot has to be open.
function IsKingHit(castle, x, y)
    local king = GetKing(castle)
    if king == nil or not CallMethod(king, 'IsAlive') then
        return false
    end
    local feet = king:GetNode(0):GetTranslation()
    if math.abs(x - feet.x) > kKingHalfWidth + kKingBallRadius or y < feet.y - kKingHeight - kKingBallRadius or y > feet.y + kKingBallRadius then
        return false
    end
    return IsSlotOpen(castle, king)
end

-- The king was hit: a blast of gold and the king dies.
function KillKing(castle)
    local king = GetKing(castle)
    if king == nil then
        return
    end
    local feet = king:GetNode(0):GetTranslation()
    SpawnEffect(castle:GetScene(), kBlastEffect, feet.x, feet.y - kKingHeight * 0.5, 30,
                { 1.0, 0.85, 0.45 }, { 1.0, 0.5, 0.12 }, { 0.2, 0.18, 0.17 })
    Audio:PlaySoundEffect('king_death')
    CallMethod(king, 'Die')
end

-- Destroy the cannons of the castle that have nothing to stand on after the tiles have collapsed: a blast effect where the
-- cannon was, the cannon entity is killed and the 'cannon_lost' game event is posted (from 'castle' to 'game', the value is
-- '<castle instance name> <cannon instance name>'). Called after the damage.
local gDeadCannon = nil -- the name of a cannon that the ball has just killed (it still counts as alive until the end of the frame): not checked again
local function CheckCannons(castle)
    local scene = castle:GetScene()
    local area = castle:FindNode('collision_area')
    if scene == nil or area == nil then
        return
    end
    local root   = castle:GetNode(0):GetTranslation()
    local centre = area:GetTranslation()
    local size   = area:GetSize()
    for _, owner in ipairs(kCannonOwners) do
        for i=0, kCannonsPerOwner-1 do
            local cannon = scene:FindEntity(owner .. '_Cannon_' .. i)
            if cannon ~= nil and not cannon:HasBeenKilled() and cannon:GetName() ~= gDeadCannon then
                local pos = cannon:GetNode(0):GetTranslation()
                local in_area = math.abs(pos.x - (root.x + centre.x)) <= size.x * 0.5 and math.abs(pos.y - (root.y + centre.y)) <= size.y * 0.5
                local on_roof = pos.y < root.y - kRoofCannonMinHeight
                if in_area and on_roof and not HasSupport(castle, pos.x, pos.y) then
                    SpawnEffect(scene, kBlastEffect, pos.x, pos.y - 12.0, 26,
                                { 1.0, 0.85, 0.45 }, { 1.0, 0.5, 0.12 }, { 0.2, 0.18, 0.17 })
                    Audio:PlaySoundEffect('cannon_hit')
                    cannon:Die()
                    local event = game.GameEvent:new()
                    event.from    = 'castle'
                    event.to      = 'game'
                    event.message = 'cannon_lost'
                    event.value   = castle:GetName() .. ' ' .. cannon:GetName()
                    Game:PostEvent(event)
                end
            end
        end
    end
end

-- A cannon ball hit the tile at the row and the column at the point (hit_x, hit_y) in the scene. The tile that was hit
-- and the tiles around it are damaged. A tile that was hit and survived raises a puff of dust, every tile that collapsed
-- throws debris.
function DamageCastle(castle, row, col, hit_x, hit_y, blast, radius)
    blast = blast or kBlastDamage
    radius = radius or kBlastRadius
    local scene = castle:GetScene()
    -- the king dies when his area has taken enough damage (kKingKillDamage points, from the blasts and the collapse of the tiles above): the damage of
    -- the tiles of his slot is counted before and after
    local king = GetKing(castle)
    if king ~= nil and not CallMethod(king, 'IsAlive') then
        king = nil
    end
    local slot_before = king ~= nil and GetSlotDamage(castle, king) or 0
    local destroyed = 0 -- the number of tiles that collapsed, with the ones that fell down with them
    for dr = -radius, radius do
        for dc = -radius, radius do
            local amount = blast[math.max(math.abs(dr), math.abs(dc))]
            local result, x, y, colour, above = DamageTile(castle, row + dr, col + dc, amount)
            if result == 'collapsed' then
                destroyed = destroyed + 1 + #above
                SpawnDebris(scene, x, y, colour)
                for _, t in ipairs(above) do
                    SpawnDebris(scene, t.x, t.y, t.colour, 8) -- a smaller burst for every tile that fell with it
                end
            elseif result == 'damaged' and dr == 0 and dc == 0 then
                SpawnDust(scene, hit_x, hit_y, colour)
            end
        end
    end
    if destroyed > 0 then
        Audio:PlaySoundEffect('tile_collapse')
    end
    -- tell the game how many tiles the hit destroyed (the hit effects use it): from 'castle' to 'game', the value is '<castle> <count> <x> <y>'
    if destroyed > 0 then
        local event = game.GameEvent:new()
        event.from    = 'castle'
        event.to      = 'game'
        event.message = 'collapsed'
        event.value   = string.format('%s %d %.0f %.0f', castle:GetName(), destroyed, hit_x, hit_y)
        Game:PostEvent(event)
    end
    -- a cannon on the roof may have lost the tiles that it stood on
    CheckCannons(castle)
    -- the king: returns true when he died of the damage to his area
    local slot_after = king ~= nil and GetSlotDamage(castle, king) or 0
    local needed = kKingKillDamageByCastle[castle:GetClassName()] or kKingKillDamage
    if king ~= nil and slot_after > slot_before and slot_after >= needed then
        KillKing(castle)
        return true
    end
    return false
end

-- A cannon at the point (x, y) in the scene (its origin is the bottom centre) was hit by a ball: the tile that it stood on and the tiles around it are
-- damaged. The front cannon stands on the stone foundation under the castle, not on a tile: then the nearest tile of the castle at the foot of the wall is hit.
function DamageCastleAt(castle, x, y, cannon_name)
    local root = castle:GetNode(0):GetTranslation()
    local col = math.floor((x - root.x - kCastleLeft) / kTileSize)
    local row = math.floor((y - root.y - kCastleTop + 1.0) / kTileSize)
    col = math.max(0, math.min(kCastleCols - 1, col))
    row = math.min(kCastleRows - 1, row)
    -- the tile has to be there (and not destroyed already): look up the column, then along the row for the nearest one
    local best = nil
    for r = row, 0, -1 do
        for d = 0, kCastleCols do
            for _, c in ipairs({ col - d, col + d }) do
                local tile = FindTile(castle, r, c)
                if best == nil and tile ~= nil then
                    local info = GetTileInfo(tile)
                    if info ~= nil and GetTileLevel(tile, info) < kDestroyedLevel then
                        best = { r, c }
                    end
                end
            end
            if best ~= nil then
                break
            end
        end
        if best ~= nil then
            break
        end
    end
    local king_killed = false
    if best ~= nil then
        gDeadCannon = cannon_name
        king_killed = DamageCastle(castle, best[1], best[2], x, y, kCannonHitDamage, kCannonHitRadius)
        gDeadCannon = nil
    end
    return king_killed
end

-- Iterate the tile nodes of the castle: calls the function with the tile node, the row and the column.
local function ForEachTile(castle, func)
    for i=0, castle:GetNumNodes()-1 do
        local node = castle:GetNode(i)
        local row, col = string.match(node:GetName(), '^tile r(%d+) c(%d+)$')
        if row ~= nil then
            func(node, tonumber(row), tonumber(col))
        end
    end
end

-- Repair the castle with a budget of damage points (all the damage when there is no budget). The tiles are repaired one by one, the most damaged first
-- (the destroyed ones come back before the cracked ones) and the lowest first among those, so that a wall grows from the bottom. A repaired tile is
-- intact again and costs its damage level in points, a tile that doesn't fit in what is left of the budget is skipped. Returns the points that were repaired.
function RepairCastle(castle, budget)
    local list = {}
    ForEachTile(castle, function(tile, row, col)
        local info = GetTileInfo(tile)
        if info ~= nil then
            local level = GetTileLevel(tile, info)
            if level > 0 then
                table.insert(list, { tile = tile, info = info, level = level, row = row, col = col })
            end
        end
    end)
    table.sort(list, function(a, b)
        if a.level ~= b.level then
            return a.level > b.level
        end
        if a.row ~= b.row then
            return a.row > b.row
        end
        return a.col < b.col
    end)
    local repaired = 0
    for _, entry in ipairs(list) do
        if budget == nil or repaired + entry.level <= budget then
            local drawable = entry.tile:GetDrawable()
            drawable:SetVisible(true)
            drawable:SetUniform('kTileIndex', entry.info.index + 0.0)
            repaired = repaired + entry.level
        end
    end
    return repaired
end

-- How much damage the castle has: the sum of the damage levels of its tiles (a destroyed tile counts as level 3) and the number of
-- the tiles that are damaged or destroyed. Returns a table {points = , tiles = } (CallMethod returns only one value).
function GetDamage(castle)
    local points, tiles = 0, 0
    ForEachTile(castle, function(tile)
        local info = GetTileInfo(tile)
        if info ~= nil then
            local level = GetTileLevel(tile, info)
            if level > 0 then
                points = points + level
                tiles = tiles + 1
            end
        end
    end)
    return { points = points, tiles = tiles }
end

-- A random tile of the castle that is still there, returns the row and the column or nil.
local function PickRandomTile(castle)
    local tiles = {}
    ForEachTile(castle, function(tile, row, col)
        local info = GetTileInfo(tile)
        if info ~= nil and GetTileLevel(tile, info) < kDestroyedLevel then
            table.insert(tiles, { row = row, col = col })
        end
    end)
    if #tiles == 0 then
        return nil
    end
    local t = tiles[util.Random(1, #tiles)]
    return t.row, t.col
end

-- The tile position in the scene, for the effects.
local function GetTilePosition(castle, row, col)
    local root = castle:GetNode(0):GetTranslation()
    return root.x + kCastleLeft + (col + 0.5) * kTileSize, root.y + kCastleTop + (row + 0.5) * kTileSize
end

-- Called when a keyboard key has been pressed. The keys go to the castle script in the preview mode of the editor
-- (a script of an entity that doesn't want keyboard events doesn't get them in the game). The check is for safety.
function OnKeyDown(castle, symbol, modifier_bits)
    if not PreviewMode then
        return
    end
    if symbol == wdk.Keys.Key1 then
        local row, col = PickRandomTile(castle)
        if row ~= nil then
            local x, y = GetTilePosition(castle, row, col)
            DamageCastle(castle, row, col, x, y)
        end
    elseif symbol == wdk.Keys.Key2 then
        ForEachTile(castle, function(tile, row, col)
            DamageTile(castle, row, col, 1)
        end)
    elseif symbol == wdk.Keys.Key3 then
        local row, col = PickRandomTile(castle)
        if row ~= nil then
            local result, x, y, colour, above = DamageTile(castle, row, col, kDestroyedLevel)
            if result == 'collapsed' then
                SpawnDebris(castle:GetScene(), x, y, colour)
                for _, t in ipairs(above) do
                    SpawnDebris(castle:GetScene(), t.x, t.y, t.colour, 8)
                end
                CheckCannons(castle)
            end
        end
    elseif symbol == wdk.Keys.Key0 then
        RepairCastle(castle)
    end
end
