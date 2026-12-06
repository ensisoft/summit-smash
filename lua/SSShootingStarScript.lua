--
-- Shooting star script. The 'Shooting Star' entity (art/build_shooting_star.py) is a bright streak with a tail that flies across the night sky. The game script spawns it
-- and calls Setup (CallMethod(star, 'Setup', ...)): the script moves it along a straight line, fades it in and out and kills it when its life is over.
--

local gStars = {}   -- the state of the stars by the instance id of the entity

-- x, y: the start (the head), dx, dy: the direction (a unit vector), speed: units per second, length: the scale of the streak (1 = 64 units), life: seconds.
function Setup(star, x, y, dx, dy, speed, length, life)
    local root = star:GetNode(0)
    root:SetTranslation(x, y)
    root:SetRotation(math.atan2(dy, dx)) -- the head of the streak is on the right (+x): it points the way it flies
    root:SetScale(length, length)
    gStars[star:GetId()] = { x = x, y = y, dx = dx, dy = dy, speed = speed, life = life, time = 0.0 }
    star:FindNode('Streak'):GetDrawable():SetUniform('kBaseColor', base.Color4f:new(1.0, 1.0, 1.0, 0.0))
end

function Update(star, game_time, dt)
    local state = gStars[star:GetId()]
    if state == nil or star:HasBeenKilled() then
        return
    end
    state.time = state.time + dt
    if state.time >= state.life then
        gStars[star:GetId()] = nil
        star:Die()
        return
    end
    local p = state.time / state.life
    state.x = state.x + state.dx * state.speed * dt
    state.y = state.y + state.dy * state.speed * dt
    star:GetNode(0):SetTranslation(state.x, state.y)
    -- it appears fast and fades slowly
    local alpha = math.min(1.0, p / 0.12) * (1.0 - p ^ 2)
    star:FindNode('Streak'):GetDrawable():SetUniform('kBaseColor', base.Color4f:new(1.0, 1.0, 1.0, alpha))
end
