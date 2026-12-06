--
-- Script of the 'Menu Scene', the main menu (art/build_menu.py). The earth spins in the middle, the four leaders float on an arc under it, the title is
-- above. The leaders are the buttons. The mouse chooses a leader (hover) and a click starts the game; the left and right arrow keys choose
-- and Enter starts it; Escape quits; F1 opens the credits (the UI 'Credits', art/build_credits.py) and F1, Escape, Enter or its CLOSE button close it.
--
-- The earth is a sphere whose texture scrolls (the texture velocity of its material, kSpin: one turn in a minute). To turn the earth to the country of
-- the chosen leader the script sets the material time of the earth every update (AdjustMaterialTime sets the runtime of the material, it does not add):
-- the scroll offset is velocity * material time. The script keeps its own count of the time: the time that the earth has been running plus what was
-- added to turn it.
--
-- The chosen leader is stored in the game state ('player_leader': 'Eagle', 'Bear', 'Panda' or 'Moose') for the game scene.
--

local kLeaders = {
    { map = 'Eagle', name = 'UNCLE SLAM',     lon = -98.0 },  -- the United States
    { map = 'Bear',  name = 'TSAR MEDVED',    lon = 90.0 },   -- Russia
    { map = 'Panda', name = 'CHAIRMAN PANDA', lon = 104.0 },  -- China
    { map = 'Moose', name = 'MARSHAL SISU',   lon = 26.0 },   -- Finland
}
local kSpin = -0.016            -- the texture velocity of the earth, the same as in the material (build_menu.py)
local kSelectedScale = 1.25     -- the size of the chosen leader
local kHitRadius = 62.0         -- the mouse is over a leader when it is this close to it
local kBobHeight = 6.0
local kGold   = { 1.0, 0.84, 0.25 }
local kDimmed = { 0.62, 0.66, 0.78 }

local gScene = nil
local gSelected = 1
local gEarthDrawable = nil
local gEarthTime = 0.0          -- the material time of the earth, as the script counts it
local gTurn = nil               -- the turn of the earth to a country: { extra = seconds of material time to add, time = seconds passed, length = seconds }
local gMarker = nil
local gLeaders = {}             -- by index: { entity =, root =, base_x =, base_y =, scale =, name = text item }
local gTime = 0.0
local gStarting = false
local gCreditsOpen = false     -- the UI 'Credits' is open: the keys and the mouse of the menu don't work

local function Frac(x)
    return x - math.floor(x)
end

-- The extra material time that turns the earth forward (the texture offset goes down) until the longitude is in front.
local function GetTurnToLongitude(lon)
    local target = Frac((lon + 180.0) / 360.0)
    local offset = Frac(kSpin * gEarthTime)
    local delta = -Frac(offset - target)         -- the offset moves down with the spin: forward is down
    return delta / kSpin                         -- both are negative: a positive time
end

local function TurnEarthTo(index, instant)
    local extra = GetTurnToLongitude(kLeaders[index].lon)
    if instant then
        gEarthTime = gEarthTime + extra
        gTurn = nil
    else
        -- the further it has to turn the longer it takes (0.7 s ... 2 s)
        gTurn = { extra = extra, time = 0.0, length = 0.7 + 1.3 * math.min(1.0, extra * math.abs(kSpin)) }
    end
end

local function Smooth(t)
    return t * t * (3.0 - 2.0 * t)
end

local function UpdateEarth(dt)
    gEarthTime = gEarthTime + dt
    if gTurn ~= nil then
        local before = Smooth(math.min(1.0, gTurn.time / gTurn.length))
        gTurn.time = gTurn.time + dt
        local after = Smooth(math.min(1.0, gTurn.time / gTurn.length))
        local step = gTurn.extra * (after - before)
        gEarthTime = gEarthTime + step
        if gTurn.time >= gTurn.length then
            gTurn = nil
        end
    end
    gEarthDrawable:AdjustMaterialTime(gEarthTime)
end

local function MoveMarker(index, instant)
    local leader = gLeaders[index]
    -- the marker root is at the foot of the arrow: the arrow is above the icon
    local x, y = leader.base_x, leader.base_y - 14.0 - (kSelectedScale - 1.0) * 50.0
    local root = gMarker:GetNode(0)
    if instant then
        root:SetTranslation(x, y)
        return
    end
    local animation = gMarker:CreateTranslationAnimation(root, glm.vec2:new(x, y), 'EaseOutCubic', 'Absolute', 0.25, 0.0)
    gMarker:PlayAnimation(animation)
end

