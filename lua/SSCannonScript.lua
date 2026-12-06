--
-- Cannon script. Shared by the 'Left Cannon' and the 'Right Cannon' entities.
--
-- Script variables (every cannon has its own values):
--   angle  - the aim angle in degrees above the horizontal, towards the direction
--            that the cannon is facing.
--   charge - how much gunpowder each shot takes. The launch speed of the cannon
--            ball is proportional to the charge.
--
-- Entity nodes:
--   barrel_pivot - the barrel rotates around this node. Setting the aim angle rotates it.
--   muzzle       - a marker at the mouth of the barrel, child of the barrel pivot.
--                  The cannon ball is spawned at this node when the cannon fires.
--
-- The functions can be called from other scripts with
--   CallMethod(cannon, 'FireCannon')
--
-- The class name of the cannon ball entity that is spawned when firing.
local kCannonballClass = 'Cannon Ball'
-- The scene render layer of the cannon ball. Must be the same as the layer of the cannons
-- and the castles, i.e. in front of the map and the background.
local kCannonballRenderLayer = 1
-- The name of the entity animation that is played when the cannon fires. It does the
-- recoil of the barrel and emits the smoke particles. Cannons that don't have this
-- animation (yet) just don't play anything.
local kFireAnimation = 'Fire'
-- The sound effect (an audio graph) of the shot.
local kFireSound = 'cannon_fire'

local kMinAngle = 5.0
local kMaxAngle = 85.0
local kMaxCharge = 2.0
-- The launch speed (scene units per second) that one unit of charge gives.
local kSpeedPerCharge = 600.0

local function Clamp(value, min, max)
    return math.max(min, math.min(max, value))
end

-- Returns 1.0 when the cannon faces right (+x) and -1.0 when it faces left (-x).
-- The right cannon is a mirrored copy of the left, its muzzle is at negative x.
local function GetFacing(cannon)
    local muzzle = cannon:FindNode('muzzle')
    if muzzle:GetTranslation().x < 0.0 then
        return -1.0
    end
    return 1.0
end

-- Rotate the barrel to match the angle script variable.
-- Positive rotation is clockwise on the screen (y grows down) so a cannon that
-- faces right needs a negative rotation to point the barrel up.
local function ApplyAngle(cannon)
    local pivot = cannon:FindNode('barrel_pivot')
    pivot:SetRotation(-GetFacing(cannon) * math.rad(cannon.angle))
end

-- Set the aim angle in degrees and turn the barrel.
function SetAimAngle(cannon, degrees)
    cannon.angle = Clamp(degrees, kMinAngle, kMaxAngle)
    ApplyAngle(cannon)
end

-- Set how much gunpowder each shot takes.
function SetCharge(cannon, charge)
    cannon.charge = Clamp(charge, 0.0, kMaxCharge)
end

-- Get the position of the muzzle in the scene.
function GetMuzzlePosition(cannon)
    -- the entity root node is not rotated or scaled, the barrel pivot is a child
    -- of the root and the muzzle is a child of the pivot.
    local root = cannon:GetNode(0):GetTranslation()
    local pivot = cannon:FindNode('barrel_pivot')
    local muzzle = cannon:FindNode('muzzle'):GetTranslation()
    local pivot_pos = pivot:GetTranslation()
    local angle = pivot:GetRotation()
    local cos = math.cos(angle)
    local sin = math.sin(angle)
    -- rotate the muzzle offset around the pivot
    local x = muzzle.x * cos - muzzle.y * sin
    local y = muzzle.x * sin + muzzle.y * cos
    return glm.vec2:new(root.x + pivot_pos.x + x, root.y + pivot_pos.y + y)
end

-- Get the velocity that the cannon ball leaves the muzzle with.
function GetLaunchVelocity(cannon)
    local angle = math.rad(cannon.angle)
    local speed = cannon.charge * kSpeedPerCharge
    -- y grows down so going up is negative y
    return glm.vec2:new(GetFacing(cannon) * math.cos(angle) * speed,
                        -math.sin(angle) * speed)
end

-- Fire the cannon. Plays the fire animation and spawns the cannon ball at the muzzle
-- and launches it with the current aim angle and charge.
-- Returns the cannon ball entity or nil if the ball could not be spawned.
function FireCannon(cannon)
    local position = GetMuzzlePosition(cannon)
    local velocity = GetLaunchVelocity(cannon)
    cannon:PlayAnimation(kFireAnimation)
    Game:DebugPrint(string.format(
                        'Fire! angle=%.1f charge=%.2f muzzle=(%.0f, %.0f) velocity=(%.0f, %.0f)',
                        cannon.angle, cannon.charge, position.x, position.y,
                        velocity.x, velocity.y))

    if ClassLib:FindEntityClass(kCannonballClass) == nil then
        Game:DebugPrint('No cannon ball entity class: ' .. kCannonballClass)
        return nil
    end
    local scene = cannon:GetScene()
    -- the render layer must be in front of the map (the map is on layer 1)
    return scene:SpawnEntity(kCannonballClass, {
        pos = position,
        layer = kCannonballRenderLayer,
        vars = {
            velocity = velocity
        }
    })
end

-- Called once when the game play begins for the entity in the scene.
function BeginPlay(cannon, scene, map)
    ApplyAngle(cannon)
end

-- Called once when the game play ends for the entity in the scene.
function EndPlay(cannon, scene, map)
end
