-- UI script of the Surrender UI (art/build_surrender.py): the sounds of the user interface. The game logic (surrender or go on) is in game.lua, which gets
-- the same actions.

local kHoverWidgets = { yes = true, no = true }

function OnUIOpen(ui)
    Audio:PlaySoundEffect('office_open')
end

function OnUIClose(ui, result)
    Audio:PlaySoundEffect('office_close')
end

function OnUIAction(ui, action)
    if (action.name == 'yes' or action.name == 'no') and action.type == 'ButtonPress' then
        Audio:PlaySoundEffect('click')
    end
end

function OnUINotify(ui, action)
    if action.type == 'MouseEnter' and kHoverWidgets[action.name] then
        Audio:PlaySoundEffect('hover')
    end
end
