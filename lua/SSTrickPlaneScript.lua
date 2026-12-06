--
-- Trick plane script. The 'Trick Plane' entity (art/build_trick_plane.py) is a small biplane that flies across the sky in the background. The game script (game.lua,
-- NightSky.UpdateDay) spawns it and calls Setup (CallMethod(plane, 'Setup', ...)). Some of the flights have a trick, picked at random:
--   immelman  a half loop up and then a half roll: the plane turns around and flies back the way it came, a loop higher than before
--   loop      a full loop
-- The flight is simulated in a mirrored space where the plane always starts to the right (mirrored with the direction: the position and the rotation, the sprite is flipped).
--

local kScale       = 0.55    -- the size of the plane (the sprite is 104 x 48)
local kRadius      = 42.0    -- the radius of the loops, units
local kRollTime    = 0.7     -- the half roll of the immelman, seconds
local kScreenWidth = 1024.0
local kMargin      = 90.0

local gPlanes = {}           -- the state of the planes by the instance id of the entity

-- y: the height (the height of the straight flight; a trick needs room above), dir: 1 flies to the right, -1 to the left, speed: units per second.
-- trick: optional, 'none', 'immelman' or 'loop' (random if not given).
function Setup(plane, y, dir, speed, trick)
    if trick == nil then
        local roll = util.Random(1, 100)
        trick = (roll <= 40) and 'none' or ((roll <= 75) and 'immelman' or 'loop')
    end
    local start = (dir > 0) and -kMargin * 0.5 or (kScreenWidth + kMargin * 0.5)
    -- where the trick starts: a position on the screen (the plane has flown that far from the side where it came in)
    -- (the free sky is at the right: the HUDs are at the top and on the left; the trick is flown there, and the plane goes back where it came from)
    local trick_x = util.Random(690, 870)
    gPlanes[plane:GetId()] = {
        dir = dir, speed = speed, trick = trick, trick_x = trick_x,
        start = start, x = 0.0, y = 0.0, y0 = y,            -- x, y: the position in the mirrored space, relative to the start (y up)
        heading = 0.0, phase = 'fly', roll = 1.0, roll_time = 0.0, time = 0.0, entered = false,
        bob = util.Random(0, 628) / 100.0,
    }
    plane:GetNode(0):SetTranslation(start, y)
    plane:FindNode('Plane'):SetScale(dir * kScale, kScale)
end

local function Place(plane, s)
    local sx = s.start + s.dir * s.x
    local sy = s.y0 - s.y
    if s.phase == 'fly' or s.phase == 'exit' then
        sy = sy + 3.0 * math.sin(s.time * 1.5 + s.bob)    -- a slow bob in the straight flight
    end
    plane:GetNode(0):SetTranslation(sx, sy)
    local node = plane:FindNode('Plane')
    node:SetScale(s.dir * kScale, s.roll * kScale)
    node:SetRotation(-s.heading * s.dir)
    return sx
end

function Update(plane, game_time, dt)
    local s = gPlanes[plane:GetId()]
    if s == nil or plane:HasBeenKilled() then
        return
    end
    s.time = s.time + dt
    local step = s.speed * dt
    s.x = s.x + step * math.cos(s.heading)
    s.y = s.y + step * math.sin(s.heading)
    local sx = s.start + s.dir * s.x
    if s.phase == 'fly' then
        -- the trick starts when the plane gets to its place
        local passed = (s.dir > 0 and sx >= s.trick_x) or (s.dir < 0 and sx <= s.trick_x)
        if passed and s.trick ~= 'none' then
            s.phase = 'loop'
        end
    elseif s.phase == 'loop' then
        s.heading = s.heading + (s.speed / kRadius) * dt
        local target = (s.trick == 'loop') and (2.0 * math.pi) or math.pi
        if s.heading >= target then
            s.heading = target
            if s.trick == 'loop' then
                s.heading = 0.0
                s.phase = 'exit'
            else
                s.phase = 'roll'    -- upside down and flying back: roll upright
            end
        end
    elseif s.phase == 'roll' then
        s.roll_time = s.roll_time + dt
        local p = math.min(1.0, s.roll_time / kRollTime)
        s.roll = math.cos(p * math.pi)
        if p >= 1.0 then
            -- upright, the plane is flying the other way: the same as the sprite flipped
            s.roll = 1.0
            s.heading = 0.0
            s.dir = -s.dir
            -- continue from where the plane is in the world: the mirrored space is mirrored now
            s.start = sx
            s.x = 0.0
            s.phase = 'exit'
        end
    end
    local world_x = Place(plane, s)
    if world_x > -kMargin and world_x < kScreenWidth + kMargin then
        s.entered = true
    end
    if s.entered and (world_x < -kMargin or world_x > kScreenWidth + kMargin) then
        gPlanes[plane:GetId()] = nil
        plane:Die()
    end
end
