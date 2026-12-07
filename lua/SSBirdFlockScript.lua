--
-- Bird flock script. The 'Bird Flock' entity (art/build_birds.py) is a small flock of birds that flaps across the sky in the background. The game script (game.lua,
-- NightSky.UpdateDay) spawns it and calls Setup (CallMethod(flock, 'Setup', ...)): the script puts the birds in a V behind the leader, flaps them (two sprites for each
-- bird: the wings up and the wings down, one is shown at a time), flies the flock across the screen with a slow wave and kills it when it is gone. Nothing about the flock
-- is exactly regular: the spacing and the places in the V are jittered, every bird has a speed of its own (some are slower, some are faster, so the V loosens and drifts
-- apart as it flies), its own flapping rate and its own wobble.
--

local kMaxBirds    = 7       -- the birds that the entity has (the same as in art/build_birds.py)
local kScreenWidth = 1024.0
local kMargin      = 60.0
local kFlapRate    = { 4.2, 6.0 } -- wingbeats per second: every bird has a rate of its own (min, max)
local kSpacing     = { 24.0, 38.0 } -- the distance between the birds of the V, units (x: behind the leader, y: to the side), a flock has one of these (min, max)
local kJitter      = { 9.0, 7.0 }   -- how far a bird is nudged from its place in the V, units (x, y)
local kSpeedFactor = { 0.80, 1.10 } -- the speed of a bird as a part of the speed of the flock (min, max): the slow ones fall behind, the fast ones move up

local gFlocks = {}           -- the state of the flocks by the instance id of the entity

-- A random float in [min, max] (util.Random is an integer random).
local function Random(min, max)
    return min + (max - min) * util.Random(0, 10000) / 10000.0
end

-- y: the height of the leader, dir: 1 flies to the right, -1 to the left, speed: units per second, count: the number of birds (1 - 7), size: the scale of the birds
-- (1 = 33 x 18 units; the smaller flocks look further away and are lighter).
function Setup(flock, y, dir, speed, count, size)
    count = math.max(1, math.min(kMaxBirds, count))
    local start_x = (dir > 0) and -kMargin or (kScreenWidth + kMargin)
    local spacing = Random(kSpacing[1], kSpacing[2])
    local state = { y = y, dir = dir, speed = speed, size = size, count = count, time = 0.0, birds = {} }
    -- the colour of the silhouettes: dark against the sky, lighter and more transparent when the flock is small (far away)
    local far = 1.0 - math.max(0.0, math.min(1.0, (size - 0.6) / 0.5))
    local colour = base.Color4f:new(0.13 + 0.25 * far, 0.16 + 0.25 * far, 0.26 + 0.22 * far, 0.92 - 0.3 * far)
    for i = 0, kMaxBirds - 1 do
        local wing_a = flock:FindNode('BirdA_' .. i)
        local wing_b = flock:FindNode('BirdB_' .. i)
        if i < count then
            -- the V: the leader first, then one on each side in turn, further and further behind
            local rank = math.floor((i + 1) / 2)
            local side = (i % 2 == 1) and -1.0 or 1.0
            local dx = -dir * rank * spacing * size + Random(-kJitter[1], kJitter[1]) * size
            local dy = side * rank * spacing * 0.45 * size + Random(-kJitter[2], kJitter[2]) * size
            if i == 0 then
                dx, dy = 0.0, 0.0
            end
            local bird = { a = wing_a, b = wing_b, x = start_x + dx, dy = dy, factor = Random(kSpeedFactor[1], kSpeedFactor[2]), flap_rate = Random(kFlapRate[1], kFlapRate[2]),
                           flap = util.Random(0, 100) / 100.0 * 2.0, wave = util.Random(0, 628) / 100.0, wobble = Random(1.2, 3.5), out = false }
            for _, node in ipairs({ wing_a, wing_b }) do
                node:SetScale(dir * size, size)
                node:GetDrawable():SetUniform('kBaseColor', colour)
            end
            table.insert(state.birds, bird)
        else
            wing_a:GetDrawable():SetVisible(false)
            wing_b:GetDrawable():SetVisible(false)
        end
    end
    gFlocks[flock:GetId()] = state
    flock:GetNode(0):SetTranslation(0.0, 0.0)
end

function Update(flock, game_time, dt)
    local state = gFlocks[flock:GetId()]
    if state == nil or flock:HasBeenKilled() then
        return
    end
    state.time = state.time + dt
    local wave = 8.0 * math.sin(state.time * 0.8)               -- the flock rises and sinks slowly
    local all_out = true
    for _, bird in ipairs(state.birds) do
        bird.x = bird.x + state.dir * state.speed * bird.factor * dt
        bird.flap = bird.flap + bird.flap_rate * dt
        -- a bird is out when it has flown off the far side of the screen
        if (state.dir > 0 and bird.x > kScreenWidth + kMargin) or (state.dir < 0 and bird.x < -kMargin) then
            bird.out = true
        end
        if not bird.out then
            all_out = false
        end
        local y = state.y + bird.dy + wave + bird.wobble * math.sin(state.time * 2.3 + bird.wave)
        local up = math.floor(bird.flap) % 2 == 0
        bird.a:SetTranslation(bird.x, y)
        bird.b:SetTranslation(bird.x, y)
        bird.a:GetDrawable():SetVisible(up)
        bird.b:GetDrawable():SetVisible(not up)
    end
    if all_out then
        gFlocks[flock:GetId()] = nil
        flock:Die()
    end
end
