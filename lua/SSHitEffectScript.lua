--
-- Hit effect script. The 'Hit Effect' entity (art/build_hit_effect.py) is a big word (a picture in the blocky letters of the menu) that slams into the
-- screen with, under it, the number of tiles of a combo (dynamic text in the pixel font). The comments of the leaders are in their HUDs (game.lua, Say). The game
-- script spawns it where the hit was and calls Setup (CallMethod(effect, 'Setup', ...)). The script animates it and kills it:
--   slam in  - the text starts big and slightly tilted and slams down to its size (fast, with a little overshoot), fading in
--   hold     - it stays
--   out      - it rises a bit and fades away
--

local kSlamTime = 0.18
local kOutTime  = 0.35
local kRise     = 36.0   -- how far it rises while it fades out, units

local gEffects = {}      -- the state of the effects by the instance id of the entity

local kWordBottom = 46.0 -- the bottom of the letters of the word and their shadow, in units of the effect
local kMinCount   = 0.8   -- the smallest size of the number of a combo on the screen, as a scale of the 32 px text

local function SetAlpha(effect, state, alpha)
    local c = state.colour
    state.word:GetDrawable():SetUniform('kBaseColor', base.Color4f:new(1.0, 1.0, 1.0, alpha))
    effect:FindNode('Count'):GetTextItem():SetColor(base.Color4f:new(c[1], c[2], c[3], alpha))
    effect:FindNode('CountShadow'):GetTextItem():SetColor(base.Color4f:new(0.05, 0.04, 0.08, alpha * 0.9))
end

-- Set up the effect: the word (the name of a picture, e.g. 'BOOM' or 'GAME OVER'), the colour of the number, the scale of the whole effect, how long it
-- holds and the number under the word of a combo (0 for none).
function Setup(effect, word, r, g, b, scale, hold, count)
    local root = effect:GetNode(0):GetTranslation()
    local word_node = effect:FindNode('Word_' .. string.gsub(word, ' ', '_'))
    if word_node == nil then
        Game:DebugPrint('No picture for the effect word: ' .. word)
        effect:Die()
        return
    end
    word_node:GetDrawable():SetVisible(true)
    local state = { time = 0.0, scale = scale, hold = hold, colour = { r, g, b }, x = root.x, y = root.y, tilt = (util.Random(0, 1) == 0) and 1.0 or -1.0,
                    word = word_node }
    gEffects[effect:GetId()] = state
    local count_text = (count ~= nil and count > 0) and string.format('x%d', count) or ''
    effect:FindNode('Count'):GetTextItem():SetText(count_text)
    effect:FindNode('CountShadow'):GetTextItem():SetText(count_text)
    -- the number stays readable when the effect is small: it is scaled up against the scale of the effect, and put under the letters of the word
    local kc = math.max(1.0, kMinCount / scale)
    local count_y = kWordBottom - 6.0 + 16.0 * kc
    for _, n in ipairs({ { 'Count', 0.0 }, { 'CountShadow', 3.0 } }) do
        local node = effect:FindNode(n[1])
        node:SetScale(kc, kc)
        node:SetTranslation(n[2] * kc, count_y + n[2] * kc)
    end
    SetAlpha(effect, state, 0.0)
    effect:GetNode(0):SetScale(scale * 2.5, scale * 2.5)
end

function Update(effect, game_time, dt)
    local state = gEffects[effect:GetId()]
    if state == nil or effect:HasBeenKilled() then
        return
    end
    state.time = state.time + dt
    local t = state.time
    local root = effect:GetNode(0)
    local scale, alpha, rise, tilt = state.scale, 1.0, 0.0, 0.0
    if t < kSlamTime then
        local p = t / kSlamTime
        local k = (1.0 - p) * (1.0 - p)
        scale = state.scale * (1.0 + 1.5 * k)
        tilt = state.tilt * 0.18 * k
        alpha = math.min(1.0, p * 3.0)
    elseif t < kSlamTime + state.hold then
        -- a little settle: the scale overshoots below 1 right after the slam
        local s = (t - kSlamTime) / 0.12
        if s < 1.0 then
            scale = state.scale * (1.0 - 0.06 * math.sin(s * math.pi))
        end
    elseif t < kSlamTime + state.hold + kOutTime then
        local q = (t - kSlamTime - state.hold) / kOutTime
        alpha = 1.0 - q
        rise = q * kRise
    else
        gEffects[effect:GetId()] = nil
        effect:Die()
        return
    end
    root:SetTranslation(state.x, state.y - rise)
    root:SetScale(scale, scale)
    root:SetRotation(tilt)
    SetAlpha(effect, state, alpha)
end
