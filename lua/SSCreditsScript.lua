-- UI script of the Credits UI (art/build_credits.py): the sounds of the user interface. The menu scene script (SSMenuScript.lua) opens and closes the UI and handles
-- the keys and the CLOSE button.

function OnUIOpen(ui)
    Audio:PlaySoundEffect('office_open')
end

function OnUIClose(ui, result)
    Audio:PlaySoundEffect('office_close')
end

function OnUIAction(ui, action)
    if action.name == 'close' and action.type == 'ButtonPress' then
        Audio:PlaySoundEffect('click')
    end
end

function OnUINotify(ui, action)
    if action.type == 'MouseEnter' and action.name == 'close' then
        Audio:PlaySoundEffect('hover')
    end
end
