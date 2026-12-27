-- Test-only decorator: starts the same Versus match directly for state-trace comparison.
-- It is never loaded by the player launcher.
return function(base)
    local create = base.create
    function base.create(options)
        local state = create(options)
        local selection = require("base/ui/character_select")
        local chars = selection.create({mode = "versus"})
        local function find(name)
            for index, fighter in ipairs(chars.fighters) do
                if fighter.name == name then return index end
            end
            return 1
        end
        chars.slots[0].phase, chars.slots[0].fighter, chars.slots[0].team = 3, find("Davis"), 1
        chars.slots[4].phase, chars.slots[4].fighter, chars.slots[4].team = 3, find("Firzen"), 2
        state.characters = chars
        state.match = require("base/ui/match_screen").create(selection.match_options(chars))
        state.active = "match"
        state.wait_release = true
        return state
    end
    return base
end
