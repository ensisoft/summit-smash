--
-- King script. The 'King' entity (art/build_kings.py) is the leader of a castle as a king in the king slot of the castle. It has a sprite node for every
-- leader (KingEagle, KingBear, KingPanda, KingMoose, KingCat), only the node of the leader of the castle is shown.
--
-- The game script calls (CallMethod(king, 'Name', ...)):
--   SetLeader(king, map)  show the king of the leader. map is the leader icon map of the game: 'Eagle', 'Bear', 'Panda', 'Moose' or 'Cat'.
--   Worried(king)         the king is worried (a ball is coming or has hit the castle): wide eyes, open mouth, trembling
--   Cheer(king)           the king cheers (arms up)
--   Die(king)             the king dies: the crown flies off and he slumps. The last frame stays on the screen.
--   IsAlive(king)         returns true until the king has died
--   Reset(king)           the king is alive and well again (the idle animation)
-- The animations (the tracks of the entity) run the sprite cycles of the king material, the idle track makes the king blink now and then.
--
-- In the preview of the entity: the keys 1 (worried), 2 (cheer), 3 (die), 0 (reset) and 4 5 6 7 8 (the leader: eagle, bear, panda, moose, cat).
--

local kLeaderMaps = { 'Eagle', 'Bear', 'Panda', 'Moose', 'Cat' }
local gLeader = {} -- the leader map of each king by the instance id of the entity
local gDead = {}   -- the kings that have died, by the instance id

local function GetMap(king)
    return gLeader[king:GetId()] or kLeaderMaps[1]
end

-- The drawable of the king node of the leader.
local function GetDrawable(king, map)
    return king:FindNode('King' .. map):GetDrawable()
end

function SetLeader(king, map)
    gLeader[king:GetId()] = map
    for _, name in ipairs(kLeaderMaps) do
        GetDrawable(king, name):SetVisible(name == map)
    end
    GetDrawable(king, map):SetActiveTextureMap(map .. 'Idle')
end

function Worried(king)
    king:PlayAnimation('Worried')
end

function Cheer(king)
    king:PlayAnimation('Cheer')
end

-- Is the king alive? (the castle script asks it when a ball flies into the king slot)
function IsAlive(king)
    return not gDead[king:GetId()]
end

function Die(king)
    gDead[king:GetId()] = true
    -- the death runs once and then the king stays in its last frame: that's the 'Dead' map, it takes over when the cycle is over
    GetDrawable(king, GetMap(king)):SetActiveTextureMap(GetMap(king) .. 'Dead')
    king:PlayAnimation('Death')
end

function Reset(king)
    gDead[king:GetId()] = nil
    GetDrawable(king, GetMap(king)):SetActiveTextureMap(GetMap(king) .. 'Idle')
end

-- Try the animations in the preview of the entity.
function OnKeyDown(king, symbol, modifier_bits)
    if not PreviewMode then
        return
    end
    if symbol == wdk.Keys.Key1 then
        Worried(king)
    elseif symbol == wdk.Keys.Key2 then
        Cheer(king)
    elseif symbol == wdk.Keys.Key3 then
        Die(king)
    elseif symbol == wdk.Keys.Key0 then
        Reset(king)
    elseif symbol == wdk.Keys.Key4 then
        SetLeader(king, 'Eagle')
    elseif symbol == wdk.Keys.Key5 then
        SetLeader(king, 'Bear')
    elseif symbol == wdk.Keys.Key6 then
        SetLeader(king, 'Panda')
    elseif symbol == wdk.Keys.Key7 then
        SetLeader(king, 'Moose')
    elseif symbol == wdk.Keys.Key8 then
        SetLeader(king, 'Cat')
    end
end
