--
-- The hit effects: the text that slams into the screen when a shot has done something. A module (use it with Lua's require function and the ws:// path
-- of this file) with the table of the effects and the logic that picks the effect of a shot. The game script spawns the 'Hit Effect' entity (see
-- SSHitEffectScript.lua) for the effect that Effects.Pick returns.
--
-- One effect for a shot, the biggest thing that it did: king, cannon, combo, collapse (a hit that only damages a tile, and a miss, have no effect).
-- Below the big word there can be a line of the leader that fired the shot (kLeaderLines): often for the big things, always for the king.
--
-- Usage:
--   local effect = Effects.Pick({ tiles = 4, cannons = 0, king = false }, 'Eagle')   -- the leader map of the shooter: Eagle, Bear, Panda, Moose or Cat
--   effect = nil (nothing to show) or a table: kind, word, line ('' for none), colour {r, g, b}, scale, hold (seconds), shake { amp, time }, place
--   ('impact', 'cannon' or 'centre': where the game puts it), sound (the name of an audio graph, nil for none), stinger (the stinger of the leader, only
--   when the line of the leader is shown, else nil) and stinger_delay (seconds)
--

local Effects = {}

-- The effects by kind. 'priority': the biggest one wins. 'words': one of them is picked (the name of a picture of the blocky letters, art/build_hit_effect.py; the combo shows the number of tiles under it). 'scale': the size of
-- the word (1 = the size of the picture of the word: the letters are 56 px tall). 'shake': the screen shakes by amp units for time seconds. 'leader_chance': the chance of a line of the leader.
Effects.kEvents = {
    collapse = { priority = 1, words = { 'CRASH', 'SMASH', 'WHAM' }, colour = { 1.0, 0.84, 0.25 }, scale = 0.55, hold = 1.2,
                 shake = { amp = 0, time = 0.0 }, place = 'impact', leader_chance = 0.2, sound = 'fx_collapse' },
    combo    = { priority = 2, words = { 'COMBO' }, colour = { 1.0, 0.6, 0.2 }, scale = 0.7, hold = 1.8, min_tiles = 3,
                 shake = { amp = 2, time = 0.2 }, place = 'impact', leader_chance = 0.35, sound = 'fx_combo' },
    cannon   = { priority = 3, words = { 'BOOM', 'KABOOM', 'BLAM' }, colour = { 1.0, 0.45, 0.2 }, scale = 1.0, hold = 1.8,
                 shake = { amp = 4, time = 0.3 }, place = 'cannon', leader_chance = 0.5, sound = 'fx_cannon' },
    king     = { priority = 4, words = { 'CHECKMATE', 'GAME OVER' }, colour = { 0.95, 0.2, 0.2 }, scale = 1.3, hold = 3.0,
                 shake = { amp = 8, time = 0.5 }, place = 'centre', leader_chance = 1.0, sound = 'fx_king' },
}

-- The landslide: when enough tiles of the mountain fall down (a crater under a big part of it: lua/25llgYKgGm.lua, Crumble) the game shakes the whole screen hard and slams
-- this text on the mountain. It is not about the shot, so it isn't one of the events above (the game script shows it: ShowRumble).
Effects.kRumble = { word = 'RUMBLE RUMBLE', colour = { 0.93, 0.62, 0.28 }, scale = 0.8, hold = 2.2, shake = { amp = 14, time = 1.8 }, sound = 'rumble' }

-- The signature stinger of each leader (an audio graph), by the leader map. It plays a moment after the sound of the effect when the leader line is shown.
Effects.kLeaderStingers = { Eagle = 'stinger_slam', Bear = 'stinger_medved', Panda = 'stinger_panda', Moose = 'stinger_sisu', Cat = 'stinger_shah' }
Effects.kStingerDelay = 0.25 -- seconds after the sound of the effect

