--
-- CPU player script. The 'CPU Player' entity has no nodes that draw, it only holds the logic of the computer opponent.
--
-- The game script calls CallMethod(cpu, 'StartTurn') when it's the turn of the CPU. The CPU does its turn in small steps
-- so that the player can follow it: it looks at its cannons one by one (the CPU marker, an arrow, moves from cannon to
-- cannon, starting with a wrong one), picks one, turns the barrel to the aim (the cannon changes its angle in front of the player) and fires. The
-- load of the cannon is not shown to the player. After the shot the CPU hides the marker and tells the game with a game
-- event (from 'cpu', to 'game', message 'fired') that the shot is on its way. The game decides when the turn is over (when
-- the ball has landed).
--
-- Entities that the script uses (scene instance names):
--   CpuMarker                - the marker of the selected cannon (a 'Cannon Marker' entity)
--   Cpu_Cannon_<n>           - the cannons of the CPU
--   Player, Player_Cannon_<n> - the castle and the cannons that are shot at
--

local kNumCannons = 3
-- The physics that the cannon ball uses. Must be the same as in the cannon and the cannon ball scripts.
local kGravity        = 500.0
local kSpeedPerCharge = 600.0
local kMinAngle       = 5.0
local kMaxAngle       = 85.0
local kMaxCharge      = 2.0

-- The pace of the turn, seconds.
local kThinkTime      = 0.9   -- the pause before the CPU starts looking at the cannons
local kLookTime       = 0.7   -- how long the marker stays on a cannon that the CPU looks at
local kMarkerMoveTime = 0.3   -- how long the marker takes to move from one cannon to the next
local kAimSpeed       = 28.0  -- how fast the barrel turns, degrees per second
local kAimedPause     = 0.7   -- the pause when the aim is done, before firing
-- How far the aim is off: the angle error in degrees and the relative error of the load. The CPU is not a perfect shot.
local kAngleError     = 3.0
local kChargeError    = 0.06

