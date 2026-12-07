--
-- UI script of the Office UI (art/build_shop.py): the sounds of the user interface. The game logic (what is bought, the tax rate) is in game.lua, which gets
-- the same actions. The sounds (audio graphs, art/build_sounds.py):
--   office_open / office_close   the panel slides in / out
--   hover                        the pointer comes over a button or the tax box
--   click                        a button is pressed (CLOSE)
--   buy_coin + a sound of the item  a BUY button is pressed: buy_powder, buy_balls, buy_cannon, buy_repair, crowd_control (the whistle)
--   spin_tick                    the tax rate changes
--

-- The sound of the item that each BUY button buys, besides the coins.
local kBuySounds = {
    buy_powder = 'buy_powder',
    buy_balls  = 'buy_balls',
    buy_cannon = 'buy_cannon',
    buy_repair = 'buy_repair',
    buy_crowd  = 'crowd_control',
}

-- The widgets that make a sound when the pointer comes over them.
local kHoverWidgets = {
    buy_powder = true, buy_balls = true, buy_cannon = true, buy_repair = true, buy_crowd = true, close = true, tax = true, nuke = true,
}

function OnUIOpen(ui)
    Audio:PlaySoundEffect('office_open')
end

function OnUIClose(ui, result)
    Audio:PlaySoundEffect('office_close')
end

-- A button was pressed or a value changed.
function OnUIAction(ui, action)
    local sound = kBuySounds[action.name]
    if sound ~= nil and action.type == 'ButtonPress' then
        Audio:PlaySoundEffect('buy_coin')
        Audio:PlaySoundEffect(sound)
    elseif action.name == 'close' and action.type == 'ButtonPress' then
        Audio:PlaySoundEffect('click')
    elseif action.name == 'nuke' and action.type == 'ButtonPress' then
        Audio:PlaySoundEffect('denied') -- (a warning buzz for every press of the red button)
    elseif action.name == 'tax' and action.type == 'ValueChange' then
        Audio:PlaySoundEffect('spin_tick')
    end
end

-- Notifications: the pointer over a widget.
function OnUINotify(ui, action)
    if action.type == 'MouseEnter' and kHoverWidgets[action.name] then
        Audio:PlaySoundEffect('hover')
    end
end

-- The keyboard of the office (the UI has the flag WantsKeyEvents): PLUS / MINUS (or PAGE UP / PAGE DOWN) change the tax rate by a step, like the arrows of the spin box.
-- Setting the value of a widget in a script doesn't send an action (actions are only for what the user does with the mouse), so the spin box is only updated for the
-- eye and the game is told about the new tax rate through the state store (game.lua Update takes it).
local kTaxKeys = { [wdk.Keys.Plus] = 1, [wdk.Keys.PageUp] = 1, [wdk.Keys.Minus] = -1, [wdk.Keys.PageDown] = -1 }

function OnKeyDown(ui, symbol, modifier_bits)
    local step = kTaxKeys[symbol]
    if step == nil then
        return
    end
    local tax = ui:FindWidgetByName('tax')
    if tax ~= nil then
        local value = math.max(0.0, math.min(60.0, tax:GetValue() + step * 2.5))
        tax:SetValue(value)
        State:SetValue('office_tax', value)
        Audio:PlaySoundEffect('spin_tick')
    end
end
