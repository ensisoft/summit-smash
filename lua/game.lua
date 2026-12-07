-- Top level game callbacks.
-- The economic model (taxes, strikes, revolts) is shared by the player and the CPU, see economy.lua.
local Economy = require('ws://lua/economy.lua')
-- The hit effects (the text that slams into the screen after a shot), see effects.lua.
local Effects = require('ws://lua/effects.lua')
local Nuke = require('ws://lua/nuke.lua')
require('app://scripts/utility/camera.lua') -- Camera.Shake / Camera.Update (the shake of a big hit)

-- The player's cannons are controlled with the keyboard:
-- The player does not choose the cannon: the cannon slots take turns, from the left to the right. A slot whose cannon has been destroyed still has its
-- turn but nothing can be fired: the player buys a new cannon for it in the office (it goes to the slot that is in turn, or else to the next empty one)
-- or passes the turn. The CPU plays by the same rules.
--   ArrowUp/ArrowDown - raise/lower the aim of the selected cannon (hold the key)
--   ArrowRight/Left   - raise/lower the gunpowder load of the selected cannon (hold the key)
--   Space             - fire the selected cannon
--   P                 - pass the turn (nothing is fired)
--   O                 - the office (the shop and the tax rate)
--
-- Gunpowder: the castle has a limited amount of gunpowder in total. The load of a shot decides the
-- muzzle velocity of the cannon ball (the cannon script: speed = charge * speed per charge). A shot
-- uses up gunpowder in proportion to its load and the load can't be more than what is left.
local kNumCannons = 3 -- the cannons of a castle, Player_Cannon_0 .. Player_Cannon_2

local kPowderPerCharge = 20.0 -- how much gunpowder a load of 1.0 uses = the steps of the load per 1.0 (was 10: the unit of gunpowder is half of what it was, so the load goes in finer steps; all the amounts of gunpowder are twice as big)
local kMinCharge = 0.1 -- the smallest load that can be fired
local kMaxCharge = 2.0 -- the largest load. Must be the same as in the cannon script
local kStrongWind = 6 -- the head wind is red from this level (the wind indicator and the wind of the last shot)

local gScene = nil
local gActiveCannon = nil -- the cannon of the slot in turn, nil when the cannon of that slot has been destroyed
local GetSpotPosition -- (side, index): the position of the cannon spot of the slot in the scene, see below
local gCannonGeneration = {} -- by slot of the player: 1 for the original cannon, 2 for the first replacement and so on
local gCpuSlot = -1 -- the cannon slot of the CPU that is in turn
local gCpuStart = nil -- the start of the turn of the CPU is delayed when it has bought a cannon (the new entity is there in the next update)
-- 'locked': after a purchase with a key the key has to be let go before it buys again (the key repeat of the system must not buy more and more)
local Controls = { focus = 'angle', buy = nil, kBuyHold = 0.5, locked = nil } -- the value that the keys Up and Down change: 'angle' or 'charge' (Tab switches; Left and Right always change the charge)
local gAimUp = false
local gAimDown = false
local gLoadUp = false
local gLoadDown = false
-- The economy of the two sides: a state table (money, powder, balls, tax, unrest) for 'player' and 'cpu', evaluated by Economy.Evaluate
-- at the start of the turn of the side. The player sees all of its own numbers, of the CPU only what happens in public (strikes, revolts).
local gEco = {
    player = Economy.NewState(),
    cpu = Economy.NewState()
}
local gLeader = {} -- the leader (name, map, tax) of 'player' and 'cpu'
local kNoticeTime = 4.0 -- how long the notice of the taxes stays on the screen, seconds
local gNoticeTimer = 0.0
local gNoticeShown = nil    -- the text that is in the notice row of the player HUD now (nil: not known)
local gShopOpen = false     -- the shop UI is open (O opens it, O or Escape closes it): the game keys are ignored then
local gShopUI = nil          -- the shop UI while it's open
local kCpuStockPowder = 80   -- the CPU buys gunpowder when it has less than this, and cannon balls when it has less than the next
local kCpuStockBalls = 8
local kCpuMinReputation = 30 -- the CPU doesn't use crowd control when its reputation is lower than this