local gScene   = nil
local gMarker  = nil
local gState   = 'idle'   -- idle, think, look, aim, aimed
local gTimer   = 0.0
local gLooks   = {}       -- the cannons (indices) that the CPU looks at before it picks the last one, in order
local gLookAt  = 0        -- how many of the looks are done
local gCannon  = nil      -- the cannon that was picked
local gWind = 0.0        -- the wind of the turn: acceleration, positive blows to the right
local kWindAllowance = 0.8 -- how much of the effect of the wind the CPU takes into account (it's not perfect)
local gMaxCharge = kMaxCharge -- the largest load that the gunpowder of the CPU allows, set by the game for every turn
local gTargetAngle  = 45.0
local gTargetCharge = 1.0
local gMarkerPlaced = false
local gSlot = -1         -- the cannon slot in turn (told by the game: the slots take turns like the ones of the player)
local kEmptyLookTime = 1.3 -- when the cannon of the slot is destroyed the marker stays at the empty spot this long, then the CPU passes

-- random float in range [min, max] built on the integer overload of util.Random
local function RandomFloat(min, max)
    return min + (max - min) * (util.Random(0, 10000) / 10000.0)
end

local function GetCannon(index)
    local cannon = gScene:FindEntity('Cpu_Cannon_' .. index)
    if cannon ~= nil and not cannon:HasBeenKilled() then
        return cannon
    end
    return nil
end

-- The indices of the cannons of the CPU that are still there.
local function GetLiveCannons()
    local list = {}
    for i=0, kNumCannons-1 do
        if GetCannon(i) ~= nil then
            table.insert(list, i)
        end
    end
    return list
end

local function Shuffle(list)
    for i=#list, 2, -1 do
        local j = util.Random(1, i)
        list[i], list[j] = list[j], list[i]
    end
    return list
end

-- Move the marker above the cannon. The first time it's put right at the cannon, after that the engine moves it
-- with a translation animation so that the arrow is seen to travel.
local function MoveMarkerToPosition(pos)
    local root = gMarker:GetNode(0)
    if not gMarkerPlaced then
        root:SetTranslation(pos.x, pos.y)
        gMarkerPlaced = true
        return
    end
    local animation = gMarker:CreateTranslationAnimation(root, glm.vec2:new(pos.x, pos.y), 'EaseInOutSine', 'Absolute', kMarkerMoveTime, 0.0)
    gMarker:PlayAnimation(animation)
end

local function MoveMarkerTo(cannon)
    MoveMarkerToPosition(cannon:GetNode(0):GetTranslation())
end

-- Pick what to shoot at: one of the cannons of the player or else the castle itself (a point in the middle of it).
local function PickTarget()
    local cannons = {}
    for i=0, kNumCannons-1 do
        local cannon = gScene:FindEntity('Player_Cannon_' .. i)
        if cannon ~= nil and not cannon:HasBeenKilled() then
            local pos = cannon:GetNode(0):GetTranslation()
            table.insert(cannons, { x = pos.x, y = pos.y - 10.0 })
        end
    end
    if #cannons > 0 and util.Random(1, 100) <= 60 then
        return cannons[util.Random(1, #cannons)]
    end
    local castle = gScene:FindEntity(State:GetValue('player_castle', 'Castle_Eagle'))
    if castle ~= nil then
        local pos = castle:GetNode(0):GetTranslation()
        return { x = pos.x, y = pos.y - 50.0 }
    end
    return nil
end

-- Find the angle that a ball fired with the speed from (x0, y0) lands on (x1, y1) with. Returns the high arc (the mountain is
-- in the way, a flat shot would hit it) in degrees, or nil if the target is out of reach with this speed.
local function SolveAngle(dx, dy, speed)
    -- dy = -dx * T + g * dx^2 * (1 + T^2) / (2 * v^2) with T = tan(angle), a quadratic equation of T
    local a = kGravity * dx * dx / (2.0 * speed * speed)
    local disc = dx * dx - 4.0 * a * (a - dy)
    if disc < 0.0 then
        return nil
    end
    local t = (dx + math.sqrt(disc)) / (2.0 * a)
    return math.deg(math.atan(t))
end

-- The same with the wind: the wind pushes the ball sideways during the flight. The CPU shoots to the left, so a wind that blows to the
-- left helps. The CPU estimates the flight time without the wind, works out how far the wind carries the ball and aims for a point that
-- much nearer or farther (kWindAllowance of it: the CPU is not perfect with the wind either).
local function SolveAngleWithWind(dx, dy, speed)
    local angle = SolveAngle(dx, dy, speed)
    if angle == nil or gWind == 0.0 then
        return angle
    end
    local t = dx / (speed * math.cos(math.rad(angle)))
    local help = -gWind                                   -- the acceleration along the direction of the shot (to the left)
    local corrected = dx - 0.5 * help * t * t * kWindAllowance
    if corrected < 40.0 then
        return angle
    end
    return SolveAngle(corrected, dy, speed) or angle
end

-- Work out the aim (angle and load) for the cannon: pick a target, a load for which the shot is possible and a high angle,
-- and then spoil it a little.
local function PlanShot(cannon)
    local target = PickTarget()
    local pos = cannon:GetNode(0):GetTranslation()
    local from_x, from_y = pos.x, pos.y - 20.0
    if target == nil then
        gTargetAngle, gTargetCharge = 60.0, 1.5
        return
    end
    local dx = math.abs(target.x - from_x)
    local dy = target.y - from_y
    for attempt=1, 30 do
        local charge = RandomFloat(math.min(0.8, gMaxCharge), gMaxCharge)
        local angle = SolveAngleWithWind(dx, dy, charge * kSpeedPerCharge)
        if angle ~= nil and angle >= 45.0 and angle <= 80.0 then
            gTargetAngle  = angle
            gTargetCharge = charge
            break
        end
        -- nothing found: the strongest shot at a high angle
        gTargetAngle  = SolveAngleWithWind(dx, dy, gMaxCharge * kSpeedPerCharge) or 60.0
        gTargetCharge = gMaxCharge
    end
    gTargetAngle  = math.max(kMinAngle, math.min(kMaxAngle, gTargetAngle + RandomFloat(-kAngleError, kAngleError)))
    gTargetCharge = math.max(0.1, math.min(gMaxCharge, gTargetCharge * (1.0 + RandomFloat(-kChargeError, kChargeError))))
    Game:DebugPrint(string.format('CPU plans: angle %.1f charge %.2f (target %.0f, %.0f)', gTargetAngle, gTargetCharge, target.x, target.y))
end

local function Post(message, value)
    local event = game.GameEvent:new()
    event.from    = 'cpu'
    event.to      = 'game'
    event.message = message
    event.value   = value or ''
    Game:PostEvent(event)
end

local function HideMarker()
    if gMarker ~= nil then
        gMarker:SetVisible(false)
    end
end

-- Called by the game when it's the turn of the CPU.
-- max_charge is the largest load that the gunpowder of the CPU allows.
-- The cannon of the slot in turn has been destroyed: the marker goes to the empty spot, the CPU looks at it for a moment and then passes.
function StartEmptyTurn(cpu, x, y)
    gMarkerPlaced = false
    gMarker:SetVisible(true)
    MoveMarkerToPosition({ x = x, y = y })
    gTimer = kEmptyLookTime
    gState = 'empty'
end

function StartTurn(cpu, max_charge, wind, slot)
    gWind = wind or 0.0
    gSlot = slot or gSlot
    gMaxCharge = math.min(kMaxCharge, max_charge or kMaxCharge)
    gLooks = Shuffle(GetLiveCannons())
    if #gLooks == 0 then
        Game:DebugPrint('CPU has no cannons left')
        gState = 'idle'
        Post('skipped')
        return
    end
    -- the CPU always starts with the wrong cannon: the marker goes to another cannon first, the CPU "thinks" about it and then moves
    -- the marker to the cannon that it really picks (the last one on the list). With only one cannon left there's no wrong one.
    local live = gLooks
    local picked = live[1]
    if GetCannon(gSlot) ~= nil then    -- the cannon of the slot in turn
        picked = gSlot
    end
    gLooks = {}
    if #live > 1 then
        local wrong = {}
        for _, i in ipairs(live) do
            if i ~= picked then table.insert(wrong, i) end
        end
        table.insert(gLooks, wrong[util.Random(1, #wrong)])
    end
    table.insert(gLooks, picked)
    gLookAt  = 0
    gCannon  = nil
    gTimer   = kThinkTime
    gState   = 'think'
    gMarkerPlaced = false
end

function BeginPlay(cpu, scene, map)
    gScene  = scene
    gMarker = scene:FindEntity('CpuMarker')
    gState  = 'idle'
    gMarkerPlaced = false
    gSlot = -1
    HideMarker()
end

function EndPlay(cpu, scene, map)
    gScene  = nil
    gMarker = nil
    gState  = 'idle'
end

function Update(cpu, game_time, dt)
    if gState == 'idle' or gScene == nil then
        return
    end
    if gState == 'empty' then
        gTimer = gTimer - dt
        if gTimer <= 0.0 then
            gState = 'idle'
            HideMarker()
            Post('skipped')
        end
        return
    end
    if gState == 'think' or gState == 'look' or gState == 'aimed' then
        gTimer = gTimer - dt
        if gTimer > 0.0 then
            return
        end
    end

    if gState == 'think' or gState == 'look' then
        -- go to the next cannon on the list. The last one is the one that the CPU picks.
        gLookAt = gLookAt + 1
        local cannon = GetCannon(gLooks[gLookAt])
        if cannon == nil then
            -- the cannon is gone (should not happen during the turn of the CPU), skip it
            if gLookAt >= #gLooks then
                gState = 'idle'
                Post('skipped')
            end
            return
        end
        gMarker:SetVisible(true)
        MoveMarkerTo(cannon)
        gTimer = kLookTime + (gMarkerPlaced and kMarkerMoveTime or 0.0)
        if gLookAt >= #gLooks then
            gCannon = cannon
            PlanShot(cannon)
            gState = 'aim'
        else
            gState = 'look'
        end
    elseif gState == 'aim' then
        -- wait for the marker to arrive, then turn the barrel and set the load
        gTimer = gTimer - dt
        if gTimer > 0.0 then
            return
        end
        if gCannon:HasBeenKilled() then
            gState = 'idle'
            HideMarker()
            Post('skipped')
            return
        end
        CallMethod(gCannon, 'SetCharge', gTargetCharge)
        local angle = gCannon.angle
        local step = kAimSpeed * dt
        if math.abs(gTargetAngle - angle) <= step then
            CallMethod(gCannon, 'SetAimAngle', gTargetAngle)
            gTimer = kAimedPause
            gState = 'aimed'
        elseif gTargetAngle > angle then
            CallMethod(gCannon, 'SetAimAngle', angle + step)
        else
            CallMethod(gCannon, 'SetAimAngle', angle - step)
        end
    elseif gState == 'aimed' then
        -- fire, the arrow is gone and the turn is over for the CPU. The game waits for the ball to land.
        gState = 'idle'
        HideMarker()
        CallMethod(gCannon, 'FireCannon')
        Post('fired', string.format('%.3f', gTargetCharge))
    end
end
