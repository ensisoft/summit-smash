--
-- The particles of the terrain: what is thrown up where a ball hits the terrain and where tiles of the mountain fall down (a module: use it with Lua's require
-- function and the ws:// path of this file). The effects are entities that are spawned at a place and emit their particles right away; the colours of the
-- particles come from the environment of the game (lua/environments.lua, fx: the soil, the dust, the surface) so that the sand of the desert and the snow of Lapland
-- don't throw up brown soil.
--
--   EarthFx.SpawnEarth(scene, x, y, on_grass)  the hit of a ball: pieces of the soil, a puff of dust and, on the surface, bits of the grass (the snow, the sand)
--   EarthFx.SpawnTileBurst(scene, x, y)        a tile of the mountain that falls and breaks: a few pieces and a puff of dust (small: there are many of them)
--   EarthFx.SpawnEffect(scene, class_name, x, y, count, start_colour, mid_colour, end_colour)   any particle effect entity, the colours ({r, g, b}) are optional
--

local Environments = require('ws://lua/environments.lua')

local EarthFx = {}

local kDustEffect  = 'Hit Dust Effect'
local kDirtEffect  = 'Dirt Burst Effect'
local kEffectLayer = 1 -- in front of the map and the castles, same as the balls

local function Mix(a, b, t)
    return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
end

local function Scale(c, k)
    return { math.min(1.0, c[1] * k), math.min(1.0, c[2] * k), math.min(1.0, c[3] * k) }
end

-- Spawn an effect and emit the particles. The colours are optional, tables of {r, g, b} in 0..1.
function EarthFx.SpawnEffect(scene, class_name, x, y, count, start_colour, mid_colour, end_colour)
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

local function GetFx()
    return Environments.Get(State:GetValue('environment', Environments.kDefault)).fx
end

-- What is thrown up where a ball hits the terrain: pieces of the soil, a puff of dust, and bits of the surface when it hits the surface (grass in the meadow, snow in
-- Lapland, sand in the desert). The colours and the numbers are the ones of the environment of the game.
function EarthFx.SpawnEarth(scene, x, y, on_grass)
    local fx = GetFx()
    local soil = fx.soil
    EarthFx.SpawnEffect(scene, kDirtEffect, x, y, fx.chunks, Scale(soil, 1.3), soil, Scale(soil, 0.6))
    EarthFx.SpawnEffect(scene, kDustEffect, x, y, fx.puffs, Mix(soil, fx.dust_light, fx.dust_k), Mix(soil, fx.dust_mid, 0.4 + (fx.dust_k - 0.5) * 0.6), Scale(soil, 0.6))
    if on_grass then
        EarthFx.SpawnEffect(scene, kDirtEffect, x, y, fx.bits, Scale(fx.surface, 1.2), fx.surface, Scale(fx.surface, 0.6))
    end
end

-- A tile of the mountain that falls down and breaks: a few pieces of the soil and, now and then (dust = true), a small puff of dust. A cascade has many of these, so
-- they are small.
function EarthFx.SpawnTileBurst(scene, x, y, dust)
    local fx = GetFx()
    local soil = fx.soil
    EarthFx.SpawnEffect(scene, kDirtEffect, x, y, math.max(2, math.floor(fx.chunks * 0.4 + 0.5)), Scale(soil, 1.3), soil, Scale(soil, 0.6))
    if dust then
        EarthFx.SpawnEffect(scene, kDustEffect, x, y, math.max(1, math.floor(fx.puffs * 0.5 + 0.5)), Mix(soil, fx.dust_light, fx.dust_k),
                            Mix(soil, fx.dust_mid, 0.4 + (fx.dust_k - 0.5) * 0.6), Scale(soil, 0.6))
    end
end

return EarthFx