-- The extra lines of the leaders, by the leader map. 'king' is for the king hit.
Effects.kLeaderLines = {
    Eagle = { lines = { 'TREMENDOUS!', 'BIGLY!', 'NOBODY DOES IT BETTER!' }, king = { 'AMERICA WINS!', 'SAD! BUT TREMENDOUS!' } },
    Bear  = { lines = { 'DA!', 'FOR THE MOTHERLAND!', 'NO MERCY, COMRADE!' }, king = { 'LONG LIVE THE BEAR!', 'NYET, YOUR KING!' } },
    Panda = { lines = { 'HARMONY!', 'BAMBOO STRIKES!', 'BALANCE RESTORED!' }, king = { 'THE DRAGON ROARS!', 'FORTUNE FAVOURS US!' } },
    Moose = { lines = { 'SISU!', 'SAUNA TIME!', 'NORTHERN POWER!', 'KARJALA TAKAS!', 'CHA CHA CHA!' }, king = { 'KIITOS AND GOODBYE!', 'THE NORTH WINS!' } },
    Cat   = { lines = { 'MEOW!', 'SAFFRON POWER!', 'PURRFECT SHOT!', 'NINE LIVES, ZERO MERCY!' }, king = { 'THE CARPET FLIES!', 'THE STORY ENDS HERE!' } },
}

-- What a leader of the CPU says when it passes the turn: 'empty' (the cannon of the slot is destroyed) or 'ammo' (out of gunpowder or cannon balls).
Effects.kPassLines = {
    Eagle = { empty = { 'WE NEED A NEW CANNON!', 'SAD! NO CANNON!' }, ammo = { 'SAD! NO AMMO!', 'WHO TOOK MY BALLS?' } },
    Bear  = { empty = { 'DA, WE WAIT.', 'CANNON IS RESTING.' }, ammo = { 'NO POWDER, COMRADE!', 'VODKA FOR BALLS?' } },
    Panda = { empty = { 'BALANCE... AND BAMBOO.', 'THE CANNON SLEEPS.' }, ammo = { 'EMPTY LIKE THE SKY.', 'PATIENCE IS POWER.' } },
    Moose = { empty = { 'SAUNA BREAK!', 'THE CANNON IS COLD.' }, ammo = { 'OUT OF AMMO, SISU!', 'COFFEE BREAK!' } },
    Cat   = { empty = { 'THE CANNON IS NAPPING.', 'NO CANNON, MEOW.' }, ammo = { 'OUT OF SAFFRON!', 'THE CARPET IS EMPTY.' } },
}

local function Choose(list)
    return list[util.Random(1, #list)]
end

-- Pick the effect of a shot. stats: { tiles = the number of tiles that the shot destroyed (with the ones that fell down with them), cannons = the number of
-- cannons that it destroyed, king = true if it killed the king }. Returns the effect or nil.
function Effects.Pick(stats, leader)
    local kind = nil
    if stats.king then
        kind = 'king'
    elseif stats.cannons > 0 then
        kind = 'cannon'
    elseif stats.tiles >= Effects.kEvents.combo.min_tiles then
        kind = 'combo'
    elseif stats.tiles >= 1 then
        kind = 'collapse'
    end
    if kind == nil then
        return nil
    end
    local def = Effects.kEvents[kind]
    local word = Choose(def.words)
    local scale = def.scale
    local count = 0 -- the number under the word (combo), 0 for none
    if kind == 'combo' then
        count = stats.tiles
        scale = scale + math.min(0.35, (stats.tiles - def.min_tiles) * 0.035) -- a bigger combo is bigger text
    end
    local line = ''
    local lines = Effects.kLeaderLines[leader]
    if lines ~= nil and (def.leader_chance >= 1.0 or util.Random(0, 100) / 100.0 < def.leader_chance) then
        line = Choose(kind == 'king' and lines.king or lines.lines)
    end
    local hold = def.hold
    local stinger = nil
    if line ~= '' then
        stinger = Effects.kLeaderStingers[leader]
    end
    return { kind = kind, word = word, count = count, line = line, colour = def.colour, scale = scale, hold = hold, shake = def.shake, place = def.place, sound = def.sound,
             stinger = stinger, stinger_delay = Effects.kStingerDelay }
end

-- What the leader says when it passes: the line for the reason ('empty' or 'ammo'), or '' if there is none.
function Effects.PickPassLine(leader, reason)
    local lines = Effects.kPassLines[leader]
    if lines == nil or lines[reason] == nil then
        return ''
    end
    return Choose(lines[reason])
end

return Effects