local function Select(index, silent)
    index = math.max(1, math.min(#kLeaders, index))
    if index == gSelected then
        return
    end
    gSelected = index
    MoveMarker(index, false)
    TurnEarthTo(index, false)
    if not silent then
        Audio:PlaySoundEffect('hover')
    end
end

local function StartGame()
    if gStarting then
        return
    end
    gStarting = true
    State:SetValue('player_leader', kLeaders[gSelected].map)
    Audio:PlaySoundEffect('click')
    Audio:KillMusic('music_menu', 600)
    Game:EndPlay()
    Game:Play('Game Scene')
end

function BeginPlay(scene, map)
    gScene = scene
    gSelected = 1
    gTime, gEarthTime, gTurn, gStarting = 0.0, 0.0, nil, false
    gEarthDrawable = scene:FindEntity('MenuEarth'):FindNode('Earth'):GetDrawable()
    gMarker = scene:FindEntity('MenuMarker')
    gLeaders = {}
    for k, leader in ipairs(kLeaders) do
        local entity = scene:FindEntity('MenuLeader' .. (k - 1))
        for _, other in ipairs(kLeaders) do
            entity:FindNode('Icon' .. other.map):GetDrawable():SetVisible(other.map == leader.map)
        end
        local name = entity:FindNode('Name'):GetTextItem()
        name:SetText(leader.name)
        local pos = entity:GetNode(0):GetTranslation()
        gLeaders[k] = { entity = entity, root = entity:GetNode(0), base_x = pos.x, base_y = pos.y, scale = 1.0, name = name }
    end
    TurnEarthTo(1, true)
    MoveMarker(1, true)
    Audio:PlayMusic('music_menu')
    Audio:SetMusicEffect('music_menu', 'FadeIn', 1500)
end

function EndPlay(scene, map)
    gScene = nil
end

function Update(scene, game_time, dt)
    if gScene == nil then
        return
    end
    gTime = gTime + dt
    UpdateEarth(dt)
    for k, leader in ipairs(gLeaders) do
        local target = (k == gSelected) and kSelectedScale or 1.0
        leader.scale = leader.scale + (target - leader.scale) * math.min(1.0, dt * 12.0)
        leader.root:SetScale(leader.scale, leader.scale)
        leader.root:SetTranslation(leader.base_x, leader.base_y + math.sin(gTime * 1.7 + k * 1.3) * kBobHeight)
        local c = (k == gSelected) and kGold or kDimmed
        leader.name:SetColor(base.Color4f:new(c[1], c[2], c[3], 1.0))
    end
end

function OnKeyDown(scene, symbol, modifier_bits)
    if gScene == nil then
        return
    end
    if gCreditsOpen then
        -- the credits: F1, Escape and Enter close them, nothing else works
        if symbol == wdk.Keys.F1 or symbol == wdk.Keys.Escape or symbol == wdk.Keys.Enter then
            Game:CloseUI(0)
        end
        return
    end
    if symbol == wdk.Keys.F1 then
        if not gStarting then
            gCreditsOpen = true
            Game:OpenUI('Credits')
        end
    elseif symbol == wdk.Keys.ArrowLeft then
        Select(gSelected - 1)
    elseif symbol == wdk.Keys.ArrowRight then
        Select(gSelected + 1)
    elseif symbol == wdk.Keys.Enter or symbol == wdk.Keys.Space then
        StartGame()
    elseif symbol == wdk.Keys.Escape then
        Game:Quit(0)
    end
end

-- The index of the leader that the point (in the scene) is over, or nil.
local function FindLeaderAt(x, y)
    for k, leader in ipairs(gLeaders) do
        local dx, dy = x - leader.base_x, y - leader.base_y
        local on_icon = dx * dx + dy * dy <= kHitRadius * kHitRadius
        local on_name = math.abs(dx) <= 120.0 and dy >= 50.0 and dy <= 90.0       -- the plate with the name is part of the button
        if on_icon or on_name then
            return k
        end
    end
    return nil
end

function OnMouseMove(scene, mouse)
    if gScene == nil or gCreditsOpen or mouse.scene_coord == nil then
        return
    end
    local index = FindLeaderAt(mouse.scene_coord.x, mouse.scene_coord.y)
    if index ~= nil then
        Select(index)
    end
end

function OnMousePress(scene, mouse)
    if gScene == nil or gCreditsOpen or mouse.scene_coord == nil then
        return
    end
    local index = FindLeaderAt(mouse.scene_coord.x, mouse.scene_coord.y)
    if index ~= nil then
        Select(index, true)
        StartGame()
    end
end

-- The credits UI: the flag is cleared when it has been closed (the key, the button), the button of the UI closes it.
function OnUIClose(scene, ui, result)
    if ui:GetName() == 'Credits' then
        gCreditsOpen = false
    end
end

function OnUIAction(scene, ui, action)
    if ui:GetName() == 'Credits' and action.name == 'close' and action.type == 'ButtonPress' then
        Game:CloseUI(0)
    end
end
