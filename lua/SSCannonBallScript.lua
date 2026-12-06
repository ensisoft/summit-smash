--
-- Cannon ball script.
--
-- Script variables:
--   velocity - the velocity of the ball in scene units per second. The cannon sets
--              this when the ball is spawned in the cannon's FireCannon.
--
-- The ball flies in a parabola (gravity pulls it down) until it hits the
-- terrain, a castle or a cannon, or leaves the map. Then the ball is removed.
--
-- The castles have a spatial node ('collision_area') that covers the whole castle and the
-- cannons on it. In PostUpdate (when everything has moved) the ball asks the scene which of
-- these areas its path went through and then checks the individual castle tiles (a collision
-- mask in the tag of each tile node) and the cannons in that area.
--

-- The gravity in scene units per second squared. y grows down.
local kGravity = 500.0
-- The longest distance that the ball moves between terrain checks. This must be
-- less than a tile so that a fast ball cannot skip over thin parts of the terrain.
local kMaxStep = 6.0

-- The radius of the crater that the ball blows into the terrain, in tiles. 1.5 removes the hit tile and all 8 neighbours (3x3).
local kCraterRadius = 1.5
-- The palette indices of the stone foundation tiles under the castles. Not destroyed by craters.
local kIndestructible = { [4] = true, [5] = true, [6] = true }

-- The row of the ground level (the same as in the map script). The ground is not made of tiles, the meadow of the
-- background is the ground: a ball that falls down to the ground level hits the ground and blows up there. The
-- castles are sunk a little below it. The mountain has its foot at the level of the bottom of the castle foundations.
local kGroundRow = 36

-- The rows from this row down are below the ground level. The tiles there can't be blasted away: craters only
-- remove the tiles above this row.
local kBaselineRow = kGroundRow + 1

-- The effects of a hit are entities that are spawned at the hit and emit their particles right away. The particle
-- colours are set after the spawn, from the colour of the tile.
local kDustEffect   = 'Hit Dust Effect'
local kBlastEffect  = 'Cannon Blast Effect'
-- The sound effect (the audio graph of the same name, sounds/cannon_hit_wall.ogg) of a ball hitting the wall of a castle.
local kHitWallSound = 'cannon_hit_wall'
-- ... of a ball landing on the terrain or the meadow, and of a ball that hits a cannon.
local kGroundSound = 'hit_ground'
local kCannonHitSound = 'cannon_hit'
local kDirtEffect   = 'Dirt Burst Effect'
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
    local night = State:GetValue('time_of_day', 'day') == 'night'
    local function SetColour(name, c)
        if c ~= nil then
            if night then
                c = { math.min(1.0, c[1] * 1.7 + 0.1), math.min(1.0, c[2] * 1.7 + 0.1), math.min(1.0, c[3] * 1.7 + 0.12) } -- (brighter: they are under the dim)
            end
            drawable:SetUniform(name, base.Color4f:new(c[1], c[2], c[3], 1.0))
        end
    end
    SetColour('kParticleStartColor', start_colour)
    SetColour('kParticleMidColor',   mid_colour)
    SetColour('kParticleEndColor',   end_colour)
    drawable:Command('EmitParticles', { count = count })
end

-- What is thrown up where a ball hits the terrain: pieces of the soil, a puff of dust, and bits of the surface when it hits the surface (grass in the meadow, snow in
-- Lapland, sand in the desert). The colours and the numbers are the ones of the environment of the game (lua/environments.lua, fx).
local Environments = require('ws://lua/environments.lua')
local function SpawnEarth(scene, x, y, on_grass)
    local fx = Environments.Get(State:GetValue('environment', Environments.kDefault)).fx
    local soil = fx.soil
    SpawnEffect(scene, kDirtEffect, x, y, fx.chunks, Scale(soil, 1.3), soil, Scale(soil, 0.6))
    SpawnEffect(scene, kDustEffect, x, y, fx.puffs, Mix(soil, fx.dust_light, fx.dust_k), Mix(soil, fx.dust_mid, 0.4 + (fx.dust_k - 0.5) * 0.6), Scale(soil, 0.6))
    if on_grass then
        SpawnEffect(scene, kDirtEffect, x, y, fx.bits, Scale(fx.surface, 1.2), fx.surface, Scale(fx.surface, 0.6))
    end
