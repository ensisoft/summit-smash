--
-- The nuclear solution (a module: use it with Lua's require function and the ws:// path of this file). The player presses the big red button of the Office three times
-- (game.lua counts the presses) and then everything is over:
--
--   0.0 s   the Office closes, the music fades, a nuclear bomb falls straight down on the castle of the opponent
--   ~0.8 s  it hits: a huge explosion (a fireball, a shock wave, flying debris, the whole screen shakes) and the castle is wiped out: the castle, its cannons and its king
--           disappear and so do the stone foundations
--   ~2.0 s  a second bomb falls on the castle of the player and does the same
--   ~3.7 s  a huge explosion fills the whole screen: the screen goes white
--   ~4.4 s  a cut: the noise of a TV broadcast that has been cut off (and its hiss); the news banner with the headlines is still on the air
--   +5 s    the game ends and the main menu is shown
--
-- The pictures are the entities 'Nuke', 'Nuke Blast', 'Screen Flash' and 'TV Static' (art/build_nuke.py): they have no scripts, this module moves the nodes.
--
-- Usage:
--   Nuke.Start(scene, { player_castle = 'Castle_Eagle', cpu_castle = 'Castle_Bear', shake = function(amp, time) ... end, caption = function(text) ... end,
--                       done = function() ... end })
--   Nuke.Update(dt)        every update (does nothing when it isn't going)
--   Nuke.IsActive()        true from the start until the game has ended
--   Nuke.Reset()           forget everything (the game has ended)
--   Nuke.clicks            how many times the button has been pressed (game.lua), Nuke.ButtonText() is the text of the button for the count
--

local EarthFx = require('ws://lua/earthfx.lua')

local Nuke = { clicks = 0 }

local kRenderLayer   = 4        -- over everything, the same as the game over screen
local kGravity       = 2600.0   -- units per second squared: how fast the bomb falls
local kBombStartY    = -150.0
local kSecondBomb    = 1.3      -- the second bomb is dropped this long after the first one hit
local kFinalDelay    = 1.15     -- the final explosion comes this long after the second hit
local kFlashRise     = 0.55     -- the white of the final explosion fills the screen in this time
local kWhiteHold     = 0.75     -- ... and the screen is white for this long before the cut to the noise
local kStaticTime    = 5.0      -- the noise lasts this long
local kStaticFrame   = 0.05     -- the noise changes this often
local kStaticCaption = 'SIGNAL LOST, PLEASE STAND BY' -- the caption of the news banner when the picture is cut (as long as fits next to the LIVE sign: about 36 letters)
local kFoundationTiles = { [4] = true, [5] = true, [6] = true }
local kPieceGravity = 1100.0    -- the pieces of the castle fly apart and fall (units per second squared)
local kPieceTime    = 2.8       -- ... for this long, then what is left of the castle is hidden for good
local kTrailChance  = 0.15      -- the part of the tiles of a castle that leave a trail of fire and smoke (the cannons and the king always do)
local kTrailEvery   = 0.085     -- seconds between the puffs of a trail
local kTrailTime    = 1.7       -- a piece leaves its trail for this long
local kFireTime     = 0.35      -- ... and the first part of it is fire

-- The text of the button of the Office when it has been pressed 'clicks' times.
local kButtonTexts = { [0] = 'DO NOT PRESS', [1] = 'ARE YOU SURE?', [2] = 'LAST WARNING!' }
function Nuke.ButtonText()
    return kButtonTexts[math.min(2, Nuke.clicks)]
end

local gState = nil

function Nuke.IsActive()
    return gState ~= nil
end

function Nuke.Reset()
    gState = nil
    Nuke.clicks = 0
end

local function Spawn(class_name, x, y)
    if ClassLib:FindEntityClass(class_name) == nil then
        Game:DebugPrint('No entity class for the nuclear solution: ' .. class_name)
        return nil
    end
    return gState.scene:SpawnEntity(class_name, { pos = glm.vec2:new(x, y), layer = kRenderLayer })
end

local function SetAlpha(node, r, g, b, a)
    node:GetDrawable():SetUniform('kBaseColor', base.Color4f:new(r, g, b, math.max(0.0, math.min(1.0, a))))
end

local function Shake(amp, time)
    if gState.opts.shake ~= nil then
        gState.opts.shake(amp, time)
    end
end

-- A piece of the castle that flies away: 'node' is a tile node of the castle (its translation is relative to the root of the castle) or the root node of a cannon or of the
-- king; (x, y) is where it is now, (vx, vy) how fast it moves and vr how fast it turns (radians per second).
-- (ox, oy) is where the node is relative to the world (the root of the castle for a tile, 0, 0 for the others), 'trail': the piece leaves a trail behind it.
local function AddPiece(node, x, y, vx, vy, vr, ox, oy, trail)
    table.insert(gState.pieces, { node = node, x = x, y = y, vx = vx, vy = vy, vr = vr, rot = 0.0, ox = ox, oy = oy, trail = trail, age = 0.0, puff = util.Random(0, 85) / 1000.0 })
end

-- The castle is blown to pieces: every tile of the castle, the cannons and the king are thrown out from the middle of the blast, turning in the air, and fall down. When
-- they have flown for a while what is left of them is hidden. The stone foundations are blasted away, and fire and debris fly.
local function Obliterate(side)
    local scene = gState.scene
    local castle_name = (side == 'player') and gState.opts.player_castle or gState.opts.cpu_castle
    local castle = scene:FindEntity(castle_name)
    local x, y = 512.0, 560.0
    if castle ~= nil then
        local pos = castle:GetNode(0):GetTranslation()
        x, y = pos.x, pos.y
        local centre_y = -70.0                       -- the middle of the blast, relative to the root of the castle
        for i = 0, castle:GetNumNodes() - 1 do
            local node = castle:GetNode(i)
            if string.match(node:GetName(), '^tile r%d+ c%d+$') and node:GetDrawable():IsVisible() then   -- (a destroyed tile is hidden: it isn't thrown)
                local p = node:GetTranslation()
                local dx, dy = p.x, p.y - centre_y
                AddPiece(node, p.x, p.y, dx * 2.4 + util.Random(-70, 70), dy * 3.2 - 260 - util.Random(0, 300), util.Random(-90, 90) / 10.0, x, y,
                         util.Random(0, 1000) < kTrailChance * 1000)
            end
        end
        table.insert(gState.hide, { entity = castle, time = kPieceTime })
    end
    local owner = (side == 'player') and 'Player' or 'Cpu'
    local others = {}
    for i = 0, 2 do
        table.insert(others, scene:FindEntity(owner .. '_Cannon_' .. i))
    end
    table.insert(others, scene:FindEntity(owner .. 'King'))
    for _, entity in ipairs(others) do
        local p = entity:GetNode(0):GetTranslation()
        AddPiece(entity:GetNode(0), p.x, p.y, (p.x - x) * 2.4 + util.Random(-70, 70), (p.y - (y - 70.0)) * 3.2 - 300 - util.Random(0, 260), util.Random(-90, 90) / 10.0, 0.0, 0.0, true)
        table.insert(gState.hide, { entity = entity, time = kPieceTime })
    end
    -- the foundations: the stone tiles of the end of the map are blasted away
    local map = scene:GetMap()
    if map ~= nil then
        local layer = map:GetLayer(0)
        local empty = layer.EmptyTile
        local first, last = 0, 17
        if side == 'cpu' then
            first, last = layer:GetWidth() - 18, layer:GetWidth() - 1
        end
        for col = first, last do
            for row = 0, layer:GetHeight() - 1 do
                if kFoundationTiles[layer:GetTilePaletteIndex(row, col)] then
                    layer:SetTilePaletteIndex(row, col, empty)
                end
            end
        end
    end
    -- fire and debris around the place of the castle (the pieces are what we want to see: not too much of it)
    for i = 1, 8 do
        local px = x + util.Random(-100, 100)
        local py = y - util.Random(0, 140)
        EarthFx.SpawnEffect(scene, 'Cannon Blast Effect', px, py, 36, { 1.0, 0.95, 0.6 }, { 1.0, 0.5, 0.12 }, { 0.25, 0.2, 0.18 })
        if i % 2 == 0 then
            EarthFx.SpawnEffect(scene, 'Tile Debris Effect', px, py, 24, { 0.8, 0.75, 0.7 }, { 0.6, 0.55, 0.5 }, { 0.3, 0.28, 0.26 })
        end
        EarthFx.SpawnEffect(scene, 'Hit Dust Effect', px, py + 20, 10, { 0.55, 0.5, 0.45 }, { 0.4, 0.37, 0.34 }, { 0.2, 0.2, 0.2 })
    end
end

-- An explosion (the entity 'Nuke Blast': a fireball, a shock wave and a white hot core that grow and fade). 'big' is the final one that fills the screen.
local function Blast(x, y, big)
    local entity = Spawn('Nuke Blast', 0.0, 0.0)
    if entity == nil then
        return
    end
    local blast = { entity = entity, x = x, y = y, t = 0.0, big = big, life = big and 1.6 or 1.7,
                    fireball = entity:FindNode('Fireball'), ring = entity:FindNode('Ring'), core = entity:FindNode('Core') }
    for _, node in ipairs({ blast.fireball, blast.ring, blast.core }) do
        node:SetTranslation(x, y)
        node:SetScale(0.1, 0.1)
    end
    table.insert(gState.blasts, blast)
end

local function UpdateBlast(blast, dt)
    blast.t = blast.t + dt
    local t, life = blast.t, blast.life
    local big = blast.big
    local grow = 1.0 - math.exp(-t * (big and 3.2 or 2.2))
    local s = 0.4 + (big and 17.0 or 3.3) * grow
    blast.fireball:SetScale(s, s)
    -- the fireball of a bomb fades early so that the pieces of the castle can be seen, the final one stays
    local hold = big and 0.5 or 0.12
    local fade = (t < hold) and 1.0 or (1.0 - (t - hold) / (life - hold))
    if not big then
        fade = fade * 0.9
    end
    SetAlpha(blast.fireball, 1.0, 1.0, 1.0, fade)
    local rs = 0.3 + (big and 30.0 or 9.0) * (t / life) ^ 0.6
    blast.ring:SetScale(rs, rs)
    SetAlpha(blast.ring, 1.0, 1.0, 1.0, 0.9 * (1.0 - t / life) ^ 1.5)
    local cs = 0.4 + (big and 7.0 or 1.3) * math.min(1.0, t / 0.4)
    blast.core:SetScale(cs, cs)
    SetAlpha(blast.core, 1.0, 1.0, 1.0, 1.0 - t / 0.55)
    if t >= life then
        blast.entity:Die()
        return false
    end
    return true
end

-- A bomb falls straight down to the height 'target_y' above the castle at x, and then 'impact' is called.
local function DropBomb(x, target_y, impact)
    local entity = Spawn('Nuke', 0.0, 0.0)
    if entity == nil then
        impact() -- (no picture of the bomb: the explosion comes right away)
        return
    end
    local node = entity:FindNode('Bomb')
    node:SetTranslation(x, kBombStartY)
    table.insert(gState.bombs, { entity = entity, node = node, x = x, y = kBombStartY, vy = 250.0, target_y = target_y, impact = impact })
    Audio:PlaySoundEffect('nuke_whistle')
end

local function CastleTarget(side)
    local name = (side == 'player') and gState.opts.player_castle or gState.opts.cpu_castle
    local castle = gState.scene:FindEntity(name)
    if castle == nil then
        return 512.0, 480.0
    end
    local pos = castle:GetNode(0):GetTranslation()
    return pos.x, pos.y - 70.0
end

local function HitCastle(side)
    local x, y = CastleTarget(side)
    Audio:PlaySoundEffect('nuke_blast')
    Blast(x, y, false)
    Obliterate(side)
    Shake(18, 1.8)
end

-- Start the nuclear solution.
function Nuke.Start(scene, opts)
    if gState ~= nil then
        return
    end
    gState = { scene = scene, opts = opts, t = 0.0, phase = 'first', timer = 0.0, bombs = {}, blasts = {}, pieces = {}, hide = {}, flash = nil, static = nil, static_timer = 0.0, static_frame = -1,
               pending_hits = 0 }
    Audio:KillMusic('music_game', 1000)
    -- the news banner stays on the air all the time: it is moved over the explosions and the white of the final blast (and the noise stops above it)
    local banner = scene:FindEntity('NewsBanner')
    if banner ~= nil then
        banner:SetRenderLayer(kRenderLayer + 1)
    end
    -- the first bomb: on the castle of the opponent
    local x, y = CastleTarget('cpu')
    DropBomb(x, y, function()
        HitCastle('cpu')
        gState.phase = 'between'
        gState.timer = kSecondBomb
    end)
    Game:DebugPrint('Nuclear solution!')
end

-- The final explosion fills the screen.
local function StartFinal()
    Audio:PlaySoundEffect('nuke_blast')
    Blast(512.0, 400.0, true)
    local flash = Spawn('Screen Flash', 0.0, 0.0)
    if flash ~= nil then
        gState.flash = { entity = flash, node = flash:FindNode('Flash'), t = 0.0 }
        SetAlpha(gState.flash.node, 1.0, 1.0, 1.0, 0.0)
    end
    Shake(40, 3.0)
    gState.phase = 'final'
    gState.timer = kFlashRise + kWhiteHold
end

-- The cut: the broadcast ends, the screen is noise.
local function StartStatic()
    Game:SetCameraPosition(0, 0)
    Shake(0, 0.0)
    Audio:KillSoundEffect('nuke_blast', 0)
    Audio:KillSoundEffect('nuke_whistle', 0)
    if gState.flash ~= nil then
        gState.flash.entity:Die()
        gState.flash = nil
    end
    for _, blast in ipairs(gState.blasts) do
        blast.entity:Die()
    end
    gState.blasts = {}
    local entity = Spawn('TV Static', 0.0, 0.0)
    if entity ~= nil then
        gState.static = { entity = entity, nodes = {} }
        for i = 0, 3 do
            local node = entity:FindNode('Static_' .. i)
            node:SetScale(1.04, 1.0)
            node:GetDrawable():SetVisible(i == 0)
            gState.static.nodes[i] = node
        end
    end
    if gState.opts.caption ~= nil then
        gState.opts.caption(kStaticCaption)
    end
    Audio:PlaySoundEffect('tv_static')
    gState.phase = 'static'
    gState.timer = kStaticTime
end

local function UpdateStatic(dt)
    local s = gState.static
    if s == nil then
        return
    end
    gState.static_timer = gState.static_timer - dt
    if gState.static_timer > 0.0 then
        return
    end
    gState.static_timer = kStaticFrame
    local frame = util.Random(0, 3)
    for i = 0, 3 do
        s.nodes[i]:GetDrawable():SetVisible(i == frame)
        s.nodes[i]:SetTranslation(512.0 + util.Random(-8, 8), 338.0 + util.Random(-3, 3)) -- the picture jitters (it covers the screen above the news banner)
    end
end

function Nuke.Update(dt)
    if gState == nil then
        return
    end
    gState.t = gState.t + dt
    -- the bombs
    for i = #gState.bombs, 1, -1 do
        local b = gState.bombs[i]
        b.vy = b.vy + kGravity * dt
        b.y = b.y + b.vy * dt
        b.node:SetTranslation(b.x, b.y)
        if b.y >= b.target_y then
            b.entity:Die()
            table.remove(gState.bombs, i)
            b.impact()
        end
    end
    -- the pieces of the castles fly apart and fall
    for _, piece in ipairs(gState.pieces) do
        piece.vy = piece.vy + kPieceGravity * dt
        piece.x = piece.x + piece.vx * dt
        piece.y = piece.y + piece.vy * dt
        piece.rot = piece.rot + piece.vr * dt
        piece.node:SetTranslation(piece.x, piece.y)
        piece.node:SetRotation(piece.rot)
        -- the trail: a puff every now and then, fire at first and then smoke that is dark and gets lighter as it spreads
        piece.age = piece.age + dt
        if piece.trail and piece.age < kTrailTime then
            piece.puff = piece.puff - dt
            if piece.puff <= 0.0 then
                piece.puff = kTrailEvery
                local wx, wy = piece.ox + piece.x, piece.oy + piece.y
                if wy < 700.0 then
                    if piece.age < kFireTime then
                        EarthFx.SpawnEffect(gState.scene, 'Cannon Blast Effect', wx, wy, 4, { 1.0, 0.9, 0.5 }, { 1.0, 0.45, 0.1 }, { 0.25, 0.2, 0.18 })
                    end
                    EarthFx.SpawnEffect(gState.scene, 'Hit Dust Effect', wx, wy, 4, { 0.5, 0.47, 0.45 }, { 0.3, 0.29, 0.29 }, { 0.14, 0.14, 0.14 })
                end
            end
        end
    end
    for i = #gState.hide, 1, -1 do
        local h = gState.hide[i]
        h.time = h.time - dt
        if h.time <= 0.0 then
            h.entity:SetVisible(false)
            table.remove(gState.hide, i)
        end
    end
    -- the explosions
    for i = #gState.blasts, 1, -1 do
        if not UpdateBlast(gState.blasts[i], dt) then
            table.remove(gState.blasts, i)
        end
    end
    -- the phases
    if gState.phase == 'between' then
        gState.timer = gState.timer - dt
        if gState.timer <= 0.0 then
            -- the second bomb: on the castle of the player
            gState.phase = 'second'
            local x, y = CastleTarget('player')
            DropBomb(x, y, function()
                HitCastle('player')
                gState.phase = 'before_final'
                gState.timer = kFinalDelay
            end)
        end
    elseif gState.phase == 'before_final' then
        gState.timer = gState.timer - dt
        if gState.timer <= 0.0 then
            StartFinal()
        end
    elseif gState.phase == 'final' then
        if gState.flash ~= nil then
            gState.flash.t = gState.flash.t + dt
            SetAlpha(gState.flash.node, 1.0, 1.0, 1.0, gState.flash.t / kFlashRise)
        end
        gState.timer = gState.timer - dt
        if gState.timer <= 0.0 then
            StartStatic()
        end
    elseif gState.phase == 'static' then
        UpdateStatic(dt)
        gState.timer = gState.timer - dt
        if gState.timer <= 0.0 then
            Audio:KillSoundEffect('tv_static', 0)
            local done = gState.opts.done
            gState = nil
            Nuke.clicks = 0
            if done ~= nil then
                done()
            end
        end
    end
end

return Nuke
