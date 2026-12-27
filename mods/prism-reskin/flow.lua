-- PRISM RESKIN: keeps the original gameplay/rules exactly as-is.
-- Resource names are redirected to original generated presentation assets.
-- This decorator also passes the front-end's selected fighters into the
-- original start_match action, returns finished local matches to the
-- front-end, and draws an opt-in F10 move-guide overlay while a match waits.
-- Match, combat and AI modules are untouched.
return function(base)
    local controls = require("base/ui/controls")
    local guide = require("prism-reskin/move_guide")
    local PREFIX = "mods/prism-reskin/assets/"

    local function res(path)
        if type(path) ~= "string" then return path end
        local lower = path:lower()
        if lower:sub(1, 3) == "pe/" then
            return PREFIX .. "pe/" .. lower:sub(4) .. ".bmp"
        end
        if lower:match("%.bmp$") or lower:match("%.wav$") or lower:match("%.wma$") then
            return PREFIX .. "res/" .. lower
        end
        return path
    end

    local function presentation(context)
        local proxy = {}
        for key, value in pairs(context) do proxy[key] = value end
        local image, sprite, world_sprite, sound, music =
            context.image, context.sprite, context.world_sprite, context.sound, context.music
        proxy.image = function(resource, x, y, keyed)
            return image(res(resource), x, y, keyed)
        end
        proxy.sprite = function(resource, source, x, y, ...)
            return sprite(res(resource), source, x, y, ...)
        end
        proxy.world_sprite = function(resource, source, x, y, ...)
            return world_sprite(res(resource), source, x, y, ...)
        end
        proxy.sound = function(resource, volume, pan)
            return sound(res(resource), volume, pan)
        end
        proxy.music = function(kind, value)
            if type(value) == "string" then value = res(value) end
            return music(kind, value)
        end
        return proxy
    end

    -- The move-guide pages: one universal-commands card followed by every
    -- original fighter record (regular, hidden and NPC). Display commands use
    -- action names, so a remapped Controls page does not invalidate the list.
    local general_moves = {
        {name = "Punch / light combo", input = "ATTACK"},
        {name = "Jump attack", input = "JUMP, then ATTACK"},
        {name = "Running attack", input = "RUN, then ATTACK"},
        {name = "Dash attack", input = "DASH (double-tap direction), then ATTACK"},
        {name = "Weapon attack", input = "ATTACK while carrying a weapon"},
        {name = "Guard", input = "GUARD (hold)"},
        {name = "Character specials", input = "see each fighter card - use arrows to browse"},
    }
    local guide_pages = {{name = "UNIVERSAL ATTACKS", hidden = false, moves = general_moves}}
    for _, key in ipairs(guide.order) do
        guide_pages[#guide_pages + 1] = guide.fighters[key]
    end

    local function rgb(color)
        return math.floor(color / 65536) % 256, math.floor(color / 256) % 256, color % 256
    end
    local function box(ctx, x, y, w, h, color, alpha)
        local r, g, b = rgb(color)
        ctx.fill(x, y, w, h, r, g, b, alpha or 255)
    end
    local function frame(ctx, x, y, w, h, color)
        box(ctx, x, y, w, 1, color)
        box(ctx, x, y + h - 1, w, 1, color)
        box(ctx, x, y, 1, h, color)
        box(ctx, x + w - 1, y, 1, h, color)
    end
    local function guide_text(ctx, value, x, y, color, size, align)
        ctx.text(value, x, y, align or "left", size or 16, color or 0xf4f3ff,
            0x090b20, nil, true)
    end
    local function copy_keys(keys)
        local copied = {}
        for code, held in pairs(keys or {}) do if held then copied[code] = true end end
        return copied
    end
    local function read_raw(raw)
        local ok, input = pcall(controls.read, controls.current(), raw)
        if ok then return input end
        return nil
    end

    local function draw_guide(state, ctx)
        local help = state.prism_help
        local page = guide_pages[help.page] or guide_pages[1]
        local W, H = 794, 550
        -- Opaque dark board so labels stay readable over the live scene and HUD.
        for yy = 0, H - 1, 10 do
            local t = yy / H
            ctx.fill(0, yy, W, math.min(10, H - yy), math.floor(8 + 11 * t), math.floor(10 + 10 * t), math.floor(29 + 27 * t), 255)
        end
        box(ctx, 0, 0, W, 5, 0x55e7ff)
        box(ctx, 0, 0, 210, 5, 0xff77dc)
        box(ctx, 0, H - 5, W, 5, 0x5a58b8)
        guide_text(ctx, "MOVE GUIDE", 26, 14, 0xf8f5ff, 32)
        guide_text(ctx, "F10 close   |   LEFT/RIGHT or UP/DOWN: browse", 766, 24, 0x8eefff, 13, "right")
        box(ctx, 24, 74, 746, 416, 0x0e1536)
        frame(ctx, 24, 74, 746, 416, 0x4b61a8)
        box(ctx, 24, 74, 746, 35, 0x17214b)
        local heading = page.name .. (help.page > 1 and "" or "")
        guide_text(ctx, heading, 42, 81, 0x8eefff, 25)
        guide_text(ctx, "CARD " .. help.page .. " / " .. #guide_pages, 752, 86, 0xbfc7ee, 13, "right")
        if help.page == 1 then
            guide_text(ctx, "Works for every fighter.  Costs and special inputs for each character follow on the other cards.", 42, 117, 0xc4d0f4, 12)
            local y = 148
            for index, move in ipairs(page.moves) do
                if index % 2 == 1 then box(ctx, 36, y - 3, 722, 36, 0x141d42) end
                guide_text(ctx, move.name, 46, y, 0xf4f3ff, 16)
                guide_text(ctx, move.input, 748, y, 0x9be8ff, 14, "right")
                y = y + 39
            end
            guide_text(ctx, "FWD means toward the side your fighter faces. UP and DOWN are directional inputs.", 42, 428, 0xffdc8d, 13)
            guide_text(ctx, "Special-move names, inputs and costs follow the official LF2 v2.0a move list.", 42, 449, 0xbfc7ee, 12)
            guide_text(ctx, "Only the art and audio are new. Every attack, frame and AI decision is original OpenLF2.", 42, 468, 0xbfc7ee, 11)
        else
            guide_text(ctx, "Original LF2 v2.0a special-move inputs. Costs are the official MP / HP values.", 42, 117, 0xc4d0f4, 12)
            if page.hidden then guide_text(ctx, "HIDDEN / NPC FIGHTER", 752, 117, 0xff9de4, 12, "right") end
            local y = 151
            if #page.moves == 0 then
                box(ctx, 36, 152, 722, 61, 0x141d42)
                guide_text(ctx, "NO SPECIAL COMMAND MOVES", 46, 160, 0xffdc8d, 18)
                guide_text(ctx, "This fighter uses the universal attacks and weapons from the first card.", 46, 187, 0xc4d0f4, 13)
            else
                for index, move in ipairs(page.moves) do
                    if index % 2 == 1 then box(ctx, 36, y - 4, 722, 44, 0x141d42) end
                    local label = move.name .. (move.cost ~= "" and ("  (" .. move.cost .. ")") or "")
                    guide_text(ctx, label, 46, y + 3, 0xf4f3ff, 16)
                    guide_text(ctx, move.input, 748, y + 4, 0x9be8ff, 14, "right")
                    y = y + 46
                end
            end
            guide_text(ctx, "GUARD = Defend action, ATTACK = Attack action, JUMP = Jump action.", 42, 439, 0xffdc8d, 13)
            guide_text(ctx, "FWD = toward the side your fighter faces. UP and DOWN are directional inputs.", 42, 460, 0xbfc7ee, 12)
            guide_text(ctx, "MP is spent from the fighter's blue bar; insufficient MP cancels the command.", 42, 477, 0xbfc7ee, 11)
        end
        guide_text(ctx, "Gameplay waits while this guide is open.  Close with F10 or ESC, then play resumes.", 397, 509, 0xb8c6eb, 12, "center")
        local cx = math.max(0, math.min(state.pointer_x or 0, 778))
        local cy = math.max(0, math.min(state.pointer_y or 0, 526))
        ctx.image("pe/lf2_cursor", cx, cy, true)
    end

    local F10, ESC, LEFT, UP, RIGHT, DOWN = 121, 27, 37, 38, 39, 40
    local update, draw = base.update, base.draw

    function base.update(state, raw, context)
        if state.launch then state.launch._flow_state = state end
        if state.launch and state.launch.pending_characters then
            state.characters = state.launch.pending_characters
            state.launch.pending_characters = nil
        end
        state.prism_help = state.prism_help or {open = false, page = 1}
        state.prism_guide_keys = state.prism_guide_keys or {}
        local parsed = read_raw(raw)
        local keys = parsed and parsed.keys or {}
        local prev = state.prism_guide_keys
        local help = state.prism_help
        if help.open and state.active ~= "match" then help.open = false end
        if help.open then
            local f10 = keys[F10] and not prev[F10]
            local escape = keys[ESC] and not prev[ESC]
            if f10 or escape then
                help.open = false
                if escape then state.escape_held = true end
            else
                if (keys[LEFT] and not prev[LEFT]) or (keys[UP] and not prev[UP]) then
                    help.page = ((help.page - 2) % #guide_pages) + 1
                end
                if (keys[RIGHT] and not prev[RIGHT]) or (keys[DOWN] and not prev[DOWN]) then
                    help.page = (help.page % #guide_pages) + 1
                end
            end
            if parsed and parsed.pointer_x then state.pointer_x, state.pointer_y = parsed.pointer_x, parsed.pointer_y end
            state.prism_guide_keys = copy_keys(keys)
            return true
        end

        local result = update(state, raw, presentation(context))
        if state.active == "match" and keys[F10] and not prev[F10] then
            help.open, help.page = true, 1
        end
        state.prism_guide_keys = copy_keys(keys)

        -- A local match started by our clear front-end returns to that same
        -- front-end instead of the original atlas-heavy result/character pages.
        if state.launch and state.launch.return_to_prism
           and (state.active == "characters" or state.active == "title") then
            state.launch.return_to_prism = nil
            state.launch.page, state.launch.focus, state.launch.message = "menu", 1, nil
            state.launch.notice = "Round complete. Choose START LOCAL DUEL to play again."
            state.wait_release = true
            state.active = "launch"
            help.open = false
        end
        if state.active ~= "match" then help.open = false end
        return result
    end

    function base.draw(state, context)
        local proxy = presentation(context)
        draw(state, proxy)
        local help = state.prism_help
        if state.active == "match" and help and help.open then
            draw_guide(state, proxy)
        elseif state.active == "match" then
            -- A small, always-visible reminder; it is not a gameplay command.
            proxy.text("F10: MOVE GUIDE", 5, 532, "left", 11, 0xa5dfff, 0x090b20, nil, true)
        end
    end
    local describe = base.describe
    function base.describe(state)
        local line = describe(state)
        if state.prism_help and state.prism_help.open then
            line = line .. " prism_guide=open:" .. state.prism_help.page
        end
        return line
    end
    return base
end