end

-- Blow a round crater into the terrain around the given row and column.
-- The foundations of the castles stay in place and so do the tiles below the ground level.
local function MakeCrater(layer, row, col)
    local height = layer:GetHeight()
    local width  = layer:GetWidth()
    local reach  = math.ceil(kCraterRadius)
    local empty  = layer.EmptyTile
    for r = row - reach, row + reach do
        for c = col - reach, col + reach do
            if r >= 0 and c >= 0 and r < height and c < width then
                local dr = r - row
                local dc = c - col
                if dr * dr + dc * dc <= kCraterRadius * kCraterRadius then
                    local tile = layer:GetTilePaletteIndex(r, c)
                    if tile ~= empty and r < kBaselineRow and not kIndestructible[tile] then
                        layer:SetTilePaletteIndex(r, c, empty)
                    end
                end
            end
        end
    end
end

-- Returns true when the ball at the given position is inside terrain.
local function IsInsideTerrain(map, layer, x, y)
    local row, col = map:MapToTile(layer, x, y)
    if row < 0 or col < 0 or row >= layer:GetHeight() or col >= layer:GetWidth() then
        return false
    end
    local tile = layer:GetTilePaletteIndex(row, col)
    return tile ~= layer.EmptyTile
end

-- The path of the ball for the game (the 'last shot' marks of the cannon panel): a point about every kTraceSpacing units along the path, with the
-- landing point as the last one. When the ball is gone the path is in the game state ('ball_trace', 'x,y;x,y;...') for the game script.
local kTraceSpacing = 14.0
local gTraces = {}
-- (The nodes of the ball can't be used in EndPlay, the ball is going away: the points are recorded in Update and PostUpdate, 'force' is for the last
-- point, where the ball hit.)
local function TracePoint(ball, x, y, force)
    local trace = gTraces[ball:GetId()]
    if trace == nil then
        trace = { points = {} }
        gTraces[ball:GetId()] = trace
    end
    local last = trace.points[#trace.points]
    if last == nil or force or math.abs(x - last[1]) + math.abs(y - last[2]) >= kTraceSpacing then
        table.insert(trace.points, { x, y })
    end
end

-- The whoosh of the ball in flight (the audio graph 'ball_whoosh', art/build_sounds.py): it starts when the ball has its first update and is stopped when the ball is gone.
local kWhooshSound = 'ball_whoosh'
local gWhooshing = {}

-- Called on every iteration of the game loop.
function Update(ball, game_time, dt)
    -- Die doesn't remove the entity right away, don't keep moving a dying ball.
    if ball:HasBeenKilled() then
        return
    end
    if not gWhooshing[ball:GetId()] then
        gWhooshing[ball:GetId()] = true
        Audio:PlaySoundEffect(kWhooshSound)
        if State:GetValue('time_of_day', 'day') == 'night' then
            ball:GetNode(0):GetDrawable():SetMaterialId('_White') -- (a black ball would not be seen under the dim of the night)
        end
    end
    local node = ball:GetNode(0)
    local pos = node:GetTranslation()
    TracePoint(ball, pos.x, pos.y, false)
    local velocity = ball.velocity

    velocity.y = velocity.y + kGravity * dt
    -- the wind pushes the ball sideways (the acceleration is set by the game script for every turn)
    velocity.x = velocity.x + State:GetValue('wind', 0.0) * dt
    ball.velocity = velocity

    local scene = ball:GetScene()
    local map = scene:GetMap()
    local layer = nil
    local map_width = 0.0
    local map_height = 0.0
    if map ~= nil then
        layer = map:GetLayer(0)
        map_width  = layer:GetWidth()  * map:GetTileWidth()
        map_height = layer:GetHeight() * map:GetTileHeight()
    end

    -- move the ball in small steps and check for hitting the terrain on every step
    local dx = velocity.x * dt
    local dy = velocity.y * dt
    local distance = math.sqrt(dx * dx + dy * dy)
    local steps = math.max(1, math.ceil(distance / kMaxStep))
    local x = pos.x
    local y = pos.y
    for i=1, steps do
        x = x + dx / steps
        y = y + dy / steps
        if layer ~= nil and IsInsideTerrain(map, layer, x, y) then
            node:SetTranslation(x, y)
            Game:DebugPrint(string.format('Cannon ball hit the terrain at (%.0f, %.0f)', x, y))
            local row, col = map:MapToTile(layer, x, y)
            -- the hit is on the surface (grass) if there's nothing above the tile
            local on_grass = row > 0 and layer:GetTilePaletteIndex(row - 1, col) == layer.EmptyTile
            SpawnEarth(scene, x, y, on_grass)
            Audio:PlaySoundEffect(kGroundSound)
            MakeCrater(layer, row, col)
            TracePoint(ball, x, y, true)
            ball:Die()
            return
        end
    end
    node:SetTranslation(x, y)
    -- where the ball is, for the game script (the marker at the top of the screen while the ball is above it)
    State:SetValue('ball_x', x + 0.0)
    State:SetValue('ball_y', y + 0.0)

    -- the ground
    if map ~= nil then
        local ground_y = (kGroundRow + 1) * map:GetTileHeight()
        if y >= ground_y then
            node:SetTranslation(x, ground_y)
            Game:DebugPrint(string.format('Cannon ball hit the ground at (%.0f, %.0f)', x, ground_y))
            SpawnEarth(scene, x, ground_y, true)
            Audio:PlaySoundEffect(kGroundSound)
            TracePoint(ball, x, ground_y, true)
            ball:Die()
            return
        end
    end

    -- gone out of the map (the ball can go over the top and come back down)
    if layer ~= nil and (x < 0.0 or x > map_width or y > map_height) then
        ball:Die()
    end
end

-- The radius of the ball (the ball entity is 10 x 10 units).
local kBallRadius = 5.0
-- The distance between the points that are checked along the path of the ball in a frame.
-- Smaller than the cells (4 units) of the castle tile masks plus the ball so that nothing is skipped.
local kSampleStep = 3.0

-- The cannon sprites: the base is 32 x 22 above the cannon origin, the barrel is 12 thick.
local kCannonBaseHalfWidth = 16.0
local kCannonBaseHeight    = 22.0
local kCannonBarrelRadius  = 6.0
local kCannonOwners = { 'Player', 'Cpu' }
local kCannonsPerOwner = 3

-- The state of the balls that are in the air by the instance id of the ball: the position
-- in the previous frame and the castles that the ball started inside of (the cannon that fires
-- the ball is inside the area of its own castle). The ball doesn't collide with those
-- until it has left the area of that castle.
local gBalls = {}

-- The distance from the point to the line segment.
local function DistanceToSegment(px, py, ax, ay, bx, by)
    local dx = bx - ax
    local dy = by - ay
    local len2 = dx * dx + dy * dy
    local t = 0.0
    if len2 > 0.0 then
        t = math.max(0.0, math.min(1.0, ((px - ax) * dx + (py - ay) * dy) / len2))
    end
    local x = ax + dx * t - px
    local y = ay + dy * t - py
    return math.sqrt(x * x + y * y)
end

-- Returns true when the point (scene coordinates) hits the cannon, the base or the barrel.
local function IsInsideCannon(cannon, x, y)
    local root = cannon:GetNode(0):GetTranslation()
    -- the base
    if math.abs(x - root.x) <= kCannonBaseHalfWidth + kBallRadius * 0.5 and
       y >= root.y - kCannonBaseHeight - kBallRadius * 0.5 and y <= root.y + kBallRadius * 0.5 then
        return true
    end
    -- the barrel is a thick line from the barrel pivot to the muzzle
    local pivot  = cannon:FindNode('barrel_pivot'):GetTranslation()
    local muzzle = CallMethod(cannon, 'GetMuzzlePosition')
    return DistanceToSegment(x, y, root.x + pivot.x, root.y + pivot.y, muzzle.x, muzzle.y) <= kCannonBarrelRadius + kBallRadius * 0.5
end

-- Check the ball at the position against a castle and the cannons inside its area.
-- Returns 'tile' and the row and column of the tile, or 'cannon' and the cannon entity, or 'king', or nil.
local function HitCastle(scene, castle, area, x, y)
    local root = castle:GetNode(0):GetTranslation()
    -- the ball is a circle, check the middle and 4 points on the rim
    local r = kBallRadius * 0.8
    local probes = { {0.0, 0.0}, {r, 0.0}, {-r, 0.0}, {0.0, r}, {0.0, -r} }
    for _, probe in ipairs(probes) do
        -- the castle script knows the damage of the tiles
        local tile = CallMethod(castle, 'FindSolidTile', x + probe[1] - root.x, y + probe[2] - root.y)
        if tile ~= nil then
            return 'tile', tile.row, tile.col
        end
    end
    -- the cannons that are in the area of the castle
    local centre = area:GetTranslation()
    local size   = area:GetSize()
    for _, owner in ipairs(kCannonOwners) do
        for i=0, kCannonsPerOwner-1 do
            local cannon = scene:FindEntity(owner .. '_Cannon_' .. i)
            if cannon ~= nil then
                local pos = cannon:GetNode(0):GetTranslation()
                if math.abs(pos.x - (root.x + centre.x)) <= size.x * 0.5 and math.abs(pos.y - (root.y + centre.y)) <= size.y * 0.5 then
                    if not cannon:HasBeenKilled() and IsInsideCannon(cannon, x, y) then
                        return 'cannon', cannon
                    end
                end
            end
        end
    end
    -- the king, when the slot where he lives is open
    if CallMethod(castle, 'IsKingHit', x, y) then
        return 'king'
    end
    return nil
end

-- Called after every entity has been updated and the scene spatial index is up to date.
function PostUpdate(ball, game_time)
    local id = ball:GetId()
    if ball:HasBeenKilled() then
        gBalls[id] = nil
        return
    end
    local scene = ball:GetScene()
    local pos = ball:GetNode(0):GetTranslation()
    local state = gBalls[id]
    if state == nil then
        -- the ball has just been fired from a cannon. It starts inside the area of its own castle.
        state = { prev = glm.vec2:new(pos.x, pos.y), origin = {} }
        gBalls[id] = state
        local results = scene:QuerySpatialNodes(pos, 'All')
        while results:HasNext() do
            local node = results:GetNext()
            state.origin[node:GetEntity():GetName()] = true
        end
        return
    end

    -- the castle areas that the path of the ball in this frame went through
    local hit_area, hit_castle = nil, nil
    local seen = {}
    local results = scene:QuerySpatialNodes(state.prev, pos, 'All')
    local areas = {}
    while results:HasNext() do
        local node = results:GetNext()
        local castle = node:GetEntity()
        local name = castle:GetName()
        seen[name] = true
        if not state.origin[name] then
            table.insert(areas, { node = node, castle = castle })
        end
    end
    -- once the ball has left the area of its own castle it can hit it
    for name, _ in pairs(state.origin) do
        if not seen[name] then
            state.origin[name] = nil
        end
    end

    if #areas > 0 then
        local dx = pos.x - state.prev.x
        local dy = pos.y - state.prev.y
        local steps = math.max(1, math.ceil(math.sqrt(dx * dx + dy * dy) / kSampleStep))
        for i=1, steps do
            local x = state.prev.x + dx * i / steps
            local y = state.prev.y + dy * i / steps
            for _, a in ipairs(areas) do
                -- 'tile' returns the row and the column, 'cannon' returns the cannon entity
                local what, first, second = HitCastle(scene, a.castle, a.node, x, y)
                local row, col, cannon = first, second, first
                if what ~= nil then
                    ball:GetNode(0):SetTranslation(x, y)
                    Game:DebugPrint(string.format('Cannon ball hit a %s of %s at (%.0f, %.0f)', what, a.castle:GetName(), x, y))
                    gBalls[id] = nil
                    local target = a.castle:GetName() .. ' ' .. what
                    if what == 'tile' then
                        -- the ball hits the wall of the castle
                        Audio:PlaySoundEffect(kHitWallSound)
                        -- the king dies when any tile of his area is damaged: the hit is then a hit on the king
                        if CallMethod(a.castle, 'DamageCastle', row, col, x, y) then
                            target = a.castle:GetName() .. ' king'
                        end
                    elseif what == 'king' then
                        -- the king dies (the castle script has the blast and tells the king)
                        CallMethod(a.castle, 'KillKing')
                    else
                        -- a cannon is destroyed when it is hit
                        local cannon_pos = cannon:GetNode(0):GetTranslation()
                        SpawnEffect(scene, kBlastEffect, cannon_pos.x, cannon_pos.y - 12.0, 26,
                                    { 1.0, 0.85, 0.45 }, { 1.0, 0.5, 0.12 }, { 0.2, 0.18, 0.17 })
                        target = target .. ' ' .. cannon:GetName()
                        Audio:PlaySoundEffect(kCannonHitSound)
                        cannon:Die()
                        -- the castle under the cannon is damaged too, and the king dies when that damages his area (the game is told in its own event)
                        if CallMethod(a.castle, 'DamageCastleAt', cannon_pos.x, cannon_pos.y, cannon:GetName()) then
                            local king_event = game.GameEvent:new()
                            king_event.from    = 'cannon ball'
                            king_event.to      = 'game'
                            king_event.message = 'hit'
                            king_event.value   = a.castle:GetName() .. ' king'
                            Game:PostEvent(king_event)
                        end
                    end
                    -- tell the game, the castle is 'Player' or 'CPU' (the instance name in the scene)
                    local event = game.GameEvent:new()
                    event.from    = 'cannon ball'
                    event.to      = 'game'
                    event.message = 'hit'
                    event.value   = target
                    Game:PostEvent(event)
                    local hit = ball:GetNode(0):GetTranslation()
                    TracePoint(ball, hit.x, hit.y, true)
                    ball:Die()
                    return
                end
            end
        end
    end
    state.prev = glm.vec2:new(pos.x, pos.y)
end

-- Called when the ball has been killed (it hit something or left the map) and when the game play ends. Tells the game that the
-- shot is over so that it can move on to the next turn.
function EndPlay(ball, scene, map)
    gBalls[ball:GetId()] = nil
    if gWhooshing[ball:GetId()] then
        gWhooshing[ball:GetId()] = nil
        Audio:KillSoundEffect(kWhooshSound, 120) -- (fades out in a moment: the sound of the hit follows)
    end
    -- the path (recorded while the ball was flying)
    local trace = gTraces[ball:GetId()]
    gTraces[ball:GetId()] = nil
    local parts = {}
    for _, p in ipairs(trace and trace.points or {}) do
        table.insert(parts, string.format('%.0f,%.0f', p[1], p[2]))
    end
    State:SetValue('ball_trace', table.concat(parts, ';'))
    State:SetValue('ball_y', 100000.0) -- (no ball in the air any more)
    local event = game.GameEvent:new()
    event.from    = 'cannon ball'
    event.to      = 'game'
    event.message = 'done'
    event.value   = ''
    Game:PostEvent(event)
end
