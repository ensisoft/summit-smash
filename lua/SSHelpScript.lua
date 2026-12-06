-- UI script of the Help UI (art/build_help.py): the sounds of the user interface. The logic (the pages, open and close, the match clock) is in game.lua, which gets
-- the same actions.

local function IsButton(name)
    return name == 'close' or name == 'back' or string.sub(name, 1, 6) == 'topic_'
end

function OnUIOpen(ui)
    Audio:PlaySoundEffect('office_open')
end

function OnUIClose(ui, result)
    Audio:PlaySoundEffect('office_close')
end

function OnUIAction(ui, action)
    if IsButton(action.name) and action.type == 'ButtonPress' then
        Audio:PlaySoundEffect('click')
    end
end

function OnUINotify(ui, action)
    if action.type == 'MouseEnter' and IsButton(action.name) then
        Audio:PlaySoundEffect('hover')
    end
end