-- The crowds of the strike and the revolt: entities with a sprite for every person (build_crowds.py). They are hidden until
-- they are needed. When a crowd is shown the people walk up from the road to their places in the yard of the castle.
local kCrowdWalkTime = 1.4 -- how long a person takes to walk to his place, seconds
local kCrowdMaxDelay = 0.7 -- the people don't set off at the same time: random delay up to this
local kCrowdStartY = 60.0 -- the people start this far below their places (on the road)
local gCrowds = {} -- by entity name: { entity = , homes = the places of the people (node index -> {x, y}) }
-- The news ticker of the Yak News banner (entity 'News Banner', nodes TickerA and TickerB, see art/build_news_banner.py). The headlines
-- are two text items with the pixel font of the frame, side by side, that move to the left. An item that has gone past the left end of the
-- strip (it's behind the logo of the front frame) is moved behind the other one. SetHeadlines can change the headlines at any time.
local kNewsSpeed = 72.0 -- units per second
local kNewsCharWidth = 16.0 -- the width of a character of the ticker font (the pixel font of the frame at size 16: every character is as wide as the size, but a space is half of it)
local kNewsSpaceWidth = 8.0
local kNewsLeft = -315.0 -- the left end of the ticker strip, relative to the banner entity
local kNewsTextH = 26.0 -- the height of the text boxes: the height of a line (the font line height of this size * the line height 1.25 of the text item), so that the text is not stretched
local kNewsTextDy = 2.0 -- the glyphs sit a bit above the middle of the line, move the box down so that the text is in the middle of the strip
local kNewsSeparator = string.rep(' ', 12) -- the gap between two headlines: empty space (96 units)
local kHeadlines = {
    'BREAKING: LOCAL MOUNTAIN STILL IN THE WAY',
    'UNCLE SLAM PROMISES THE BIGGEST BALLS IN HISTORY',
    -- a made up tech boss (leather jacket, keynotes, graphics cards that cost a fortune) and his made up scandal: all fiction
    'TSAR MEDVED DENIES THAT ANY BEARS WERE HARMED',
    'TSAR MEDVED SAYS THE WINTER WAS PLANNED',
    'CHAIRMAN PANDA REPORTS RECORD BAMBOO HARVEST',
    'CHAIRMAN PANDA DENIES WINNIE THE POOH ALLEGATIONS',
    'MARSHAL SISU: PEACE TALKS ONLY IN THE SAUNA, BRING A TOWEL',
    'MARSHAL SISU DENIES ANY LOSS, CLAIMS RETREAT WAS A SAUNA BREAK',
    'SHAH SAFFRON PROMISES A FLYING CARPET FOR EVERY CITIZEN',
    'SHAH SAFFRON DENIES HAVING NINE LIVES',
    'GFX CEO ON STAGE: THE MORE CANNONS YOU BUY, THE MORE YOU SAVE',
    'EXPERTS AGREE: BOTH SIDES ARE WINNING',
    "UNCLE SLAM SAYS 'TARIFF' IS MY FAVOURITE WORD",
    'GUNPOWDER PRICES UP, ANALYSTS BLAME THE OTHER GUY',
    'SOURCES CLAIM THE CANNON WAS ALREADY BROKEN',
    'WEATHER: CLOUDY WITH A CHANCE OF CANNONBALLS'
}
local gNews = nil -- { items = { {node =, width =, x =}, {..} }, y = }

-- The caption in the top row of the banner (node Caption): 'FROM A VERY SAFE DISTANCE' normally, and a short form of the strikes and
-- revolts that are going on ('STRIKE DAY 2: UNCLE SLAM'). With incidents on both sides the captions take turns.
local kCaptionDefault   = 'FROM A VERY SAFE DISTANCE'
local kCaptionColours   = { default = { 0.82, 0.86, 0.94 }, strike = { 1.0, 0.63, 0.25 }, revolt = { 1.0, 0.4, 0.35 } }
local kCaptionCycleTime = 3.0  -- seconds
local gCaption = nil           -- { node =, left =, y =, text =, index =, timer = }
local gIncidentDay = {}        -- the incident that is going on by side: { kind = 'strike' or 'revolt', day = 1, 2, ... }

-- The leaders. Each castle has a leader, the HUD of the player and the CPU show the leader of their castle: the name
-- and the animated icon. The icon is a sprite material animation (the cycles of the material, run by the idle animation of the
-- HUD entity), the script only shows the icon node of the leader.
-- 'cannons' are the nicknames of the three cannons of the leader, from the left (the cannons take turns in this order). They're shown in the cannon panel.
-- The name panel has room for 10 letters at the size of the font (a space counts half).
local kLeaders = {
    ['White House'] = {
        name = 'UNCLE SLAM',
        map = 'Eagle',
        tax = 20,
        brutality = 0.4,
        cannons = { 'LIBERTY', 'FREEDOM', 'THE DEAL' }
    },
    ["St. Basil's Cathedral"] = {
        name = 'TSAR MEDVED',
        map = 'Bear',
        tax = 35,
        brutality = 0.8,
        cannons = { 'BIG BEAR', 'KOMRADE', 'SIBERIA' }
    },
    ['Temple of Heaven'] = {
        name = 'CHAIRMAN PANDA',
        map = 'Panda',
        tax = 15,
        brutality = 0.1,
        cannons = { 'BAMBOO', 'DRAGON', 'THE WALL' }
    },
    ['Turku Castle'] = {
        name = 'MARSHAL SISU',
        map = 'Moose',
        tax = 25,
        brutality = 0.3,
        cannons = { 'SAMPO', 'SISU', 'KARJALA' }
    },
    ['Persepolis'] = {
        name = 'SHAH SAFFRON',
        map = 'Cat',
        tax = 20,
        brutality = 0.5,
        cannons = { 'HORMUZ', 'FLYING CARPET', 'PALESTINE' }
    }
}
local kLeaderMaps = {
    'Eagle',
    'Bear',
    'Panda',
    'Moose',
    'Cat'
} -- the icon nodes of the leader HUDs are named 'Icon' + one of these

-- The castles. The game scene has the castle of every leader ('Castle_<map>'). At the start of the game the sides are chosen: the player
-- plays the leader that was chosen in the menu (State 'player_leader', Uncle Slam if the game scene is played without the menu) and the CPU plays
-- one of the others, picked at random. The castles of the rest are killed. The instance names of the castles of the sides are in the state
-- ('player_castle', 'cpu_castle') for all the scripts: use GetCastleName(side) (the side is 'player' or 'cpu'), the cannons are always
-- 'Player_Cannon_<n>' and 'Cpu_Cannon_<n>'.
local gHud = nil

local function GetCastleName(side)
    return State:GetValue(side == 'player' and 'player_castle' or 'cpu_castle', side == 'player' and 'Castle_Eagle' or 'Castle_Bear')
end

-- The side ('Player' or 'CPU', as in the events about the hits) of the castle with the instance name.
local function GetCastleRole(castle_name)
    if castle_name == GetCastleName('player') then
        return 'Player'
    elseif castle_name == GetCastleName('cpu') then
        return 'CPU'
    end
    return castle_name
end

local function ChooseSides(scene)
    local chosen = State:GetValue('player_leader', 'Eagle')
    local valid = false
    for _, map in ipairs(kLeaderMaps) do
        valid = valid or map == chosen
    end
    if not valid then
        chosen = 'Eagle'
    end
    local others = {}
    for _, map in ipairs(kLeaderMaps) do
        if map ~= chosen then
            table.insert(others, map)
        end
    end
    local opponent = others[util.Random(1, #others)]
    State:SetValue('player_castle', 'Castle_' .. chosen)
    State:SetValue('cpu_castle', 'Castle_' .. opponent)
    for _, map in ipairs(kLeaderMaps) do
        if map ~= chosen and map ~= opponent then
            local castle = scene:FindEntity('Castle_' .. map)
            if castle ~= nil then
                scene:KillEntity(castle)
            end
        end
    end
    Game:DebugPrint(string.format('Player: %s, CPU: %s', chosen, opponent))
end

local gHudText = {} -- the numbers that are shown at the moment in the player HUD, by node name
local gMarker = nil -- the selected cannon marker (a bobbing arrow above the selected cannon)
local gActiveIndex = 0 -- index (0 based) of the selected cannon
local gShots = {} -- shots taken by each cannon (by index)
local gHits = {} -- shots by each cannon that hit the enemy. Nothing hits yet, there is no hit detection.
local gDestroyed = {} -- the cannons of the player that have been destroyed, by index
local gFiredIndex = 0 -- the cannon that fired the last shot
local gAdvanceCannon = false -- a shot was fired: the next cannon in turn has the next turn of the player
local gPanel = nil -- the cannon details panel
local gTrace = nil -- the 'Shot Trace' entity: the last shot of the cannon slot in turn (a dotted path, a cross where it landed and the numbers of the shot)
local gGameOverScreen = nil -- the 'Game Over' entity: the dim, GAME OVER in blocky letters, the result, who won and PRESS ANY KEY (art/build_game_over.py)
local gGameOver = nil -- nil while the game goes on, else { winner = 'player' or 'cpu', timer = seconds until the screen comes, shown = true when it is there, since = seconds it has been there }
local kPassHoldTime = 0.7 -- the P key has to be held this long to pass the turn (a mispress doesn't ruin the turn)
local PassTurn -- the player passes the turn (defined below, called from Update)
local kPassGrace = 0.2 -- a release of the P key that is followed by a press within this long doesn't count (some systems send a release and a press for the key repeat)
local gPassHold = nil -- seconds that the P key has been held, nil when it isn't held
local gPassUp = nil -- seconds since the P key was released while the hold is still counted, nil while the key is down
local gHelpOpen = false -- the UI 'Help' (F1, art/build_help.py) is open: the match clock is stopped
local gSurrenderPrompt = false -- the UI 'Surrender' (art/build_surrender.py) is open: the buttons YES / NO and the keys Y / Enter / Escape (yes) and N (no) are all that work
local kMatchTime = 600.0 -- the length of the match in seconds: when the clock runs out the war ends in a truce (nobody wins)
local kMatchWarning = 30.0 -- the clock is red for the last seconds
local gMatchTime = 0.0 -- seconds left
local gMatchShown = nil -- the text of the clock now
local gMatchWarned = false -- the clock is red now
local kGameOverDelay = 3.2 -- the screen comes this long after the shot that killed the king has landed: the effect of the shot and the fanfare play first
local kGameOverKeyDelay = 0.7 -- the keys don't leave the screen before it has been there this long (a key that was held down for the aim)
local gLastShot = {} -- by cannon slot of the player: { points = { {x, y} ... }, angle =, charge =, wind = } of the last shot of the slot
local gShotInfo = nil -- the angle, the charge and the wind of the shot that is in the air
local kPanelAbove = 92.0 -- how far above the origin of the selected cannon the bottom edge of the panel is
local kCannonWidth = 32.0 -- the width of a cannon (sprite)
local kPanelMoveTime = 0.25 -- how long the panel takes to move to the selected cannon, seconds
local gPanelPlaced = false -- false until the panel has been put at the first selected cannon
local gGameRunning = false -- false until the first Update, the cannons are not in their places before that
local gPanelText = {} -- the text currently shown in each text line of the panel

-- The turns. The player takes the first shot, after it the CPU has a turn, then the player and so on. A turn is over when the
-- cannon ball of the shot has landed (the ball tells with a 'done' event) and the castles have had a moment to settle (tiles
-- that lost their support collapse, cannons fall).
--   'player'      the player selects a cannon, aims and fires. The marker and the cannon panel are shown.
--   'player_shot' the player's ball is in the air, no selection is shown
--   'cpu'         the CPU is doing its turn (the CPU entity: lua/SSCpuScript.lua), it has its own marker
--   'cpu_shot'    the ball of the CPU is in the air
--   'settle'      waiting a moment before the next turn, gNextTurn is the turn that comes next
local gTurn = 'player'
local gNextTurn = 'player'
local gTurnTimer = 0.0 -- seconds spent in the current state (shot states: for the time out), or time left (settle)
local kSettleTime = 1.5 -- how long to wait after the ball has landed before the next turn, seconds
local kShotTimeOut = 20.0 -- a shot that is not reported finished within this time is considered done
local gCpu = nil -- the CPU player entity

-- The tax rate as a text: whole numbers have no decimals (20), the half steps one (22.5, with the decimal separator that is given).
function FormatTax(tax, separator)
    if math.abs(tax - math.floor(tax + 0.5)) < 0.001 then
        return string.format('%d', math.floor(tax + 0.5))
    end
    return (string.format('%.1f', tax):gsub('%.', separator))
end

-- The meters of the unrest and the reputation in the player HUD (one table: the script is close to Lua's limit of 200 local variables).
-- Colour(good): a colour from green (good = 1) through yellow (0.5) to red (0) as {r, g, b}. Update(name, value, good): a meter ('Unrest' or 'Reputation'):
-- ten segments (nodes <name>0 .. <name>9; the tile 4 is a filled segment and the base colour tints it) and the percentage (the text node <name>Pct, if the
-- HUD has it). 'shown' is what is shown now by meter (the filled segments and the colour), so the segments are only touched when it changes.
local HudMeter = { green = { 0.30, 0.85, 0.40 }, yellow = { 0.98, 0.84, 0.20 }, red = { 0.95, 0.27, 0.22 }, shown = {} }
function HudMeter.Colour(good)
    good = math.max(0.0, math.min(1.0, good))
    local from, to, t = HudMeter.yellow, HudMeter.green, (good - 0.5) * 2.0
    if good < 0.5 then
        from, to, t = HudMeter.red, HudMeter.yellow, good * 2.0
    end
    return { from[1] + (to[1] - from[1]) * t, from[2] + (to[2] - from[2]) * t, from[3] + (to[3] - from[3]) * t }
end

-- max: the value of a full meter (100 by default), text: what the percentage text says (default: the value as a whole percent).
function HudMeter.Update(name, value, good, max, text)
    local filled = math.floor(value / (max or 100.0) * 10.0 + 0.5)
    local c = HudMeter.Colour(good)
    local key = string.format('%d %.2f %.2f %.2f', filled, c[1], c[2], c[3])
    local pct = gHud:FindNode(name .. 'Pct')
    if HudMeter.shown[name] ~= key then
        HudMeter.shown[name] = key
        for i = 0, 9 do
            local drawable = gHud:FindNode(name .. i):GetDrawable()
            if i < filled then
                drawable:SetUniform('kTileIndex', 4.0)
                drawable:SetUniform('kBaseColor', base.Color4f:new(c[1], c[2], c[3], 1.0))
            else
                drawable:SetUniform('kTileIndex', 0.0)
                drawable:SetUniform('kBaseColor', base.Color4f:new(1.0, 1.0, 1.0, 1.0))
            end
        end
        if pct ~= nil then
            pct:GetTextItem():SetColor(base.Color4f:new(c[1], c[2], c[3], 1.0))
        end
    end
    if pct ~= nil then
        text = text or string.format('%d%%', math.floor(value + 0.5))
        if text ~= gHudText[name .. 'Pct'] then
            pct:GetTextItem():SetText(text)
            gHudText[name .. 'Pct'] = text
        end
    end
end

-- Update the numbers of the player HUD (the gunpowder left, the money and the cannon balls). Only touches the text when it has changed.
local function UpdateHud()
    if gHud == nil then
        return
    end
    -- the numbers next to the icons of the player HUD. Money and cannon balls are dummies (they don't change yet).
    local function SetNumber(node_name, value, last)
        local text = string.format('%d', value)
        if text ~= gHudText[node_name] then
            gHud:FindNode(node_name):GetTextItem():SetText(text)
            gHudText[node_name] = text
        end
    end
    local eco = gEco.player
    SetNumber('Powder', math.floor(eco.powder + 0.5))
    SetNumber('Money', eco.money)
    SetNumber('Balls', eco.balls)
    -- the tax rate: a meter too (a full meter is the highest tax rate): a low tax is calm (green), a high one is angry (red)
    HudMeter.Update('Tax', eco.tax, 1.0 - eco.tax / Economy.kMaxTax, Economy.kMaxTax, FormatTax(eco.tax, '.') .. '%')
    -- the meters of the unrest and the reputation: the segments up to the value are filled and the colour of the filled ones goes from green (good)
    -- through yellow to red (bad); the percentage is next to the meter in the same colour. A high unrest is bad, a high reputation is good.
    HudMeter.Update('Unrest', eco.unrest, 1.0 - eco.unrest / 100.0)
    HudMeter.Update('Reputation', eco.reputation, eco.reputation / 100.0)
end

-- Show a line of text under the player HUD for a few seconds.
local function ShowNotice(text, r, g, b)
    if gHud == nil then
        return
    end
    local node = gHud:FindNode('Notice'):GetTextItem()
    node:SetText(text)
    node:SetColor(base.Color4f:new(r, g, b, 1.0))
    gNoticeShown = text
    gNoticeTimer = kNoticeTime
end

-- The leaders speak: a comment of a leader replaces the caption of its HUD (PLAYER / CPU) for a few seconds, so it looks like the character says it.
local kSpeechTime = 3.5
local kPlayerCaption = 'PLAYER' .. string.rep(' ', 30) .. 'F1 HELP' -- the caption of the player HUD: the way to the help
local kSpeechColour = { 1.0, 0.84, 0.25 }
local kCaptionColour = { 0.80, 0.84, 0.92 } -- the colour of the caption in art/build_leader_huds.py
local gSpeech = {} -- by side: { entity = the HUD, caption = the normal text, timer = seconds left, active = true when the caption is a comment }

local function Say(side, text)
    local speech = gSpeech[side]
    if speech == nil or speech.entity == nil then
        return
    end
    local item = speech.entity:FindNode('Caption'):GetTextItem()
    item:SetText(text)
    item:SetColor(base.Color4f:new(kSpeechColour[1], kSpeechColour[2], kSpeechColour[3], 1.0))
    speech.timer = kSpeechTime
    speech.active = true
end

local function UpdateSpeech(dt)
    for _, speech in pairs(gSpeech) do
        if speech.active then
            speech.timer = speech.timer - dt
            if speech.timer <= 0.0 then
                local item = speech.entity:FindNode('Caption'):GetTextItem()
                item:SetText(speech.caption)
                item:SetColor(base.Color4f:new(kCaptionColour[1], kCaptionColour[2], kCaptionColour[3], 1.0))
                speech.active = false
            end
        end
    end
end

-- The crowds of a side: the scene nodes are 'StrikeCrowd' and 'RevoltCrowd' for the player, 'CpuStrikeCrowd' and 'CpuRevoltCrowd' for the CPU.
local kCrowdKinds = {
    'StrikeCrowd',
    'RevoltCrowd'
}
local function GetCrowdName(side, kind)
    return (side == 'cpu' and 'Cpu' or '') .. kind
end

local function SetupCrowd(name)
    local entity = gScene:FindEntity(name)
    if entity == nil then
        return
    end
    local homes = {}
    for i = 1, entity:GetNumNodes() - 1 do
        local pos = entity:GetNode(i):GetTranslation()
        homes[i] = {
            x = pos.x,
            y = pos.y
        }
    end
    entity:SetVisible(false)
    gCrowds[name] = {
        entity = entity,
        homes = homes
    }
end

local function HideCrowds(side)
    for _, kind in ipairs(kCrowdKinds) do
        local crowd = gCrowds[GetCrowdName(side, kind)]
        if crowd ~= nil then
            crowd.entity:SetVisible(false)
        end
    end
end

-- Show a crowd in the yard of the castle of the side. The people start on the road, in front of the castle, and walk to their places.
local function ShowCrowd(side, kind)
    local crowd = gCrowds[GetCrowdName(side, kind)]
    if crowd == nil then
        return
    end
    local entity = crowd.entity
    entity:SetVisible(true)
    for i, home in ipairs(crowd.homes) do
        local node = entity:GetNode(i)
        node:SetTranslation(home.x * 0.3, home.y + kCrowdStartY)
        local delay = util.Random(0, 1000) / 1000.0 * kCrowdMaxDelay
        local walk = entity:CreateTranslationAnimation(node, glm.vec2:new(
                                                           home.x, home.y),
                                                       'EaseOutCubic',
                                                       'Absolute',
                                                       kCrowdWalkTime, delay)
        entity:PlayAnimation(walk)
    end
end

local ShowEventHeadline -- defined with the news below
local RefreshCaption   -- same

-- Collect the taxes of the side at the start of its turn. The economic model (economy.lua) decides what happened and the
-- game shows it: a notice and a crowd in the yard of the castle for a strike or a revolt. The player is told everything, of the CPU
-- only what is seen from the outside (no income, no money numbers).
local function CollectTaxes(side)
    local eco = gEco[side]
    local result = Economy.Evaluate(eco)
    Game:DebugPrint(string.format(
                        'Taxes (%s): tax %.1f%%, unrest %.1f, reputation %.0f, strike chance %.2f, revolt chance %.2f, roll %.2f: %s %s',
                        side, eco.tax, result.unrest, result.reputation,
                        result.strike_chance, result.revolt_chance, result.roll,
                        result.outcome, result.kind or ''))
    local name = gLeader[side] and gLeader[side].name or side:upper()
    local player = side == 'player'
    if result.outcome == 'revolt' then
        if player then
            ShowNotice(string.format('REVOLT! %d POWDER, %d BALLS STOLEN',
                                     result.loot, result.loot_balls), 1.0, 0.35,
                       0.3)
        else
            ShowNotice(name .. ': REBELS!', 1.0, 0.35, 0.3)
        end
        ShowCrowd(side, 'RevoltCrowd')
        Audio:PlaySoundEffect('revolt_start')
        ShowEventHeadline(side .. '_revolt', name, result.loot)
        gIncidentDay[side] = { kind = 'revolt', day = 1 }
    elseif result.outcome == 'strike' then
        if player then
            ShowNotice('STRIKE! NO TAXES', 1.0, 0.6, 0.25)
        else
            ShowNotice(name .. ': STRIKE!', 1.0, 0.6, 0.25)
        end
        ShowCrowd(side, 'StrikeCrowd')
        Audio:PlaySoundEffect('strike_start')
        ShowEventHeadline(side .. '_strike', name, FormatTax(eco.tax, ','))
        gIncidentDay[side] = { kind = 'strike', day = 1 }
    elseif result.outcome == 'ongoing' then
        -- the incident goes on: the crowd is still in the yard (it was not hidden)
        if gIncidentDay[side] ~= nil then
            gIncidentDay[side].day = gIncidentDay[side].day + 1
        end
        if player then
            if result.kind == 'revolt' then
                ShowNotice(string.format(
                               'REVOLT: -%d POWDER, -%d BALLS',
                               result.loot, result.loot_balls), 1.0, 0.35, 0.3)
            else
                ShowNotice('THE STRIKE GOES ON, NO TAXES', 1.0, 0.6, 0.25)
            end
        end
    else
        -- an income, the incident (if there was one) has just ended
        if result.ended then
            HideCrowds(side)
            ShowEventHeadline(side .. '_end', name)
            gIncidentDay[side] = nil
        end
        if player and result.income > 0 then
            Audio:PlaySoundEffect('income')
        end
        if player then
            if result.ended then
                ShowNotice(string.format('%s OVER, +%d TAX INCOME',
                                         string.upper(result.kind),
                                         result.income), 1.0, 0.84, 0.25)
            else
                ShowNotice(string.format('+%d TAX INCOME', result.income), 1.0,
                           0.84, 0.25)
            end
        end
    end
    RefreshCaption()
end

-- End the incident of the side with crowd control: the police clear the yard. It costs money and reputation and the people get angrier,
-- see the economy module. Returns true when it was done. The shop will have this as an item, the player has a key for it for now (C).
local function CrowdControl(side)
    local eco = gEco[side]
    local cc = Economy.CrowdControl(eco)
    local name = gLeader[side] and gLeader[side].name or side:upper()
    if not cc.ok then
        if side == 'player' then
            if cc.reason == 'no_money' then
                ShowNotice(string.format(
                               'NEED %d FOR CROWD CONTROL',
                               cc.money), 1.0, 0.35, 0.3)
            else
                ShowNotice('NO TROUBLE TO CONTROL', 0.9, 0.92, 0.95)
            end
        end
        return false
    end
    HideCrowds(side)
    if side == 'cpu' then
        Audio:PlaySoundEffect('crowd_control') -- the Office UI script plays it for the button of the player
    end
    ShowEventHeadline(side .. '_crowd', name)
    gIncidentDay[side] = nil
    RefreshCaption()
    if side == 'player' then
        ShowNotice(string.format('CROWD CONTROL: -%d, REP -%d',
                                 cc.money, cc.reputation), 0.9, 0.92, 0.95)
    end
    Game:DebugPrint(string.format(
                        'Crowd control (%s): -%d money, -%d reputation', side,
                        cc.money, cc.reputation))
    return true
end

-- Update the cannon details panel (a draft). Only touches the text when it has changed.
-- Show the leader of the castle in the leader HUD entity.
-- The width of a text in the pixel font: every character is as wide as the size, a space is half of it. The text boxes have to be
-- exactly as wide as the text, the engine stretches the text to the box.
local function GetTextWidth(text)
    local _, spaces = string.gsub(text, ' ', ' ')
    return (#text - spaces) * kNewsCharWidth + spaces * kNewsSpaceWidth
end

-- Put the headlines in the two text items: the first half in A, the second in B. The items start from the left end of the strip.
local function SetHeadlines(list)
    if gNews == nil then
        return
    end
    local half = math.ceil(#list / 2)
    local x = kNewsLeft
    for i, item in ipairs(gNews.items) do
        local parts = {}
        for k = (i - 1) * half + 1, math.min(#list, i * half) do
            table.insert(parts, list[k])
        end
        local text = table.concat(parts, kNewsSeparator) .. kNewsSeparator
        item.width = GetTextWidth(text)
        item.node:GetTextItem():SetText(text)
        item.node:SetSize(item.width, kNewsTextH)
        item.x = x
        x = x + item.width
    end
end

-- The headlines about the events of the economy: %s is the name of the leader, the tax rate (strikes of the player, a text: 22,5 has a comma, the pixel font has no point) or the
-- gunpowder that was stolen (revolts of the player). The news can only use the characters of the pixel font: letters, digits, comma, colon.
-- Only things that the whole country would know: the tax rate and the loot of the CPU are not told.
local kEventHeadlines = {
    player_strike = {
        'PEOPLE OF %s DOWN TOOLS OVER %s PERCENT TAX, TREASURY EMPTY',
        'STRIKE: %s WORKERS WALK OUT, NO TAXES THIS TURN',
        'NOBODY IS WORKING IN %s LAND, TAX RATE OF %s PERCENT BLAMED'
    },
    player_revolt = {
        'REBELS STORM THE YARD OF %s, %d GUNPOWDER STOLEN',
        'REVOLT: ANGRY MOB RAIDS THE POWDER STORE OF %s, %d GUNPOWDER GONE'
    },
    cpu_strike = {
        '%s FACES GENERAL STRIKE, SOURCES SAY NOBODY IS PAYING',
        'WORKERS OF %s DOWN TOOLS, TREASURY SAID TO BE EMPTY',
        'STRIKE: THE PEOPLE OF %s WALK OUT, BANNERS EVERYWHERE'
    },
    cpu_revolt = {
        'REBELS AT THE GATES OF %s, PALACE GUARDS NERVOUS',
        'REVOLT: ANGRY MOB MARCHES ON THE CASTLE OF %s'
    },
    -- the incident is over
    player_end = {
        'CALM RETURNS TO %s LAND, THE PEOPLE ARE BACK AT WORK',
        'PROTESTERS GO HOME IN %s LAND, TAXES FLOW AGAIN'
    },
    cpu_end = {
        'CALM RETURNS TO %s LAND, THE PEOPLE ARE BACK AT WORK',
        'PROTESTERS GO HOME IN %s LAND, TAXES FLOW AGAIN'
    },
    -- crowd control: the police clear the yard
    player_crowd = {
        'POLICE CLEAR THE PROTESTERS IN %s LAND, CRITICS CALL IT HEAVY HANDED',
        'RIOT POLICE END THE PROTEST OF %s PEOPLE, NOBODY IS HAPPY'
    },
    cpu_crowd = {
        'POLICE CLEAR THE PROTESTERS IN %s LAND, CRITICS CALL IT HEAVY HANDED',
        'RIOT POLICE END THE PROTEST OF %s PEOPLE, NOBODY IS HAPPY'
    }
}

-- Put a headline about an event first in the ticker. The ticker starts again from the left end of the strip so that it is the first
-- thing the player reads, followed by the usual headlines.
function ShowEventHeadline(kind, ...)
    local templates = kEventHeadlines[kind]
    local text = string.format(templates[util.Random(1, #templates)], ...)
    local list = {
        text
    }
    for _, headline in ipairs(kHeadlines) do
        table.insert(list, headline)
    end
    SetHeadlines(list)
end

-- Set the text of the caption.
local function SetCaption(text, colour)
    if gCaption == nil or gCaption.text == text then
        return
    end
    gCaption.text = text
    local width = GetTextWidth(text)
    gCaption.node:GetTextItem():SetText(text)
    gCaption.node:GetTextItem():SetColor(base.Color4f:new(colour[1], colour[2], colour[3], 1.0))
    gCaption.node:SetSize(width, kNewsTextH)
    gCaption.node:SetTranslation(gCaption.left + width * 0.5, gCaption.y + kNewsTextDy)
end

-- Show the incidents that are going on in the caption (or the normal caption if there are none).
function RefreshCaption()
    local list = {}
    for _, side in ipairs({ 'player', 'cpu' }) do
        local incident = gIncidentDay[side]
        if incident ~= nil then
            local name = gLeader[side] and gLeader[side].name or side:upper()
            table.insert(list, { text = string.format('%s DAY %d: %s', string.upper(incident.kind), incident.day, name), colour = kCaptionColours[incident.kind] })
        end
    end
    if #list == 0 then
        SetCaption(kCaptionDefault, kCaptionColours.default)
        return
    end
    local item = list[(gCaption and gCaption.index or 0) % #list + 1]
    SetCaption(item.text, item.colour)
end

local function SetupNews(scene)
    gNews = nil
    local banner = scene:FindEntity('NewsBanner')
    if banner == nil then
        return
    end
    local a, b = banner:FindNode('TickerA'), banner:FindNode('TickerB')
    if a == nil or b == nil then
        return
    end
    gNews = {
        items = {
            {
                node = a
            },
            {
                node = b
            }
        },
        y = a:GetTranslation().y
    }
    SetHeadlines(kHeadlines)
    gCaption = nil
    local caption = banner:FindNode('Caption')
    if caption ~= nil then
        -- the node is where the left end of the text goes
        local pos = caption:GetTranslation()
        gCaption = { node = caption, left = pos.x, y = pos.y, text = nil, index = 0, timer = 0.0 }
        RefreshCaption()
    end
end

-- Move the headlines: A and B scroll to the left, an item that has gone past the left end is put behind the other one.
local function UpdateNews(dt)
    if gNews == nil then
        return
    end
    if gCaption ~= nil and not gCaption.locked then
        gCaption.timer = gCaption.timer + dt
        if gCaption.timer >= kCaptionCycleTime then
            gCaption.timer = 0.0
            gCaption.index = gCaption.index + 1
            RefreshCaption()
        end
    end
    local total = gNews.items[1].width + gNews.items[2].width
    for _, item in ipairs(gNews.items) do
        item.x = item.x - kNewsSpeed * dt
        if item.x + item.width < kNewsLeft then
            item.x = item.x + total
        end
        item.node:SetTranslation(item.x + item.width * 0.5,
                                 gNews.y + kNewsTextDy)
    end
end

local function SetupLeaderHud(scene, hud_node_name, castle_node_name)
    local hud = scene:FindEntity(hud_node_name)
    local castle = scene:FindEntity(castle_node_name)
    if hud == nil or castle == nil then
        return
    end
    local leader = kLeaders[castle:GetClassName()]
    if leader == nil then
        return
    end
    hud:FindNode('Name'):GetTextItem():SetText(leader.name)
    local result = leader
    -- every leader has an icon node in the HUD, show the one of this leader. The engine plays the animation of the icon (the idle
    -- animation of the HUD entity runs the blink and the special move cycles of the material)
    for _, map in ipairs(kLeaderMaps) do
        hud:FindNode('Icon' .. map):GetDrawable():SetVisible(map == leader.map)
    end
    return result
end

-- A number as a roman numeral (1 .. 3999).
local function ToRoman(n)
    local result = ''
    for _, pair in ipairs({ { 1000, 'M' }, { 900, 'CM' }, { 500, 'D' }, { 400, 'CD' }, { 100, 'C' }, { 90, 'XC' }, { 50, 'L' }, { 40, 'XL' },
                            { 10, 'X' }, { 9, 'IX' }, { 5, 'V' }, { 4, 'IV' }, { 1, 'I' } }) do
        while n >= pair[1] do
            result = result .. pair[2]
            n = n - pair[1]
        end
    end
    return result
end

-- The name of a cannon of the player: the nickname that the leader has given it. The original cannon of the slot has just the nickname, the cannons
-- that were bought to replace it a roman numeral after it: LIBERTY, LIBERTY II, LIBERTY III ...
local function GetCannonName(index)
    local leader = gLeader.player
    local nickname = leader and leader.cannons and leader.cannons[index + 1]
    if nickname == nil then
        nickname = string.format('CANNON %d', index + 1)
    end
    local generation = gCannonGeneration[index] or 1
    if generation > 1 then
        return nickname .. ' ' .. ToRoman(generation)
    end
    return nickname
end

local kPanelTextColor = { 0.9, 0.92, 0.95 }
local kDestroyedColor = { 1.0, 0.35, 0.3 }
local gPanelDead = nil -- the panel shows a destroyed cannon (the icon of the destroyed cannon, the text DESTROYED)
local function UpdatePanel()
    if gPanel == nil then
        return
    end
    local dead = gActiveCannon == nil
    if gPanelDead ~= dead then
        gPanelDead = dead
        gPanel:FindNode('IconBase'):GetDrawable():SetVisible(not dead)
        gPanel:FindNode('IconBarrel'):GetDrawable():SetVisible(not dead)
        gPanel:FindNode('IconDestroyed'):GetDrawable():SetVisible(dead)
        local c = dead and kDestroyedColor or kPanelTextColor
        gPanel:FindNode('Angle'):GetTextItem():SetColor(base.Color4f:new(c[1], c[2], c[3], 1.0))
        -- (the message about buying a new cannon, in the Charge line, keeps the normal colour of the panel text)
        gPanel:FindNode('Charge'):GetTextItem():SetColor(base.Color4f:new(kPanelTextColor[1], kPanelTextColor[2], kPanelTextColor[3], 1.0))
        gPanelText = {}
    end
    -- the marker of the value in focus: just left of the Angle or the Charge line (nothing for a destroyed cannon)
    local focus = gPanel:FindNode('Focus')
    if focus ~= nil then
        local shown = dead and '' or '>'
        if gPanelText.Focus ~= shown then
            focus:GetTextItem():SetText(shown)
            gPanelText.Focus = shown
        end
        if not dead then
            local y = gPanel:FindNode(Controls.focus == 'angle' and 'Angle' or 'Charge'):GetTranslation().y
            if gPanelText.FocusY ~= y then
                focus:SetTranslation(96.0, y)
                gPanelText.FocusY = y
            end
        end
    end
    if dead then
        -- the player can buy a new cannon for the slot with the B key when the money is enough
        local lines = { Name = GetCannonName(gActiveIndex), Angle = 'DESTROYED', Charge = (gEco.player.money >= Economy.kCannonPrice) and 'HOLD B TO BUY' or '', Accuracy = '' }
        for name, text in pairs(lines) do
            if gPanelText[name] ~= text then
                gPanel:FindNode(name):GetTextItem():SetText(text)
                gPanelText[name] = text
            end
        end
        return
    end
    local shots = gShots[gActiveIndex] or 0
    local hits = gHits[gActiveIndex] or 0
    local accuracy = 'ACCURACY --'
    if shots > 0 then
        -- the panel has room for 'ACCURACY 100% (9/9)': with more shots it only shows the percentage
        local percent = math.floor(hits / shots * 100.0 + 0.5)
        if shots < 10 then
            accuracy = string.format('ACCURACY %d%% (%d/%d)', percent, hits, shots)
        else
            accuracy = string.format('ACCURACY %d%%', percent)
        end
    end
    local lines = {
        Name = GetCannonName(gActiveIndex),
        Angle = string.format('ANGLE %d', math.floor(gActiveCannon.angle + 0.5)),
        Charge = string.format('CHARGE %d', math.floor(
                                   gActiveCannon.charge * kPowderPerCharge + 0.5)),
        Accuracy = accuracy
    }
    for name, text in pairs(lines) do
        if gPanelText[name] ~= text then
            gPanel:FindNode(name):GetTextItem():SetText(text)
            gPanelText[name] = text
        end
    end
    -- the barrel of the cannon icon follows the aim, the icon always faces right
    gPanel:FindNode('IconPivot'):SetRotation(-math.rad(gActiveCannon.angle))
end

-- The origin of the cannon panel entity is the bottom left corner of the panel. When a cannon is selected the corner goes to
-- the left edge of the cannon, kPanelAbove units above the origin of the cannon (the origin of a cannon is at its bottom centre).
local kPanelWidth = 312.0    -- the width of the panel
local kPanelMaxRight = 410.0 -- the panel doesn't go further right than this: the mountain is there and the player wants to see it
local kPanelMinLeft = 8.0    -- and not off the screen at the left
-- The position of the slot in turn: the cannon or, when it has been destroyed, the cannon spot of the castle.
local function GetActivePosition()
    if gActiveCannon ~= nil then
        return gActiveCannon:GetNode(0):GetTranslation()
    end
    local x, y = GetSpotPosition('player', gActiveIndex)
    return { x = x or -1000.0, y = y or -1000.0 }
end

local function GetPanelTarget()
    local pos = GetActivePosition()
    local left = pos.x - kCannonWidth * 0.5
    if left + kPanelWidth > kPanelMaxRight then
        -- it would cover the mountain: the bottom right corner of the panel goes to the cannon instead (the panel opens to the left, over
        -- the castle and the sky), as far as there is room for it on the screen
        left = math.max(kPanelMinLeft, pos.x + kCannonWidth * 0.5 - kPanelWidth)
    end
    return left, pos.y - kPanelAbove
end

-- Move the panel to the selected cannon. The first call puts it right at the cannon. After that the engine moves it with a
-- translation animation, from wherever the panel is at that moment (also when the previous move hasn't finished yet).
local function MovePanelToSelection()
    -- the cannons are moved to their places by the map script when the game has begun: the first selection in BeginPlay
    -- sees them at their initial positions, so the panel is placed in the first Update
    if gPanel == nil or not gGameRunning then
        return
    end
    local target_x, target_y = GetPanelTarget()
    local root = gPanel:GetNode(0)
    if not gPanelPlaced then
        root:SetTranslation(target_x, target_y)
        gPanelPlaced = true
        return
    end
    local animation = gPanel:CreateTranslationAnimation(root, glm.vec2:new(
                                                            target_x, target_y),
                                                        'EaseOutCubic',
                                                        'Absolute',
                                                        kPanelMoveTime, 0.0)
    gPanel:PlayAnimation(animation)
end

-- Change the load of the cannon. The load is only the player's own choice: it is not limited by the gunpowder that is left. A load that the
-- gunpowder doesn't cover is a dud when the cannon is fired (FireActiveCannon) and the player has to lower the load or buy more gunpowder.
-- The load is in whole units of gunpowder (a step of 1 / kPowderPerCharge): the number in the panel and in the HUD is then exactly what the shot uses
-- (a load of 0.93 showed as 9 but used 9.3 units, so the cannon didn't fire with 9 units of gunpowder).
local gLoadRaw = 1.0 -- the load while a key is held down, not rounded: the rounded load changes by less than a step in a frame
local function SetLoad(cannon, charge)
    local units = math.floor(charge * kPowderPerCharge + 0.5)
    CallMethod(cannon, 'SetCharge', math.max(kMinCharge, math.min(kMaxCharge, units / kPowderPerCharge)))
end

-- Aim and load go in exact steps: a key press changes the aim by one degree or the load by one unit of gunpowder at once, and holding the key repeats
-- the steps after a short delay (faster when it has been held for a while). So a short tap is always exactly one step.
local kRepeatDelay = 0.4 -- seconds that the key is held before the steps repeat
local kRepeatFast = 1.4 -- ... and after this long the steps come faster
local kAimInterval, kAimIntervalFast = 0.05, 0.025 -- seconds between the steps of the aim (degrees)
local kLoadInterval, kLoadIntervalFast = 0.1, 0.05 -- seconds between the steps of the load (units of gunpowder)
local gRepeatAim = { held = 0.0, acc = 0.0 }
local gRepeatLoad = { held = 0.0, acc = 0.0 }

local function StepAim(direction)
    if gActiveCannon == nil then
        return
    end
    -- the cannon script clamps the angle to its limits
    CallMethod(gActiveCannon, 'SetAimAngle', math.floor(gActiveCannon.angle + 0.5) + direction)
end

local function StepLoad(direction)
    if gActiveCannon == nil then
        return
    end
    local units = math.floor(gLoadRaw * kPowderPerCharge + 0.5) + direction
    gLoadRaw = math.max(kMinCharge, math.min(kMaxCharge, units / kPowderPerCharge))
    SetLoad(gActiveCannon, gLoadRaw)
end

-- The repeat of the steps while a key is held (direction: 1, -1, or 0 when no key or both keys are down).
local function RepeatSteps(state, direction, dt, interval, interval_fast, step)
    if direction == 0.0 then
        state.held, state.acc = 0.0, 0.0
        return
    end
    local before = state.held
    state.held = state.held + dt
    if state.held < kRepeatDelay then
        return
    end
    local every = (state.held >= kRepeatFast) and interval_fast or interval
    if before < kRepeatDelay then
        state.acc = every -- the first repeat comes when the delay is over
    else
        state.acc = state.acc + dt
    end
    while state.acc >= every do
        state.acc = state.acc - every
        step(direction)
    end
end

-- Keep the marker on the selected cannon.
local function UpdateMarker()
    if gMarker == nil then
        return
    end
    -- the marker root sits on the cannon. The arrow is on the skin node, above the root, and the idle animation of the
    -- marker entity (in the engine) moves it up and down.
    local pos = GetActivePosition()
    gMarker:GetNode(0):SetTranslation(pos.x, pos.y)
end

local SelectCannon

-- The last shot of a cannon slot: a dotted line along the path of the ball (kTraceDots dots at the most), a cross at the landing point and the wind that
-- was blowing as a text at the top of the path (the cannon itself remembers the angle and the charge), so that the player can see what to change this time.
local kTraceDots = 120
local kTraceOff = -600.0
-- The places of the HUDs (x0, y0, x1, y1) that the text of the wind has to stay away from: the player HUD, the conditions (wind and match clock), the CPU HUD,
-- the cannon panel and the news banner.
local kHudRects = { { 0, 0, 335, 295 }, { 385, 0, 640, 125 }, { 695, 0, 1024, 90 }, { 40, 312, 360, 440 }, { 0, 672, 1024, 768 } }
local function TextOverHud(x, y)
    for _, r in ipairs(kHudRects) do
        if x + 60.0 > r[1] and x - 60.0 < r[3] and y + 34.0 > r[2] and y - 12.0 < r[4] then
            return true
        end
    end
    return false
end
local function ShowTrace(slot)
    if gTrace == nil then
        return
    end
    local shot = slot ~= nil and gLastShot[slot] or nil
    if shot == nil or #shot.points < 2 then
        gTrace:SetVisible(false)
        return
    end
    local points = shot.points
    local step = math.max(1, math.ceil(#points / kTraceDots))
    local used = 0
    for i = 1, #points - 1, step do
        used = used + 1
        gTrace:FindNode('Dot' .. (used - 1)):SetTranslation(points[i][1], points[i][2])
    end
    for i = used, kTraceDots - 1 do
        gTrace:FindNode('Dot' .. i):SetTranslation(kTraceOff, kTraceOff)
    end
    local last = points[#points]
    gTrace:FindNode('Mark'):SetTranslation(last[1], last[2])
    -- the wind of the shot as a text above the highest point of the path that has room for it: the text is not drawn over the HUDs (the path itself
    -- goes under them) or over the edges of the screen
    local best_x, best_y = nil, nil
    for _, p in ipairs(points) do
        local x = math.max(70.0, math.min(954.0, p[1]))
        local y = p[2] - 38.0
        local free = y >= 14.0 and not TextOverHud(x, y)
        if free and (best_y == nil or y < best_y) then
            best_x, best_y = x, y
        end
    end
    if best_x == nil then
        -- the whole path is under the HUDs: look for a free place near where the ball landed (up and to the sides), else just above the landing point
        for _, dy in ipairs({ 38.0, 70.0, 110.0, 160.0, 220.0 }) do
            for _, dx in ipairs({ 0.0, -70.0, 70.0, -140.0, 140.0, -210.0, 210.0 }) do
                local x = math.max(70.0, math.min(954.0, last[1] + dx))
                local y = last[2] - dy
                if best_x == nil and y >= 14.0 and not TextOverHud(x, y) then
                    best_x, best_y = x, y
                end
            end
        end
    end
    if best_x == nil then
        best_x, best_y = math.max(70.0, math.min(954.0, last[1])), math.max(14.0, last[2] - 38.0)
    end
    -- the text and its outline (8 dark copies a pixel off, the engine has no outline for text)
    gTrace:FindNode('Wind'):SetTranslation(best_x, best_y)
    for i, d in ipairs({ { -1, -1 }, { 0, -1 }, { 1, -1 }, { -1, 0 }, { 1, 0 }, { -1, 1 }, { 0, 1 }, { 1, 1 } }) do
        gTrace:FindNode('WindO' .. (i - 1)):SetTranslation(best_x + d[1], best_y + d[2])
    end
    -- under the text an arrow (not animated) that shows the direction of the wind, in the colours of the wind indicator: the player shoots to the right, so
    -- a wind to the right is a tail wind (green), a wind to the left is a head wind (orange, red when it's strong)
    local wind = shot.wind == 0 and 'NO WIND' or string.format('WIND %d', math.abs(shot.wind))
    local pivot = gTrace:FindNode('ArrowPivot')
    local arrow = gTrace:FindNode('Arrow'):GetDrawable()
    if shot.wind == 0 then
        arrow:SetVisible(false)
        pivot:SetTranslation(kTraceOff, kTraceOff)
    else
        arrow:SetActiveTextureMap(shot.wind > 0 and 'Green' or (-shot.wind >= kStrongWind and 'Red' or 'Orange'))
        arrow:SetVisible(true)
        pivot:SetRotation(shot.wind > 0 and 0.0 or math.pi)
        pivot:SetTranslation(best_x, best_y + 20.0)
    end
    gTrace:FindNode('Wind'):GetTextItem():SetText(wind)
    for i = 0, 7 do
        gTrace:FindNode('WindO' .. i):GetTextItem():SetText(wind)
    end
    gTrace:SetVisible(true)
end

-- Show or hide the selection of the player (the marker and the cannon panel).
local function ShowSelection(visible)
    if visible then
        ShowTrace(gActiveIndex)
    elseif gTrace ~= nil then
        gTrace:SetVisible(false)
    end
    if gMarker ~= nil then
        gMarker:SetVisible(visible)
    end
    if gPanel ~= nil then
        gPanel:SetVisible(visible)
    end
end

-- The cannon of the player was destroyed. The slot keeps its turn in the rotation, with nothing to fire.
local function DestroyCannon(index)
    gDestroyed[index] = true
    gLastShot[index] = nil -- the player has to calibrate the new cannon from scratch
    if gActiveIndex == index then
        gActiveCannon = nil
    end
end

-- Select the slot in turn. The cannon is nil when the cannon of the slot has been destroyed (the marker and the panel show the empty spot).
function SelectCannon(index)
    local cannon = gScene:FindEntity('Player_Cannon_' .. index)
    if cannon ~= nil and (cannon:HasBeenKilled() or gDestroyed[index]) then
        cannon = nil
    end
    gActiveIndex = index
    gActiveCannon = cannon
    Controls.focus = 'angle' -- every cannon and every turn starts with the angle in focus
    UpdateMarker()
    UpdatePanel()
    MovePanelToSelection()
    if cannon ~= nil then
        SetLoad(cannon, cannon.charge)
        gLoadRaw = cannon.charge
    end
    if gTurn == 'player' then
        ShowTrace(index)
    end
    UpdateHud()
    Game:DebugPrint('Selected cannon slot ' .. index)
end
-- You're free to delete functions that you don't need.

-- Called when the game is first loaded.
-- This is the place where you might want to load some
-- previous/initial game state.
function LoadGame()
    Game:DebugPrint('LoadGame called.')
    -- the map is 1024 x 768 units, the map origin (top left) is at the scene origin.
    Game:SetViewport(0, 0, 1024, 768)
    Camera.SetViewport(base.FRect:new(0.0, 0.0, 1024.0, 768.0))
    return true
end

-- Called after the game has been loaded and the game can
-- be started. This is likely the place where the first
-- game content is shown, such as a main menu.
function StartGame()
    Game:DebugPrint('StartGame called')
    -- the game starts with the main menu, the menu script starts the game scene when the player chooses a leader and presses PLAY
    Game:Play('Menu Scene')
end

-- Called before the application exist.
-- This is the last chance to persist any state that should
-- be restored on next game run.
function SaveGame()
    Game:DebugPrint('SaveGame called')
end

-- Called when the game play should stop, i.e. the application
-- is about to exit.
function StopGame()
    Game:DebugPrint('StopGame called')
end

-- The wind. It is new for every turn (the player's and the CPU's): a level from -kWindMaxLevel (blowing to the left) to kWindMaxLevel (to the
-- right). The cannon balls feel it as a sideways acceleration of level * kWindPerLevel units per second squared: the ball script reads it
-- from the game state (State 'wind'). The indicator (entity 'Wind Indicator', art/build_wind.py) shows it with chevrons and a number.
local kWindMaxLevel = 10
local kWindPerLevel = 5.0 -- (9.0 was too much: with the finer charge steps it took about 6 steps to counter the top wind) at level 10 the push is 50 units/s/s: a high lob of 2.7 s is carried about 180 units, about 3 steps of charge
local gWindLevel = 0
local gWindIndicator = nil

-- The indicator shows the wind of the turn with an arrow that points in the direction that the wind blows to on the screen, and the strength
-- as a number. The arrow is a child of the node ArrowPivot and points to the right in its own space, the pivot is turned half a circle for a
-- wind to the left (the idle animation of the entity moves the arrow along its x axis, so it moves the way the wind blows). The colour of
-- the arrow tells what the wind does to the shot of the side that takes the turn: green for a tail wind (it blows in the direction of the
-- shot, the player shoots to the right and the CPU to the left), orange for a head wind and red for a strong head wind. No wind, no arrow.
local gWindShooter = 'player' -- whose turn the indicator shows the wind for
local gWindRotation = 0.0     -- the rotation of the pivot of the arrow: 0 points to the right, pi to the left. It's set in every update
local function UpdateWindIndicator(shooter)
    gWindShooter = shooter
    if gWindIndicator == nil then
        return
    end
    local direction = gWindLevel > 0 and 1 or -1                 -- to the right on the screen: 1
    local shot_direction = shooter == 'cpu' and -1 or 1
    local arrow = gWindIndicator:FindNode('Arrow'):GetDrawable()
    arrow:SetVisible(gWindLevel ~= 0)
    if gWindLevel ~= 0 then
        local colour = 'Green'
        if direction ~= shot_direction then
            colour = math.abs(gWindLevel) >= kStrongWind and 'Red' or 'Orange'
        end
        arrow:SetActiveTextureMap(colour)
        gWindRotation = direction > 0 and 0.0 or math.pi
    end
    gWindIndicator:FindNode('WindValue'):GetTextItem():SetText(string.format('%d', math.abs(gWindLevel)))
end

-- A new random wind for the turn of the shooter ('player' or 'cpu'). Returns the acceleration of the wind (units per second squared,
-- positive blows to the right).
local function NewWind(shooter)
    gWindLevel = util.Random(-kWindMaxLevel, kWindMaxLevel)
    State:SetValue('wind', gWindLevel * kWindPerLevel)
    UpdateWindIndicator(shooter)
    Game:DebugPrint('Wind level ' .. gWindLevel)
    return gWindLevel * kWindPerLevel
end

local StartCpuTurn

-- The office (the shop). The UI 'Office' (art/build_shop.py) has the money, the tax rate spin box, a row for every item with the price and a BUY button. The buttons are
-- enabled when the player can afford the item.
-- The cannons of a side are the entities Player_Cannon_0 .. 2 / Cpu_Cannon_0 .. 2, in the cannon spots (marker nodes) of the castle. This is the
-- same table as in the map script (the cannons are numbered from the left). The front spot of the castle on the right is mirrored.
local kCannonSpots = {
    player = { 'cannon_L1_left', 'cannon_L1_right', 'cannon_front' },
    cpu    = { 'cannon_front', 'cannon_L1_left', 'cannon_L1_right' }
}
local kCannonClasses = { player = 'Left Cannon', cpu = 'Right Cannon' }
local function GetCannonEntityName(side, index)
    return (side == 'player' and 'Player_Cannon_' or 'Cpu_Cannon_') .. index
end

local function GetCastle(side)
    return gScene and gScene:FindEntity(GetCastleName(side))
end

-- The position of the cannon spot (a marker node of the castle) of the slot in the scene, nil if the castle has no such spot.
function GetSpotPosition(side, index)
    local castle = GetCastle(side)
    if castle == nil then
        return nil
    end
    local spot_name = kCannonSpots[side][index + 1]
    local spot = spot_name and castle:FindNode(spot_name)
    if spot == nil then
        return nil
    end
    local root = castle:GetNode(0):GetTranslation()
    local pos = spot:GetTranslation()
    local x = (spot_name == 'cannon_front' and side == 'cpu') and -pos.x or pos.x
    return root.x + x, root.y + pos.y
end

-- The free cannon spots of a side: the ones where there is no cannon and where a cannon can stand (a spot on the roof is only usable
-- if there is a tile under it). A list of tables { index = , x = , y = } (the position in the scene).
local function GetFreeCannonSlots(side)
    local list = {}
    local castle = GetCastle(side)
    if castle == nil then
        return list
    end
    local root = castle:GetNode(0):GetTranslation()
    for i = 0, kNumCannons - 1 do
        local cannon = gScene:FindEntity(GetCannonEntityName(side, i))
        if cannon == nil or cannon:HasBeenKilled() then
            local px, py = GetSpotPosition(side, i)
            if px ~= nil and CallMethod(castle, 'IsSlotUsable', px, py) then
                table.insert(list, { index = i, x = px, y = py })
            end
        end
    end
    return list
end

local gPendingSelect = nil -- the index of a cannon that the player has just bought, to be selected in the next update

-- Buy a cannon for the side: it's put in the cannon slot that is in turn if that one is empty (and a cannon can stand there), else in the next empty
-- slot in the rotation. Returns true if it was bought.
local function BuyCannon(side)
    local slots = GetFreeCannonSlots(side)
    if #slots == 0 then
        return false
    end
    if not Economy.BuyCannon(gEco[side]).ok then
        return false
    end
    local slot = nil
    local first = side == 'player' and gActiveIndex or gCpuSlot
    for i = 0, kNumCannons - 1 do
        local index = (first + i) % kNumCannons
        for _, candidate in ipairs(slots) do
            if candidate.index == index and slot == nil then
                slot = candidate
            end
        end
    end
    gScene:SpawnEntity(kCannonClasses[side], {
        name = GetCannonEntityName(side, slot.index),
        pos = glm.vec2:new(slot.x, slot.y),
        layer = 1
    })
    if side == 'player' then
        gDestroyed[slot.index] = nil
        gCannonGeneration[slot.index] = (gCannonGeneration[slot.index] or 1) + 1
        gShots[slot.index] = nil
        gHits[slot.index] = nil
        if slot.index == gActiveIndex then
            gPendingSelect = slot.index -- the new cannon is in turn: it is selected when it's there (the next update)
        end
    end
    return true
end

-- The damage of the castle of the side: the sum of the damage levels of its tiles (the castle script counts a destroyed tile as level 3).
-- The repair costs Economy.kRepairPerPoint for each point. Returns the points and the castle entity.
local function GetCastleDamage(side)
    local castle = gScene and gScene:FindEntity(GetCastleName(side))
    if castle == nil then
        return 0, nil
    end
    local damage = CallMethod(castle, 'GetDamage')
    return damage and damage.points or 0, castle
end

-- The king of a side lives in the king slot of its castle (the marker node king_spot is where his feet are). The 'King' entity (lua/SSKingScript.lua)
-- shows the leader of the castle as a king.
local function SetupKing(side)
    local king = gScene:FindEntity(side == 'player' and 'PlayerKing' or 'CpuKing')
    local castle = GetCastle(side)
    if king == nil or castle == nil then
        return
    end
    local spot = castle:FindNode('king_spot')
    if spot ~= nil then
        local root = castle:GetNode(0):GetTranslation()
        local pos = spot:GetTranslation()
        king:GetNode(0):SetTranslation(root.x + pos.x, root.y + pos.y)
    end
    if gLeader[side] ~= nil then
        CallMethod(king, 'SetLeader', gLeader[side].map)
    end
end

-- What the shot that is in the air has done so far: the tiles that collapsed (and where the ball hit), the cannons that were destroyed (and where), the
-- king. When the ball is gone the game shows the effect of the biggest thing (Effects.Pick).
local gShot = { tiles = 0, cannons = 0, king = false }
local gShake = { rumble_seen = 0.0 } -- the last crumble of the mountain that was shown
-- The screen shake of a big hit: Camera.Shake in 'jitter' mode (it only gives the shaken viewport) with its offset applied to the camera position, not the viewport:
-- the news banner is in camera space and stays still (the broadcast is from far away) while the world shakes.
function gShake.Screen(amp, time)
    -- (0, 0) stops the shake: the screen is still (the noise of the broadcast, see nuke.lua)
    Camera.Shake(glm.vec2:new(amp, amp), time, 0, 'jitter')
end
local gDelayedSounds = {} -- sounds that are played after a delay: { time = seconds left, name = audio graph }
local function ResetShot()
    gShot = { tiles = 0, cannons = 0, king = false }
end

-- A cannon was destroyed by the shot (a hit or the fall of a roof): remember where it was.
local function CountCannon(name)
    gShot.cannons = gShot.cannons + 1
    local cannon = name and gScene:FindEntity(name)
    if cannon ~= nil then
        local pos = cannon:GetNode(0):GetTranslation()
        gShot.cannon_x, gShot.cannon_y = pos.x, pos.y
    end
end

-- The shot is over: show the effect of what it did. The side is the shooter: his leader gives the line under the word.
-- The shooting stars of the night: now and then (every 6 - 16 seconds) a streak (the entity 'Shooting Star') flies across the sky at the top of the screen.
-- One table (Lua's limit of locals).
local NightSky = { timer = 4.0 }
function NightSky.Update(dt)
    if gScene == nil or State:GetValue('time_of_day', 'day') ~= 'night' then
        return
    end
    NightSky.timer = NightSky.timer - dt
    if NightSky.timer > 0.0 then
        return
    end
    NightSky.timer = util.Random(6, 16) + 0.0
    if ClassLib:FindEntityClass('Shooting Star') == nil then
        return
    end
    local from_left = util.Random(0, 1) == 0
    local x = from_left and util.Random(40, 560) or util.Random(460, 980)
    local y = util.Random(25, 200)
    local angle = math.rad(util.Random(16, 40))
    local dx = (from_left and 1.0 or -1.0) * math.cos(angle)
    local dy = math.sin(angle)
    local star = gScene:SpawnEntity('Shooting Star', { pos = glm.vec2:new(x, y), layer = 0 }) -- (the render layer of the background: behind the mountains)
    if star ~= nil then
        CallMethod(star, 'Setup', x + 0.0, y + 0.0, dx, dy, util.Random(520, 760) + 0.0, util.Random(8, 14) / 10.0, util.Random(8, 13) / 10.0)
    end
end

-- The birds of the day (in the NightSky table: Lua's limit of locals): now and then (every 25 - 50 seconds) a small flock (the entity 'Bird Flock') flaps across the sky in the
-- background, in the direction of the wind and a little faster when it blows hard: the day counterpart of the shooting star.
NightSky.day_timer = 12.0
function NightSky.UpdateDay(dt)
    if gScene == nil or State:GetValue('time_of_day', 'day') == 'night' then
        return
    end
    NightSky.day_timer = NightSky.day_timer - dt
    if NightSky.day_timer > 0.0 then
        return
    end
    NightSky.day_timer = util.Random(25, 50) + 0.0
    if ClassLib:FindEntityClass('Bird Flock') == nil then
        return
    end
    local wind = State:GetValue('wind', 0.0)
    local dir = (wind > 0.5) and 1.0 or ((wind < -0.5) and -1.0 or ((util.Random(0, 1) == 0) and 1.0 or -1.0))
    local flock = gScene:SpawnEntity('Bird Flock', { pos = glm.vec2:new(0.0, 0.0), layer = 0 })  -- (the render layer of the background: behind the mountains)
    if flock ~= nil then
        local size = util.Random(65, 105) / 100.0
        CallMethod(flock, 'Setup', util.Random(110, 250) + 0.0, dir, 55.0 + math.min(45.0, math.abs(wind)) + util.Random(0, 20), util.Random(3, 7), size)
    end
end

-- The marker at the top edge of the screen: while a cannon ball is above the visible area (its y is negative) a gold arrow that points down travels along the top
-- edge, on top of the HUDs, at the x position of the ball. The ball script publishes 'ball_x' and 'ball_y' in the game state. One table (Lua's limit of locals).
local BallMarker = { entity = nil, shown = false, y = 112.0, margin = 24.0 }
function BallMarker.Update()
    if BallMarker.entity == nil then
        return
    end
    local ball_y = State:GetValue('ball_y', 100000.0)
    local above = (gTurn == 'player_shot' or gTurn == 'cpu_shot') and ball_y < 0.0
    if above then
        local x = math.max(BallMarker.margin, math.min(1024.0 - BallMarker.margin, State:GetValue('ball_x', 512.0)))
        BallMarker.entity:GetNode(0):SetTranslation(x, BallMarker.y)
    end
    if above ~= BallMarker.shown then
        BallMarker.shown = above
        BallMarker.entity:SetVisible(above)
    end
end

-- The reputation follows how the war goes: after a shot the shooter gains reputation for a hit on the enemy castle (more for a big hit: a cannon or at
-- least 4 tiles) and loses it for a miss (the ball landed on the ground, the mountain or its own castle). One table: the script is near Lua's limit of locals.
local ShotRep = { hit = 3.0, big = 5.0, miss = -4.0, big_tiles = 4 }
function ShotRep.Apply(side, stats)
    local eco = gEco[side]
    if eco == nil or stats.king then
        return
    end
    local delta = ShotRep.miss
    if stats.hit then
        delta = (stats.cannons > 0 or stats.tiles >= ShotRep.big_tiles) and ShotRep.big or ShotRep.hit
    end
    local before = eco.reputation
    eco.reputation = math.max(0.0, math.min(100.0, eco.reputation + delta))
    Game:DebugPrint(string.format('Reputation (%s): %+.0f (%s), now %.0f', side, eco.reputation - before, stats.hit and 'hit' or 'miss', eco.reputation))
    if side == 'player' then
        if stats.hit then
            ShowNotice(string.format('GOOD HIT: REPUTATION +%d', math.floor(eco.reputation - before + 0.5)), 0.45, 0.9, 0.5)
        else
            ShowNotice(string.format('MISS: REPUTATION -%d', math.floor(before - eco.reputation + 0.5)), 1.0, 0.45, 0.35)
        end
        UpdateHud()
    end
end

local function ResolveShot(side)
    local stats = gShot
    ResetShot()
    ShotRep.Apply(side, stats)
    local effect = Effects.Pick(stats, gLeader[side] and gLeader[side].map)
    if effect == nil then
        return
    end
    local x, y = stats.x or 512.0, (stats.y or 300.0) - 20.0
    if effect.place == 'cannon' and stats.cannon_x ~= nil then
        x, y = stats.cannon_x, stats.cannon_y - 50.0
    elseif effect.place == 'centre' then
        x, y = 512.0, 300.0
    end
    x = math.max(170.0, math.min(854.0, x)) -- keep the text on the screen
    y = math.max(140.0, math.min(600.0, y))
    local entity = gScene:SpawnEntity('Hit Effect', { pos = glm.vec2:new(x, y), layer = 2 })
    if entity ~= nil then
        CallMethod(entity, 'Setup', effect.word, effect.colour[1], effect.colour[2], effect.colour[3], effect.scale, effect.hold, effect.count)
    end
    if effect.line ~= '' then
        Say(side, effect.line) -- the leader says it: the caption of its HUD
    end
    if effect.shake.amp > 0 then
        gShake.Screen(effect.shake.amp, effect.shake.time)
    end
    if effect.sound ~= nil then
        Audio:PlaySoundEffect(effect.sound)
    end
    if effect.stinger ~= nil then
        -- the signature stinger of the leader, a moment after the sound of the effect
        table.insert(gDelayedSounds, { time = effect.stinger_delay, name = effect.stinger })
    end
    Game:DebugPrint(string.format('Effect: %s %s %d %s', effect.kind, effect.word, effect.count, effect.line))
end

-- A landslide on the mountain: the whole screen shakes hard, the text RUMBLE RUMBLE slams in over the place where it started (State 'crumble_x', 'crumble_y': the
-- tiles that fell, their top) and the mountain rumbles.
function ShowRumble()
    local rumble = Effects.kRumble
    local x = math.max(190.0, math.min(834.0, State:GetValue('crumble_x', 512.0)))
    local y = math.max(150.0, math.min(480.0, State:GetValue('crumble_y', 300.0) - 20.0))
    local entity = gScene:SpawnEntity('Hit Effect', { pos = glm.vec2:new(x, y), layer = 2 })
    if entity ~= nil then
        CallMethod(entity, 'Setup', rumble.word, rumble.colour[1], rumble.colour[2], rumble.colour[3], rumble.scale, rumble.hold, 0)
    end
    gShake.Screen(rumble.shake.amp, rumble.shake.time)
    Audio:PlaySoundEffect(rumble.sound)
    Game:DebugPrint(string.format('Rumble: %d tiles', State:GetValue('crumble_tiles', 0.0)))
end

-- The big red button of the Office: the third press launches the nuclear solution (lua/nuke.lua): the Office closes, a bomb falls on the castle of the opponent and
-- another one on the castle of the player, a huge explosion fills the screen, the picture is cut (noise) and after a few seconds the main menu is shown.
function LaunchNuke()
    if gTurn ~= 'player' or Nuke.IsActive() then
        return
    end
    if gShopOpen then
        Game:CloseUI(0)
    end
    gAimUp, gAimDown, gLoadUp, gLoadDown = false, false, false, false
    gPassHold, gPassUp = nil, nil
    Controls.buy, Controls.locked = nil, nil
    gTurn = 'nuke'
    ShowSelection(false)
    Nuke.Start(gScene, {
        player_castle = GetCastleName('player'),
        cpu_castle = GetCastleName('cpu'),
        shake = function(amp, time)
            gShake.Screen(amp, time)
        end,
        -- when the picture is cut the caption of the news banner says so (it stays: the incidents don't change it any more)
        caption = function(text)
            if gCaption ~= nil then
                gCaption.locked = true
                SetCaption(text, { 1.0, 0.45, 0.38 })
            end
        end,
        done = function() LeaveGameOver() end,
    })
end

-- A press of the big red button.
function PressNuke()
    if Nuke.IsActive() then
        return
    end
    Nuke.clicks = Nuke.clicks + 1
    if Nuke.clicks >= 3 then
        LaunchNuke()
    elseif gShopUI ~= nil then
        gShopUI:FindWidgetByName('nuke'):SetText(Nuke.ButtonText())
    end
end

local function RefreshShop()
    if gShopUI == nil then
        return
    end
    local eco = gEco.player
    local function Set(widget_name, text)
        gShopUI:FindWidgetByName(widget_name):SetText(text)
    end
    local function Enable(widget_name, on)
        gShopUI:FindWidgetByName(widget_name):Enable(on)
    end
    Set('money', string.format('MONEY %d', eco.money))
    local nuke_button = gShopUI:FindWidgetByName('nuke')
    if nuke_button ~= nil then
        nuke_button:SetText(Nuke.ButtonText())
    end
    gShopUI:FindWidgetByName('tax'):SetValue(eco.tax + 0.0)
    Set('name_powder', string.format('GUNPOWDER +%d', Economy.kShopItems.powder.amount))
    for _, item in ipairs({ 'powder', 'balls' }) do
        local price = Economy.kShopItems[item].price
        Set('price_' .. item, string.format('%d', price))
        Enable('buy_' .. item, eco.money >= price)
    end
    -- a repair fixes a chunk of the damage of the castle (the price is for the chunk), there has to be some damage
    local points = GetCastleDamage('player')
    if points > 0 then
        local price = Economy.GetRepairPrice(Economy.GetRepairChunk(points))
        Set('price_repair', string.format('%d', price))
        Enable('buy_repair', eco.money >= price)
    else
        Set('price_repair', '--')
        Enable('buy_repair', false)
    end
    -- a new cannon, if there is a free spot for it
    if #GetFreeCannonSlots('player') > 0 then
        Set('price_cannon', string.format('%d', Economy.kCannonPrice))
        Enable('buy_cannon', eco.money >= Economy.kCannonPrice)
    else
        Set('price_cannon', '--')
        Enable('buy_cannon', false)
    end
    -- crowd control costs money and reputation and there has to be something to control
    local money, reputation = Economy.GetCrowdControlPrice(eco)
    if money ~= nil then
        Set('price_crowd', string.format('%d', money))
        Enable('buy_crowd', eco.money >= money)
    else
        Set('price_crowd', '--')
        Enable('buy_crowd', false)
    end
end

local function OpenShop()
    if gShopOpen or gTurn ~= 'player' then
        return
    end
    gShopOpen = true
    gAimUp, gAimDown, gLoadUp, gLoadDown = false, false, false, false
    Game:OpenUI('Office')
end

local function CloseShop()
    if not gShopOpen then
        return
    end
    Game:CloseUI(0)
end

-- Buy an item for the player.
local function BuyItem(item)
    -- the UI script plays the sounds of the buttons; when the purchase doesn't go through (the buttons are disabled in that case, so it only happens when
    -- something changed under the player's feet) the 'denied' buzz is played here
    local ok = true
    if item == 'crowd' then
        ok = CrowdControl('player')
    elseif item == 'cannon' then
        ok = BuyCannon('player')
        if ok then
            ShowNotice(string.format('NEW CANNON: -%d MONEY', Economy.kCannonPrice), 0.9, 0.92, 0.95)
        end
    elseif item == 'repair' then
        local points, castle = GetCastleDamage('player')
        local chunk = Economy.GetRepairChunk(points)
        ok = chunk > 0 and gEco.player.money >= Economy.GetRepairPrice(chunk)
        if ok then
            -- the castle repairs what fits in the chunk (a tile is repaired whole) and the player pays for what was repaired
            local repaired = CallMethod(castle, 'RepairCastle', chunk) or 0
            local result = Economy.Repair(gEco.player, repaired)
            ok = result.ok
            if ok then
                ShowNotice(string.format('CASTLE REPAIRED: -%d MONEY', result.price), 0.9, 0.92, 0.95)
            end
        end
    else
        local result = Economy.Buy(gEco.player, item)
        ok = result.ok
        if not ok then
            Game:DebugPrint('Shop: could not buy ' .. item .. ': ' .. result.reason)
        end
    end
    if not ok then
        Audio:PlaySoundEffect('denied')
    end
    UpdateHud()
    RefreshShop()
end

-- What the player buys next, for the B key: a new cannon when the cannon of the slot in turn is destroyed, else gunpowder while there isn't enough for the charge of
-- the cannon, and when there is, cannon balls (so B always has something to buy; the hint of the keys shows it when the player can pay for it).
function Controls.NeedItem()
    if gActiveCannon == nil then
        return 'cannon'
    elseif gEco.player.powder + 0.0001 < gActiveCannon.charge * kPowderPerCharge then
        return 'powder'
    end
    return 'balls'
end

-- The hint of the keys in the notice row (when there are no messages): O for the office, P to pass, and B to buy what the player needs now when it can be paid
-- ('O: OFFICE, P: PASS, B: BUY BALLS'; the row has room for about 34 characters, so the names are short).
Controls.kShortNames = { powder = 'POWDER', balls = 'BALLS', cannon = 'CANNON' }
function Controls.GetHint()
    local hint = 'O: OFFICE, P: PASS'
    local item = Controls.NeedItem()
    if item ~= nil then
        local price = (item == 'cannon') and Economy.kCannonPrice or Economy.kShopItems[item].price
        if gEco.player.money >= price then
            hint = hint .. ', B: BUY ' .. Controls.kShortNames[item]
        end
    end
    return hint
end

-- The quick keys of the shop (the office has the same items): G buys gunpowder, C cannon balls and B what is needed (see NeedItem). The sounds of the buttons of the office, and a
-- notice of what was bought (or that there is not enough money).
Controls.kQuickItems = {
    powder = { label = 'GUNPOWDER', action = 'BUY GUNPOWDER', sound = 'buy_powder' },
    balls = { label = 'CANNON BALLS', action = 'BUY CANNON BALLS', sound = 'buy_balls' },
    cannon = { label = 'NEW CANNON', action = 'BUY NEW CANNON', sound = 'buy_cannon' },
    repair = { label = 'REPAIR CASTLE', action = 'REPAIR CASTLE', sound = 'buy_repair' },
}
function Controls.QuickBuy(item)
    local info = Controls.kQuickItems[item]
    local money = gEco.player.money
    local powder, balls = gEco.player.powder, gEco.player.balls
    BuyItem(item)
    if gEco.player.money < money then
        Audio:PlaySoundEffect('buy_coin')
        Audio:PlaySoundEffect(info.sound)
        if item == 'powder' then
            ShowNotice(string.format('GUNPOWDER +%d: -%d MONEY', math.floor(gEco.player.powder - powder + 0.5), money - gEco.player.money), 0.9, 0.92, 0.95)
        elseif item == 'balls' then
            ShowNotice(string.format('CANNON BALLS +%d: -%d MONEY', gEco.player.balls - balls, money - gEco.player.money), 0.9, 0.92, 0.95)
        end
    else
        -- nothing was bought: not enough money (a new cannon can also fail for lack of an empty slot, a repair for lack of damage: they have their own messages)
        local price = nil
        if item == 'cannon' then
            price = Economy.kCannonPrice
        elseif item == 'repair' then
            local points = GetCastleDamage('player')
            if points <= 0 then
                ShowNotice('NOTHING TO REPAIR', 0.9, 0.92, 0.95)
                return
            end
            price = Economy.GetRepairPrice(Economy.GetRepairChunk(points))
        else
            price = Economy.kShopItems[item].price
        end
        if money < price then
            ShowNotice('INSUFFICIENT FUNDS', 1.0, 0.45, 0.35)
        else
            ShowNotice('NO EMPTY CANNON SLOT', 1.0, 0.45, 0.35)
        end
    end
end

-- The CPU restocks when it's running low: gunpowder and cannon balls, and it repairs its castle when the damage is bad (it never uses the UI).
-- It repairs a smaller chunk than the player's repair of the office (kCpuRepairChunk) and only every second round, so that the player's hits can add up.
local kCpuRepairPoints = 30 -- the CPU repairs when the damage of its castle is at least this many points (about one hit)
local kCpuRepairChunk = 15 -- ... and fixes this many points
local kCpuRepairEvery = 2 -- ... in every second round of the CPU
local gCpuRepairRound = 0
local function CpuShop()
    local eco = gEco.cpu
    local points, castle = GetCastleDamage('cpu')
    gCpuRepairRound = gCpuRepairRound + 1
    if points >= kCpuRepairPoints and gCpuRepairRound % kCpuRepairEvery == 0 then
        local chunk = math.min(points, kCpuRepairChunk)
        if eco.money >= Economy.GetRepairPrice(chunk) then
            local repaired = CallMethod(castle, 'RepairCastle', chunk) or 0
            Economy.Repair(eco, repaired)
        end
    end
    -- the CPU buys a cannon when the slot that is in turn is empty (the new cannon is there in the next update). Returns true if it bought one.
    local bought = false
    local cannon = gScene:FindEntity(GetCannonEntityName('cpu', gCpuSlot))
    if cannon == nil or cannon:HasBeenKilled() then
        bought = BuyCannon('cpu')
    end
    for _ = 1, 3 do
        if eco.powder < kCpuStockPowder then
            Economy.Buy(eco, 'powder')
        end
        if eco.balls < kCpuStockBalls then
            Economy.Buy(eco, 'balls')
        end
    end
    return bought
end

-- The turn of the player begins: show the marker and the panel at the selected cannon.
local function StartPlayerTurn()
    gTurn = 'player'
    Audio:PlaySoundEffect('turn_change')
    NewWind('player')
    CollectTaxes('player')
    UpdateHud()
    gAimUp, gAimDown, gLoadUp, gLoadDown = false, false, false, false
    -- the cannon slots take turns, whether the cannon of the next one is there or not
    if gAdvanceCannon then
        gAdvanceCannon = false
        SelectCannon((gFiredIndex + 1) % kNumCannons)
    else
        SelectCannon(gActiveIndex)
    end
    gPanelPlaced = false
    ShowSelection(true)
    UpdateMarker()
    UpdatePanel()
    MovePanelToSelection()
    -- (a destroyed cannon has no message of its own: the panel says DESTROYED and, if there is money for a new one, how to buy it, and the hint of the keys
    -- in the notice row says B too when a cannon can be bought)
    Game:DebugPrint('Player turn')
end

-- The game is over (a king has died) and the shot that killed him has landed: the game stops here, the screen comes after a short delay.
function StartGameOver(delay)
    if gSurrenderPrompt then
        CloseSurrenderPrompt() -- the game ended behind the question (a king died, the time ran out)
    end
    gTurn = 'gameover'
    gGameOver.timer = delay or kGameOverDelay
    gGameOver.shown = false
    gGameOver.since = 0.0
    ShowSelection(false)
    Game:DebugPrint('Game over, the winner is ' .. gGameOver.winner)  -- ('none' for a truce)
end

-- Show the game over screen: the result for the player and the leader who has fallen.
local function ShowGameOverScreen()
    gGameOver.shown = true
    gGameOver.since = 0.0
    if gGameOverScreen == nil then
        return
    end
    local result = gGameOverScreen:FindNode('Result'):GetTextItem()
    if gGameOver.truce then
        -- the time ran out: nobody has won
        result:SetText('TRUCE')
        result:SetColor(base.Color4f:new(0.62, 0.7, 0.88, 1.0))
        gGameOverScreen:FindNode('Detail'):GetTextItem():SetText('BOTH SIDES LAY DOWN THEIR ARMS')
        gGameOverScreen:SetVisible(true)
        return
    end
    local loser = gLeader[gGameOver.winner == 'player' and 'cpu' or 'player']
    local won = gGameOver.winner == 'player'
    result:SetText(won and 'VICTORY' or 'DEFEAT')
    local colour = won and { 1.0, 0.84, 0.25 } or { 1.0, 0.35, 0.3 }
    result:SetColor(base.Color4f:new(colour[1], colour[2], colour[3], 1.0))
    -- the leader whose king died has fallen: 'UNCLE SLAM HAS FALLEN'
    gGameOverScreen:FindNode('Detail'):GetTextItem():SetText(string.format(gGameOver.surrendered and '%s HAS SURRENDERED' or '%s HAS FALLEN',
                                                                          loser and loser.name or 'THE ENEMY'))
    gGameOverScreen:SetVisible(true)
end

-- Called in every update while the game is over.
function UpdateGameOver(dt)
    if gGameOver == nil then
        return
    end
    if not gGameOver.shown then
        gGameOver.timer = gGameOver.timer - dt
        if gGameOver.timer <= 0.0 then
            ShowGameOverScreen()
        end
    else
        gGameOver.since = gGameOver.since + dt
    end
end

-- The help (art/build_help.py): the UI 'Help' is the main one (the quick start and the topics) and every topic is a UI of its own ('Help Goal', 'Help Turns', ...) that
-- is opened on top of the main one; 'topic' is the key of the topic that is open (nil when only the main help is open). One table (Lua's limit of locals).
local HelpPages = { topic = nil, topics = { 'goal', 'turns', 'keys', 'shooting', 'castles', 'economy', 'office' } }
function HelpPages.UiName(topic)
    return 'Help ' .. string.upper(string.sub(topic, 1, 1)) .. string.sub(topic, 2)
end
-- The key of the topic of a UI name ('Help Goal' -> 'goal'), nil for the main help.
function HelpPages.TopicOf(ui_name)
    for _, topic in ipairs(HelpPages.topics) do
        if ui_name == HelpPages.UiName(topic) then
            return topic
        end
    end
    return nil
end
function HelpPages.Open(topic)
    if HelpPages.topic == nil and topic ~= nil then
        HelpPages.topic = topic
        Game:OpenUI(HelpPages.UiName(topic))
    end
end
-- Back from the topic to the main help.
function HelpPages.Back()
    if HelpPages.topic ~= nil then
        HelpPages.topic = nil
        Game:CloseUI(0)
    end
end

-- F1 on the turn of the player opens the help (the rules): the match clock stops while it is open. F1 or Escape closes it.
local function OpenHelp()
    if gHelpOpen or gShopOpen or gSurrenderPrompt or gTurn ~= 'player' then
        return
    end
    gHelpOpen = true
    gAimUp, gAimDown, gLoadUp, gLoadDown = false, false, false, false
    Game:OpenUI('Help')
end

local function CloseHelp()
    if not gHelpOpen then
        return
    end
    gHelpOpen = false
    Game:CloseUI(0)
end

-- The player pressed Escape on his turn: ask if he wants to surrender.
function OpenSurrenderPrompt()
    if gSurrenderPrompt then
        return
    end
    gSurrenderPrompt = true
    gAimUp, gAimDown, gLoadUp, gLoadDown = false, false, false, false
    Game:OpenUI('Surrender')
end

-- The player answered no (or the question went away): the game goes on.
function CloseSurrenderPrompt()
    if not gSurrenderPrompt then
        return
    end
    gSurrenderPrompt = false
    Game:CloseUI(0)
end

-- The player surrenders: the CPU wins, the game over screen comes soon (there is no shot to wait for).
function Surrender()
    if not gSurrenderPrompt then
        return
    end
    CloseSurrenderPrompt()
    if gGameOver ~= nil then
        return -- the king has already fallen, the game is decided
    end
    gGameOver = { winner = 'cpu', surrendered = true }
    table.insert(gDelayedSounds, { time = 0.3, name = 'defeat' })
    StartGameOver(0.8)
end

-- The match clock ran out: the war ends in a truce, nobody wins.
local function Truce()
    if gShopOpen then
        CloseShop()
    end
    if gSurrenderPrompt then
        CloseSurrenderPrompt()
    end
    gAimUp, gAimDown, gLoadUp, gLoadDown = false, false, false, false
    gGameOver = { winner = 'none', truce = true }
    table.insert(gDelayedSounds, { time = 0.2, name = 'turn_change' })
    StartGameOver(0.8)
end

-- The match clock: counts down while the game goes on and shows the time left in the conditions HUD. At zero the war ends in a truce, as soon as no shot is
-- in the air (a king that dies in the last shot still counts).
local function UpdateMatchClock(dt)
    if gTurn == 'gameover' or gGameOver ~= nil then
        return
    end
    if gHelpOpen or gSurrenderPrompt then
        return -- the clock is stopped while the help or the question about surrendering is open
    end
    gMatchTime = math.max(0.0, gMatchTime - dt)
    if gWindIndicator ~= nil then
        local seconds = math.ceil(gMatchTime)
        local text = string.format('%d:%02d', math.floor(seconds / 60), seconds % 60)
        if text ~= gMatchShown then
            local item = gWindIndicator:FindNode('TimeValue'):GetTextItem()
            item:SetText(text)
            local warn = gMatchTime <= kMatchWarning
            if gMatchShown == nil or warn ~= gMatchWarned then
                gMatchWarned = warn
                item:SetColor(warn and base.Color4f:new(1.0, 0.35, 0.3, 1.0) or base.Color4f:new(1.0, 0.84, 0.25, 1.0))
            end
            gMatchShown = text
        end
    end
    if gMatchTime <= 0.0 and (gTurn == 'player' or gTurn == 'settle' or gTurn == 'cpu') then
        Truce()
    end
end

-- Leave the game over screen: the game ends and the main menu is shown.
function LeaveGameOver()
    gGameOver = nil
    Game:EndPlay()
    Game:Play('Menu Scene')
end

-- The shot is over. Wait a moment and then the other side has the turn.
local function EndShot(next_turn)
    gTurn = 'settle'
    gNextTurn = next_turn
    gTurnTimer = kSettleTime
end

-- The CPU passes the turn: its leader says why (the caption of its HUD) and a small PASS slams in above its cannon spot. The reason is 'empty' (the
-- cannon of the slot is destroyed) or 'ammo' (out of gunpowder or cannon balls).
local function CpuPass(reason)
    local line = Effects.PickPassLine(gLeader.cpu and gLeader.cpu.map, reason)
    if line ~= '' then
        Say('cpu', line)
    end
    local king = gScene:FindEntity('CpuKing')
    if king ~= nil then
        local pos = king:GetNode(0):GetTranslation() -- above the castle
        local entity = gScene:SpawnEntity('Hit Effect', { pos = glm.vec2:new(math.max(170.0, math.min(854.0, pos.x)), math.max(140.0, pos.y - 130.0)), layer = 2 })
        if entity ~= nil then
            CallMethod(entity, 'Setup', 'PASS', 0.62, 0.7, 0.88, 0.7, 0.9, 0)
        end
    end
    Audio:PlaySoundEffect(reason == 'ammo' and 'no_ammo' or 'hover')
end

-- The CPU entity does the turn. When the cannon of the slot in turn is destroyed the CPU looks at the empty spot (the marker) and passes.
local function RunCpuTurn(wind)
    local eco = gEco.cpu
    local cannon = gScene:FindEntity(GetCannonEntityName('cpu', gCpuSlot))
    if cannon == nil or cannon:HasBeenKilled() then
        local x, y = GetSpotPosition('cpu', gCpuSlot)
        Game:DebugPrint('CPU turn: the cannon of the slot is destroyed')
        CallMethod(gCpu, 'StartEmptyTurn', x or -1000.0, y or -1000.0)
        return
    end
    if eco.balls < 1 or eco.powder < kMinCharge * kPowderPerCharge then
        Game:DebugPrint('The CPU is out of ammunition')
        CpuPass('ammo')
        EndShot('player')
        return
    end
    Game:DebugPrint('CPU turn')
    -- the CPU is told how strong the wind is, it aims against it (not perfectly)
    CallMethod(gCpu, 'StartTurn', math.min(kMaxCharge, eco.powder / kPowderPerCharge), wind, gCpuSlot)
end

-- The turn of the CPU begins: the taxes are collected and then the CPU shoots with what it can afford.
function StartCpuTurn()
    gTurn = 'cpu'
    Audio:PlaySoundEffect('turn_change')
    local wind = NewWind('cpu')
    ShowSelection(false)
    -- an incident in the country of the CPU: a brutal leader sends in the police if the CPU can afford it
    local eco = gEco.cpu
    local leader = gLeader.cpu
    if eco.incident and leader and eco.reputation >= kCpuMinReputation and
        util.Random(0, 100) / 100.0 < leader.brutality then
        CrowdControl('cpu')
    end
    CollectTaxes('cpu')
    gCpuSlot = (gCpuSlot + 1) % kNumCannons -- the cannon slots of the CPU take turns too
    if CpuShop() then
        gCpuStart = { wind = wind, delay = 0.2 } -- a cannon was bought: the turn starts when the new cannon is there
    else
        RunCpuTurn(wind)
    end
end

-- Called as a response to Game:Play when an instance
-- of the scene has been created and the game play begins.
function BeginPlay(scene, map)
    Game:DebugPrint('BeginPlay called.')
    -- this script is the script of the whole game, the menu scene has its own script
    if scene:GetClassName() ~= 'Game Scene' then
        return
    end
    gScene = scene
    ChooseSides(scene)
    -- the environment of the game (picked by the map script): the materials of the hills and the meadow of the background, the roads and the stairs of the castles
    do
        local env = require('ws://lua/environments.lua').Get(State:GetValue('environment', 'meadow'))
        local function SetMaterial(entity_name, node_name, material)
            local entity = scene:FindEntity(entity_name)
            if entity ~= nil then
                entity:FindNode(node_name):GetDrawable():SetMaterialId(material)
            end
        end
        SetMaterial('Background', 'Hills', env.materials.hills)
        SetMaterial('Background', 'Meadow', env.materials.meadow)
        SetMaterial('Player_Road', 'Road', env.materials.road_left)
        SetMaterial('Cpu_Road', 'Road', env.materials.road_right)
        SetMaterial('Player_Stairs', 'Stairs', env.materials.stairs)
        SetMaterial('Cpu_Stairs', 'Stairs', env.materials.stairs)
        -- the night: the sky with the stars and the moon and a translucent dim over the world (the HUDs are above it)
        local night = State:GetValue('time_of_day', 'day') == 'night'
        if night then
            SetMaterial('Background', 'Sky', 'SSBgSkyNight')
        end
        NightSky.timer = util.Random(3, 8) + 0.0
        NightSky.day_timer = util.Random(8, 18) + 0.0
        gShake.rumble_seen = 0.0 -- (a new game: the landslides of the last one are forgotten, see GenerateMap in the map script)
        local overlay = scene:FindEntity('NightOverlay')
        if overlay ~= nil then
            overlay:SetVisible(night)
        end
    end
    gAimUp = false
    gAimDown = false
    gLoadUp = false
    gLoadDown = false
    Controls.focus = 'angle'
    gNoticeTimer = 0.0
    gNoticeShown = nil
    HudMeter.shown = {}
    gCrowds = {}
    gIncidentDay = {}
    gWindIndicator = scene:FindEntity('WindIndicator')
    gMatchTime = kMatchTime
    gMatchShown = nil
    gMatchWarned = false
    NewWind('player')
    gShopOpen = false
    gShopUI = nil
    gPendingSelect = nil
    gDelayedSounds = {}
    -- the music of the game: a loop that fades in
    Audio:PlayMusic('music_game')
    Audio:SetMusicEffect('music_game', 'FadeIn', 2000)
    SetupNews(scene)
    for _, side in ipairs({
        'player',
        'cpu'
    }) do
        for _, kind in ipairs(kCrowdKinds) do
            SetupCrowd(GetCrowdName(side, kind))
        end
    end
    gHud = scene:FindEntity('PlayerHud')
    gHud:FindNode('Caption'):GetTextItem():SetText(kPlayerCaption)
    gSpeech = {
        player = { entity = gHud, caption = kPlayerCaption, timer = 0.0, active = false },
        cpu = { entity = scene:FindEntity('CpuHud'), caption = 'CPU', timer = 0.0, active = false },
    }
    gLeader = {
        player = SetupLeaderHud(scene, 'PlayerHud', GetCastleName('player')),
        cpu = SetupLeaderHud(scene, 'CpuHud', GetCastleName('cpu'))
    }
    -- the sides start with the same state. The leader of the CPU decides its tax rate (Tsar Medved taxes heavily, Chairman Panda lightly).
    gEco = {
        player = Economy.NewState(),
        cpu = Economy.NewState(gLeader.cpu and gLeader.cpu.tax)
    }
    gMarker = scene:FindEntity('CannonMarker')
    BallMarker.entity = scene:FindEntity('BallMarker')
    BallMarker.shown = false
    State:SetValue('ball_y', 100000.0)
    if BallMarker.entity ~= nil then
        BallMarker.entity:SetVisible(false)
    end
    gCpu = scene:FindEntity('CpuPlayer')
    gTurn = 'player'
    gTurnTimer = 0.0
    gPanel = scene:FindEntity('CannonPanel')
    gPanelText = {}
    gPanelPlaced = false
    gGameRunning = false
    gShots = {}
    gHits = {}
    gDestroyed = {}
    gHudText = {}
    gAdvanceCannon = false
    gFiredIndex = 0
    gCpuSlot = -1
    gCpuStart = nil
    gCpuRepairRound = 0
    gPanelDead = nil
    gCannonGeneration = {}
    gLastShot = {}
    gShotInfo = nil
    gGameOver = nil
    gSurrenderPrompt = false
    gGameOverScreen = scene:FindEntity('GameOver')
    if gGameOverScreen ~= nil then
        gGameOverScreen:SetVisible(false)
    end
    gTrace = scene:FindEntity('ShotTrace')
    if gTrace ~= nil then
        gTrace:SetVisible(false)
    end
    SelectCannon(0)
    UpdateHud()
end

-- Called as a response to Game:EndPlay when the game play ends.
function EndPlay(scene, map)
    Game:DebugPrint('EndPlay called.')
    Audio:KillMusic('music_game', 1000)
    Nuke.Reset()
    gScene = nil
    gGameOverScreen = nil
    gSurrenderPrompt = false
    gHelpOpen = false
    gPassHold, gPassUp = nil, nil
    Controls.buy, Controls.locked = nil, nil
    gActiveCannon = nil
    gHud = nil
    gSpeech = {}
    gMarker = nil
    BallMarker.entity = nil
    gPanel = nil
    gCpu = nil
    gCrowds = {}
    gNews = nil
    gCaption = nil
    gWindIndicator = nil
    State:SetValue('wind', 0.0)
end

-- Low frequency game tick. Normally called at a lower frequency
-- than the Update function. The tick frequency is configurable in
-- the workspace settings.
-- game_time is the total current accumulated game time including dt.
-- dt is the time step to take.
-- Note that this is *not* called when then the game has been suspended.
function Tick(game_time, dt)

end

-- High frequency game update function. The update frequency is
-- configurable in the workspace settings.
-- game_time is the total current accumulated game time including dt.
-- dt is the time step to take.
-- Note that this is *not* called when the game has been suspended.
-- The tax rate of the player (from the spin box of the office): rounded to the steps, collected at the start of the next turn.
function SetPlayerTax(value)
    local tax = math.floor(value / Economy.kTaxStep + 0.5) * Economy.kTaxStep
    gEco.player.tax = math.max(Economy.kMinTax, math.min(Economy.kMaxTax, tax))
    UpdateHud()
end

function Update(game_time, dt)
    if gScene == nil then
        return -- the menu scene is running
    end
    -- the keys of the office (SSOfficeScript.lua OnKeyDown) ask for a tax rate through the state store: setting a widget value in a script doesn't send an action
    local requested = State:GetValue('office_tax', -1.0)
    if requested >= 0.0 then
        State:DelValue('office_tax')
        SetPlayerTax(requested)
    end
    Nuke.Update(dt)
    UpdateNews(dt)
    -- the sounds that wait for their time
    for i = #gDelayedSounds, 1, -1 do
        local item = gDelayedSounds[i]
        item.time = item.time - dt
        if item.time <= 0.0 then
            Audio:PlaySoundEffect(item.name)
            table.remove(gDelayedSounds, i)
        end
    end
    -- the screen shake of a big hit (the viewport with the shake applied: its offset moves the camera, see gShake.Screen)
    local view = Camera.Update(dt)
    Game:SetCameraPosition(view:GetX(), view:GetY())
    -- the mountain crumbles (lua/25llgYKgGm.lua, the map script): a landslide of enough tiles shakes the whole screen and shows the text on the mountain
    local crumble_seq = State:GetValue('crumble_seq', 0.0)
    if crumble_seq ~= gShake.rumble_seen then
        gShake.rumble_seen = crumble_seq
        ShowRumble()
    end
    -- the rotation of the pivot of the wind arrow has to be set in every update (it is lost when it is only set once, the idle animation of
    -- the indicator entity seems to reset it)
    if gWindIndicator ~= nil then
        gWindIndicator:FindNode('ArrowPivot'):SetRotation(gWindRotation)
    end
    -- a cannon bought in the shop is selected when it's there (the next update after the spawn)
    if gPendingSelect ~= nil and gTurn == 'player' then
        local index = gPendingSelect
        gPendingSelect = nil
        SelectCannon(index)
        gPanelPlaced = false
        ShowSelection(true)
        MovePanelToSelection()
    end
    if not gGameRunning then
        gGameRunning = true
        MovePanelToSelection()
        -- the map script moves the castles to their places in its BeginPlay, which is after this script's BeginPlay: the kings are put in the king
        -- slots here, in the first update
        SetupKing('player')
        SetupKing('cpu')
    end
    if gNoticeTimer > 0.0 then
        gNoticeTimer = gNoticeTimer - dt
    end
    UpdateSpeech(dt)
    BallMarker.Update()
    NightSky.Update(dt)
    NightSky.UpdateDay(dt)
    UpdateMatchClock(dt)
    -- the notice row of the player HUD: a message for a few seconds, and when there are no messages the hint about the office, but only on the
    -- turn of the player when the office is not open (that's when the O key does something)
    if gNoticeTimer <= 0.0 and gHud ~= nil then
        local want = (gTurn == 'player' and not gShopOpen) and Controls.GetHint() or '' -- the hint of the keys when there are no messages (on the turn of the player)
        if want ~= gNoticeShown then
            local node = gHud:FindNode('Notice'):GetTextItem()
            node:SetText(want)
            node:SetColor(base.Color4f:new(0.62, 0.7, 0.88, 1.0))
            gNoticeShown = want
        end
    end
    -- the turns
    if gTurn == 'settle' then
        gTurnTimer = gTurnTimer - dt
        if gTurnTimer <= 0.0 then
            if gNextTurn == 'cpu' then
                StartCpuTurn()
            else
                StartPlayerTurn()
            end
        end
        return
    elseif gTurn == 'player_shot' or gTurn == 'cpu_shot' then
        gTurnTimer = gTurnTimer + dt
        if gTurnTimer > kShotTimeOut then
            Game:DebugPrint('The shot timed out')
            EndShot(gTurn == 'player_shot' and 'cpu' or 'player')
        end
        return
    elseif gTurn == 'gameover' then
        UpdateGameOver(dt)
        return
    elseif gTurn == 'cpu' then
        if gCpuStart ~= nil then
            gCpuStart.delay = gCpuStart.delay - dt
            if gCpuStart.delay <= 0.0 then
                local wind = gCpuStart.wind
                gCpuStart = nil
                RunCpuTurn(wind)
            end
        end
        return
    elseif gTurn ~= 'player' then
        return
    end
    if gPassHold ~= nil then
        if gShopOpen or gHelpOpen or gSurrenderPrompt then
            gPassHold, gPassUp = nil, nil
        else
            gPassHold = gPassHold + dt
            if gPassUp ~= nil then
                gPassUp = gPassUp + dt
            end
            if gPassUp ~= nil and gPassUp > kPassGrace then
                -- let go too early: nothing happens, a hint tells how it works
                gPassHold, gPassUp = nil, nil
                ShowNotice('HOLD P TO PASS', 0.9, 0.92, 0.95)
                gNoticeTimer = 1.5
            elseif gPassHold >= kPassHoldTime then
                gPassHold, gPassUp = nil, nil
                gNoticeTimer = 0.0 -- the 'PASSING' message goes
                PassTurn()
                return
            else
                ShowNotice('PASSING' .. string.rep('.', 1 + math.floor(gPassHold / kPassHoldTime * 3.0)), 0.9, 0.92, 0.95)
            end
        end
    end
    if Controls.locked ~= nil and Controls.locked.up ~= nil then
        Controls.locked.up = Controls.locked.up + dt
        if Controls.locked.up > kPassGrace then
            Controls.locked = nil
        end
    end
    if Controls.buy ~= nil then
        -- the long press of G (gunpowder) or C (cannon balls): the message says what is being bought, the purchase is made when the key has been held long enough
        local buy = Controls.buy
        buy.held = buy.held + dt
        if buy.up ~= nil then
            buy.up = buy.up + dt
        end
        local item = buy.item or Controls.NeedItem() -- (B: what the player needs now)
        local message = item and string.format('HOLD %s TO %s', buy.letter, Controls.kQuickItems[item].action) or 'NOTHING TO BUY'
        if gShopOpen or gHelpOpen or gSurrenderPrompt then
            Controls.buy = nil
            gNoticeTimer = 0.0 -- (the message goes, the hint of the keys comes back)
        elseif item == nil then
            Controls.buy = nil
            ShowNotice(message, 0.9, 0.92, 0.95)
            gNoticeTimer = 1.5
        elseif buy.up ~= nil and buy.up > kPassGrace then
            -- let go too early: nothing is bought, the message stays a little while to tell how it works
            Controls.buy = nil
            ShowNotice(message, 0.9, 0.92, 0.95)
            gNoticeTimer = 1.5
        elseif buy.held >= Controls.kBuyHold then
            Controls.buy = nil
            gNoticeTimer = 0.0
            Controls.QuickBuy(item)
            Controls.locked = { key = buy.key, up = (buy.up ~= nil) and buy.up or nil } -- one purchase for a long press: the key has to be let go for the next one
        else
            ShowNotice(message, 0.9, 0.92, 0.95)
        end
    end
    if gActiveCannon == nil then
        -- the cannon of the slot is destroyed: the panel shows that (and the message about buying a new one when the money is enough, which changes)
        UpdatePanel()
        UpdateHud()
        return
    end
    UpdateMarker()
    UpdatePanel()
    -- Up and Down (gAimUp, gAimDown) change the value in focus; Left and Right (gLoadUp, gLoadDown) always change the charge
    local direction = 0.0
    if gAimUp then
        direction = direction + 1.0
    end
    if gAimDown then
        direction = direction - 1.0
    end
    local load_direction = 0.0
    if gLoadUp then
        load_direction = load_direction + 1.0
    end
    if gLoadDown then
        load_direction = load_direction - 1.0
    end
    if Controls.focus == 'charge' then
        load_direction = math.max(-1.0, math.min(1.0, load_direction + direction))
        direction = 0.0
    end
    RepeatSteps(gRepeatAim, direction, dt, kAimInterval, kAimIntervalFast, StepAim)
    RepeatSteps(gRepeatLoad, load_direction, dt, kLoadInterval, kLoadIntervalFast, StepLoad)
    UpdateHud()
end

-- The player passes the turn (the P key): nothing is fired and the CPU has the turn. The turn of the slot is used up: the next slot is in turn next.
function PassTurn()
    gFiredIndex = gActiveIndex
    gAdvanceCannon = true
    ShowSelection(false)
    Audio:PlaySoundEffect('click')
    Game:DebugPrint('The player passes the turn')
    EndShot('cpu')
end

-- Fire the selected cannon if there is enough gunpowder for its load. The load stays as it is: if the gunpowder doesn't cover it the
-- cannon doesn't fire (a dud: a sound and a message in the HUD) and the turn goes on.
local function FireActiveCannon()
    local eco = gEco.player
    if gActiveCannon == nil then
        Audio:PlaySoundEffect('denied') -- (nothing to fire: the panel and the hint of the keys tell what can be done)
        return
    end
    local cost = gActiveCannon.charge * kPowderPerCharge
    if cost > eco.powder + 0.0001 then
        Game:DebugPrint('Not enough gunpowder to fire!')
        Audio:PlaySoundEffect('dud')
        ShowNotice('DUD! LOW GUNPOWDER', 1.0, 0.35, 0.3)
        return
    end
    if eco.balls < 1 then
        Game:DebugPrint('No cannon balls left!')
        Audio:PlaySoundEffect('no_ammo')
        ShowNotice('NO CANNON BALLS! HOLD B TO BUY', 1.0, 0.35, 0.3)
        return
    end
    gShotInfo = { angle = math.floor(gActiveCannon.angle + 0.5), charge = math.floor(gActiveCannon.charge * kPowderPerCharge + 0.5), wind = gWindLevel }
    CallMethod(gActiveCannon, 'FireCannon')
    gFiredIndex = gActiveIndex
    gAdvanceCannon = true
    eco.powder = math.floor(math.max(0.0, eco.powder - cost) * 1000.0 + 0.5) / 1000.0 -- no float dust left
    eco.balls = eco.balls - 1
    gShots[gActiveIndex] = (gShots[gActiveIndex] or 0) + 1
    Game:DebugPrint(string.format('Used %.1f gunpowder, %.1f left', cost,
                                  eco.powder))
    SetLoad(gActiveCannon, gActiveCannon.charge)
    UpdateHud()
    -- taking the shot ends the turn of the player: the selection goes away until the next turn
    gTurn = 'player_shot'
    gTurnTimer = 0.0
    ResetShot()
    gAimUp, gAimDown, gLoadUp, gLoadDown = false, false, false, false
    ShowSelection(false)
end

-- Event/input callback handlers.

-- Called when a keyboard key has been pressed.
-- If you want to perform some game action while a key is
-- continuously held down don't use OnKeyDown but rather use
-- wdk.TestKeyDown.
-- symbol is the WDK key sym of the currently pressed key.
-- modifier_bits are the current modifier keys i.e. Ctrl/Alt/Shift
-- that may or may not be pressed at the time. You can use
-- wdk.TestMod to check whether any particular modifier bit is set.
-- Example:
-- if wdk.TestMod(modifier_bits, wdk.Mods.Control) then
--    ...
-- end
function OnKeyDown(symbol, modifier_bits)
    if Nuke.IsActive() then
        return -- the nuclear solution: nothing works any more
    end
    if gScene ~= nil and gHelpOpen then
        -- the help: F1 and Escape go back to the main page from the page of a topic and close the help from the main page; Enter the same; the keys 1 - 7 open the
        -- topics; nothing else works
        if symbol == wdk.Keys.F1 or symbol == wdk.Keys.Escape or symbol == wdk.Keys.Enter then
            if HelpPages.topic ~= nil then
                HelpPages.Back()
            else
                CloseHelp()
            end
        elseif HelpPages.topic == nil then
            local digits = { wdk.Keys.Key1, wdk.Keys.Key2, wdk.Keys.Key3, wdk.Keys.Key4, wdk.Keys.Key5, wdk.Keys.Key6, wdk.Keys.Key7 }
            for i, key in ipairs(digits) do
                if symbol == key then
                    HelpPages.Open(HelpPages.topics[i])
                end
            end
        end
        return
    end
    if gScene ~= nil and gSurrenderPrompt then
        -- the question: Y, Enter or Escape surrenders (Escape again after Escape: the way to leave the game), N goes on with the game; nothing else works
        if symbol == wdk.Keys.KeyY or symbol == wdk.Keys.Enter or symbol == wdk.Keys.Escape then
            Surrender()
        elseif symbol == wdk.Keys.KeyN then
            CloseSurrenderPrompt()
        end
        return
    end
    if gScene ~= nil and gTurn == 'gameover' then
        -- any key leaves the game over screen, back to the main menu
        if gGameOver ~= nil and gGameOver.shown and gGameOver.since >= kGameOverKeyDelay then
            LeaveGameOver()
        end
        return
    end
    if gScene ~= nil and gTurn ~= 'player' and gTurn ~= 'gameover' and gGameOver == nil and symbol == wdk.Keys.Escape then
        -- Escape asks about surrendering on the turn of the CPU as well (this is also the way to quit the game); the game goes on behind the question
        OpenSurrenderPrompt()
        return
    end
    if gScene == nil or gTurn ~= 'player' then
        return
    end
    if symbol == wdk.Keys.KeyX then
        local pos = gScene:FindEntity('PlayerKing'):GetNode(0):GetTranslation()
        gScene:SpawnEntity('Cannon Ball', { pos = glm.vec2:new(pos.x - 40, pos.y - 280), layer = 1, vars = { velocity = glm.vec2:new(0, 300) } })
        return
    end
    if symbol == wdk.Keys.F1 then
        OpenHelp()
        return
    end
    -- the office: O opens and closes it, Escape closes it. The other keys don't do anything while it's open.
    if symbol == wdk.Keys.KeyO then
        if gShopOpen then CloseShop() else OpenShop() end
        return
    elseif symbol == wdk.Keys.Escape then
        if gShopOpen then
            CloseShop()
        else
            OpenSurrenderPrompt() -- Escape in the game asks if the player wants to surrender
        end
        return
    end
    if gShopOpen then
        -- (the keys of the office, for example the tax rate with PLUS / MINUS, are handled by the UI script of the office: SSOfficeScript.lua OnKeyDown)
        return
    end
    if (symbol == wdk.Keys.KeyB or symbol == wdk.Keys.KeyG or symbol == wdk.Keys.KeyC or symbol == wdk.Keys.KeyR) and Controls.locked ~= nil and Controls.locked.key == symbol then
        Controls.locked.up = nil -- still held (a press right after a release is the key repeat of the system)
        return
    end
    if symbol == wdk.Keys.KeyB or symbol == wdk.Keys.KeyG or symbol == wdk.Keys.KeyC or symbol == wdk.Keys.KeyR then
        -- the shop keys are long presses (Update counts the time, the notice row tells what is going on). G buys gunpowder, C cannon balls, R repairs the castle and B
        -- what is needed (no item: Controls.NeedItem: a new cannon, gunpowder or cannon balls)
        if Controls.buy == nil then
            local items = { [wdk.Keys.KeyG] = 'powder', [wdk.Keys.KeyC] = 'balls', [wdk.Keys.KeyR] = 'repair' }
            local letters = { [wdk.Keys.KeyG] = 'G', [wdk.Keys.KeyC] = 'C', [wdk.Keys.KeyB] = 'B', [wdk.Keys.KeyR] = 'R' }
            Controls.buy = { key = symbol, letter = letters[symbol], item = items[symbol], held = 0.0, up = nil }
        elseif Controls.buy.key == symbol then
            Controls.buy.up = nil -- (a press right after a release is the key repeat of the system: the hold goes on)
        end
        return
    end
    if symbol == wdk.Keys.KeyP then
        if gPassHold == nil then
            gPassHold = 0.0 -- the turn is passed in Update when the key has been held long enough; the key repeat doesn't restart it
        end
        gPassUp = nil -- (a press right after a release is the key repeat of the system: the hold goes on)
        return
    end
    -- a press is one exact step (the key repeat of the system doesn't add steps: only the first press of a held key counts)
    if symbol == wdk.Keys.Tab then
        -- switch the value in focus (the marker in the panel moves)
        Controls.focus = (Controls.focus == 'angle') and 'charge' or 'angle'
        Audio:PlaySoundEffect('hover')
    elseif symbol == wdk.Keys.ArrowUp then
        if not gAimUp then
            gAimUp = true
            if Controls.focus == 'angle' then StepAim(1) else StepLoad(1) end
        end
    elseif symbol == wdk.Keys.ArrowDown then
        if not gAimDown then
            gAimDown = true
            if Controls.focus == 'angle' then StepAim(-1) else StepLoad(-1) end
        end
    elseif symbol == wdk.Keys.ArrowRight then
        if not gLoadUp then gLoadUp = true; StepLoad(1) end
    elseif symbol == wdk.Keys.ArrowLeft then
        if not gLoadDown then gLoadDown = true; StepLoad(-1) end
    elseif symbol == wdk.Keys.Plus or symbol == wdk.Keys.PageUp or symbol == wdk.Keys.Minus or symbol == wdk.Keys.PageDown then
        -- the tax rate (the same keys work in the office: SSOfficeScript.lua), collected at the start of the next turn
        local up = symbol == wdk.Keys.Plus or symbol == wdk.Keys.PageUp
        SetPlayerTax(gEco.player.tax + (up and 1 or -1) * Economy.kTaxStep)
        Audio:PlaySoundEffect('spin_tick')
    elseif symbol == wdk.Keys.Space then
        FireActiveCannon()
    end
end

function OnKeyUp(symbol, modifier_bits)
    if Controls.locked ~= nil and Controls.locked.key == symbol and Controls.locked.up == nil then
        Controls.locked.up = 0.0 -- let go: Update unlocks the key if it doesn't come down again within the grace time
    end
    if Controls.buy ~= nil and Controls.buy.key == symbol and Controls.buy.up == nil then
        Controls.buy.up = 0.0 -- let go: Update cancels the purchase if the key doesn't come down again within the grace time
    end
    if symbol == wdk.Keys.KeyP then
        if gPassHold ~= nil and gPassUp == nil then
            gPassUp = 0.0 -- let go: Update cancels the hold if the key doesn't come down again within the grace time
        end
    elseif symbol == wdk.Keys.ArrowUp then
        gAimUp = false
    elseif symbol == wdk.Keys.ArrowDown then
        gAimDown = false
    elseif symbol == wdk.Keys.ArrowRight then
        gLoadUp = false
    elseif symbol == wdk.Keys.ArrowLeft then
        gLoadDown = false
    end
end

-- Called on mouse button press events.
-- mouse event has the following available fields
-- 'window_coord' - mouse cursor position in window coordinates.
-- 'scene_coord'  - mouse cursor position in scene coordinates
-- 'button'       - mouse button that was pressed (if any)
-- 'modifiers'    - modifier bits of keyboard mods that were pressed (if any).
-- 'over_scene'   - true to indicate that the mouse cursor is over the scene viewport in window.
function OnMousePress(mouse)
    Game:DebugPrint('MousePress ' .. wdk.BtnStr(mouse.button))
    if gScene ~= nil and gTurn == 'gameover' and gGameOver ~= nil and gGameOver.shown and gGameOver.since >= kGameOverKeyDelay then
        LeaveGameOver()
    end
end

-- Called on mouse button release events.
function OnMouseRelease(mouse)
    Game:DebugPrint('MouseRelease ' .. wdk.BtnStr(mouse.button))
end

-- Called on mouse move events.
function OnMouseMove(mouse)
end

-- Called when the UI has been opened through a call to Game:OpenUI
function OnUIOpen(ui)
    if ui:GetName() == 'Office' then
        gShopUI = ui
        RefreshShop()
    end
end

-- Called when the UI is has been closed. Result is the int value
-- given to Game:CloseUI.
function OnUIClose(ui, result)
    if ui:GetName() == 'Office' then
        gShopOpen = false
        gShopUI = nil
        if not Nuke.IsActive() then
            Nuke.clicks = 0 -- the button has to be pressed three times in a row, in one visit of the Office
        end
    elseif ui:GetName() == 'Surrender' then
        gSurrenderPrompt = false
    elseif ui:GetName() == 'Help' then
        gHelpOpen = false
        HelpPages.topic = nil
    elseif HelpPages.TopicOf(ui:GetName()) ~= nil then
        HelpPages.topic = nil -- (the UI of a topic has been closed: the main help is there again)
    end
end

-- Called when the UI system translates some user input action
-- such as mouse button press into a UI/widget action such as a
-- button press.
-- Action has the following available fields:
-- 'name'  - the name of the UI widget that generated the action
-- 'id'    - the id of the UI widget that generated the action
-- 'type'  - type string ('ButtonPress' etc) of the action
-- 'value' - value (int, float, bool, string) of the  action if any.
function OnUIAction(ui, action)
    if ui:GetName() == 'Help' or HelpPages.TopicOf(ui:GetName()) ~= nil then
        -- the main help: the buttons of the topics and close; the UI of a topic: back
        if action.type == 'ButtonPress' then
            if action.name == 'close' then
                CloseHelp()
            elseif action.name == 'back' then
                HelpPages.Back()
            elseif string.sub(action.name, 1, 6) == 'topic_' then
                HelpPages.Open(string.sub(action.name, 7))
            end
        end
        return
    end
    if ui:GetName() == 'Surrender' then
        if action.type == 'ButtonPress' then
            if action.name == 'yes' then
                Surrender()
            elseif action.name == 'no' then
                CloseSurrenderPrompt()
            end
        end
        return
    end
    if ui:GetName() ~= 'Office' then
        return
    end
    if action.name == 'nuke' then
        if action.type == 'ButtonPress' then
            PressNuke()
        end
        return
    end
    if action.name == 'tax' and action.type == 'ValueChange' then
        -- the spin box of the tax rate: it is collected at the start of the next turn
        SetPlayerTax(tonumber(action.value) or gEco.player.tax)
    elseif action.name == 'close' then
        CloseShop()
    elseif action.name == 'buy_powder' then
        BuyItem('powder')
    elseif action.name == 'buy_balls' then
        BuyItem('balls')
    elseif action.name == 'buy_cannon' then
        BuyItem('cannon')
    elseif action.name == 'buy_repair' then
        BuyItem('repair')
    elseif action.name == 'buy_crowd' then
        BuyItem('crowd')
    end
end

-- Called when an audio event happens.
-- An audio event has the following fields:
-- 'type'  - the type of the event. 'MusicTrackDone' or 'SoundEffectDone'
-- 'track' - the name of the audio track that generated the event.
function OnAudioEvent(event)

end

-- Called when a game event has been posted.
-- A game event has the following fields:
-- 'from' a text string identifying the sender.
-- 'to' a text string identifier the receiver
-- 'message' a text message identifying the event or carrying event information
-- 'value' a value of bool, float, int, string, vec2/3/4, FRect, FSize, FPoint or Color4f
function OnGameEvent(event)
    if gScene == nil then
        return
    end
    -- the cannon ball has landed or flown out of the map: the shot is over
    if event.to == 'game' and event.from == 'cannon ball' and event.message ==
        'done' then
        if gTurn == 'player_shot' then
            -- the path of the ball (the ball script has put it in the state) is the last shot of the slot
            local points = {}
            for x, y in string.gmatch(State:GetValue('ball_trace', ''), '(%-?%d+),(%-?%d+)') do
                table.insert(points, { tonumber(x), tonumber(y) })
            end
            if gShotInfo ~= nil and #points >= 2 then
                gLastShot[gFiredIndex] = { points = points, angle = gShotInfo.angle, charge = gShotInfo.charge, wind = gShotInfo.wind }
            end
            ResolveShot('player')
            if gGameOver ~= nil then
                StartGameOver()
            else
                EndShot('cpu')
            end
        elseif gTurn == 'cpu_shot' then
            ResolveShot('cpu')
            if gGameOver ~= nil then
                StartGameOver()
            else
                EndShot('player')
            end
        end
    end
    -- the castle script counted the tiles that a hit destroyed: the value is '<castle> <count> <x> <y>'
    if event.to == 'game' and event.from == 'castle' and event.message == 'collapsed' then
        local _, count, x, y = string.match(event.value, '^(%S+) (%d+) (%-?%d+) (%-?%d+)')
        if count ~= nil then
            gShot.tiles = gShot.tiles + tonumber(count)
            gShot.x = gShot.x or tonumber(x)
            gShot.y = gShot.y or tonumber(y)
        end
    end
    -- the CPU has fired (the ball is in the air) or it can't do anything
    if event.to == 'game' and event.from == 'cpu' then
        if event.message == 'fired' then
            -- the CPU pays for the shot: the value of the event is the load of the cannon
            local eco = gEco.cpu
            eco.powder = math.max(0.0, eco.powder -
                                      (tonumber(event.value) or 0.0) *
                                      kPowderPerCharge)
            eco.balls = math.max(0, eco.balls - 1)
            gTurn = 'cpu_shot'
            gTurnTimer = 0.0
            ResetShot()
        elseif event.message == 'skipped' then
            CpuPass('empty')
            EndShot('player')
        end
    end
    -- the cannon ball hit a castle ('Player' or 'CPU') or a cannon of that castle. Hitting the enemy counts as
    -- a hit for the cannon that fired the shot.
    if event.to == 'game' and event.from == 'cannon ball' and event.message ==
        'hit' then
        local target, what = string.match(event.value, '^(%S+) (%S+)')
        target = GetCastleRole(target)
        Game:DebugPrint(string.format('Hit: %s of %s', what, target))
        if target == 'CPU' then
            gHits[gFiredIndex] = (gHits[gFiredIndex] or 0) + 1
        end
        if target == ((gTurn == 'player_shot') and 'CPU' or 'Player') then
            gShot.hit = true -- the ball hit the castle of the enemy of the shooter (for the reputation of the shooter)
        end
        -- one of the player's cannons was destroyed: select another one
        local name = string.match(event.value, '%S+ %S+ (%S+)')
        if what == 'cannon' then
            CountCannon(name)
        elseif what == 'king' then
            gShot.king = true
            -- the fanfare of the winner follows the king effect (there is no game over screen yet, it will move there)
            table.insert(gDelayedSounds, { time = 2.6, name = target == 'CPU' and 'victory' or 'defeat' })
            -- the game is over: the king of the side that was hit is dead (the screen comes when the shot is over)
            gGameOver = gGameOver or { winner = target == 'CPU' and 'player' or 'cpu' }
        end
        local index = name and string.match(name, '^Player_Cannon_(%d+)$')
        if target == 'Player' and index ~= nil then
            DestroyCannon(tonumber(index))
        end
    end

    -- a cannon fell with the collapsed roof of its castle (the castle script killed it). The value is '<castle> <cannon>'.
    -- It's not counted as another hit, the shot that did it was counted already.
    if event.to == 'game' and event.from == 'castle' and event.message ==
        'cannon_lost' then
        local _, name = string.match(event.value, '^(%S+) (%S+)')
        local index = name and string.match(name, '^Player_Cannon_(%d+)$')
        CountCannon(name)
        Game:DebugPrint('Cannon lost: ' .. tostring(name))
        if index ~= nil then
            DestroyCannon(tonumber(index))
        end
    end
end
