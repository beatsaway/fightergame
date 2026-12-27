-- PRISM RIOT front-end for the faithful OpenLF2 reskin.
--
-- This replaces only the original launch-screen presentation and its menu.
-- The Versus character-select screen is an in-place, per-player LF2-style
-- selection: each human uses their own control set, changes fighter/team
-- directly, confirms with Attack and steps back with Jump. When all joined
-- humans are ready a five-second countdown opens the total-fighter chooser;
-- the extra slots are created as original OpenLF2 CPU match entries.
local controls = require("base/ui/controls")
local constants = require("base/game/constants")
local catalog = require("base/game/catalog")

local screen = {}
local W, H = 794, 550
local KEYBOARD = constants.input_devices.keyboard
local MAX_SLOTS = 8
local MAX_HUMANS = 4
local COUNTDOWN_FRAMES = 150

local function rgb(color)
    return math.floor(color / 65536) % 256, math.floor(color / 256) % 256, color % 256
end

local function box(ctx, x, y, w, h, color, alpha)
    local r, g, b = rgb(color)
    ctx.fill(x, y, w, h, r, g, b, alpha or 255)
end

local function frame(ctx, x, y, w, h, color, alpha)
    box(ctx, x, y, w, 1, color, alpha)
    box(ctx, x, y + h - 1, w, 1, color, alpha)
    box(ctx, x, y, 1, h, color, alpha)
    box(ctx, x + w - 1, y, 1, h, color, alpha)
end

local function text(ctx, value, x, y, color, size, align, outline)
    ctx.text(value, x, y, align or "left", size or 16, color or 0xf4f3ff,
        outline == false and nil or 0x090b20, nil, true)
end

local function key_label(code)
    local named = {[8] = "Backspace", [9] = "Tab", [13] = "Enter", [27] = "Esc", [32] = "Space",
        [37] = "LT", [38] = "UP", [39] = "RT", [40] = "DN", [45] = "Insert", [46] = "Delete",
        [106] = "Num*", [107] = "Num+", [109] = "Num-", [110] = "Num.", [111] = "Num/",
        [186] = ";", [187] = "=", [188] = ",", [189] = "-", [190] = ".", [191] = "/",
        [192] = "`", [219] = "[", [220] = "\\", [221] = "]", [222] = "'"}
    if named[code] then return named[code] end
    if code >= 48 and code <= 57 then return string.char(code) end
    if code >= 65 and code <= 90 then return string.char(code) end
    if code >= 96 and code <= 105 then return "Num" .. tostring(code - 96) end
    if code >= 112 and code <= 123 then return "F" .. tostring(code - 111) end
    return "Key " .. tostring(code)
end

-- Four non-overlapping local keyboard sets. Each human player owns one set.
-- Action order in the original controls module: up, down, left, right, attack, jump, defend.
local RECOMMENDED = {
    [1] = {87, 83, 65, 68, 74, 75, 76},          -- WASD, J attack, K jump, L guard
    [2] = {38, 40, 37, 39, 188, 190, 191},       -- arrows, , attack, . jump, / guard
    [3] = {104, 98, 100, 102, 101, 96, 107},     -- Num8/2/4/6, Num5 attack, Num0 jump, Num+
    [4] = {84, 71, 70, 72, 82, 89, 85},          -- T/G/F/H, R attack, Y jump, U guard
}
local ACTION_LABELS = {"UP", "DOWN", "LEFT", "RIGHT", "ATTACK", "JUMP", "GUARD"}

local TEAM_INFO = {
    [0] = {label = "SOLO", color = 0xd9e1ff, bg = 0x2a3159, hover = 0x3d4a7f},
    [1] = {label = "RED", color = 0xffc0c0, bg = 0x682a3a, hover = 0x8c3950},
    [2] = {label = "BLUE", color = 0xc5dbff, bg = 0x234783, hover = 0x3262af},
    [3] = {label = "GREEN", color = 0xc4ffd6, bg = 0x215a42, hover = 0x2e7e5d},
    [4] = {label = "GOLD", color = 0xffeeae, bg = 0x66501f, hover = 0x8c702e},
}
local PANEL_ACCENTS = {0x5de5ff, 0xff88de, 0xffd66b, 0x7bf0b2}

local function apply_recommended(editing)
    for player = 1, MAX_HUMANS do
        editing.sets[player].device = KEYBOARD
        for index = 1, 7 do editing.sets[player].keys[index] = RECOMMENDED[player][index] end
        editing.sets[player].buttons = {0, 1, 2}
    end
    return editing
end

local function ensure_defaults()
    local stored = engine.read_settings()
    if stored == nil or stored.controls == nil then
        local editing = controls.copy(controls.current())
        apply_recommended(editing)
        local ok, problem = controls.save(editing)
        if not ok then return tostring(problem or "could not save controls") end
        return "Recommended controls ready: P1 WASD+JKL, P2 arrows+,./, P3 Num8/2/4/6+5/0/+, P4 T/F/G/H+R/Y/U"
    end
end

local function new_slots()
    local slots = {}
    for index = 1, MAX_SLOTS do
        slots[index] = {phase = index <= MAX_HUMANS and "empty" or "reserved", fighter = 0, team = 0}
    end
    return slots
end

local function reset_selection(state)
    state.slots = new_slots()
    state.countdown = COUNTDOWN_FRAMES
    state.prev_actions = {}
    state.human_count, state.total = nil, nil
    state.picker_slot, state.lobby_message = nil, nil
end

function screen.create(options)
    local state = {page = "menu", focus = 1, pointer_x = 0, pointer_y = 0, prev_keys = {},
        prism_launch = true, notice = ensure_defaults() or options.problem}
    state.fighters = catalog.load()
    state.choices = {0}
    for index, fighter in ipairs(state.fighters) do
        -- Every real character record, including hidden and NPC fighters.
        -- Template (record 0) is not a fighter.
        if fighter.record >= 1 then state.choices[#state.choices + 1] = index end
    end
    reset_selection(state)
    return state
end

local function copy_keys(keys)
    local copied = {}
    for code, held in pairs(keys or {}) do if held then copied[code] = true end end
    return copied
end

local function new_key(input, previous)
    for code, held in pairs(input.keys or {}) do
        if held and not (previous or {})[code] then return code end
    end
end

local function inside(input, x, y, w, h)
    return input.pointer_x >= x and input.pointer_x < x + w
        and input.pointer_y >= y and input.pointer_y < y + h
end

local function draw_background(ctx, with_squares)
    for y = 0, H - 1, 10 do
        local t = y / H
        ctx.fill(0, y, W, math.min(10, H - y), math.floor(8 + 13 * t),
            math.floor(10 + 13 * t), math.floor(30 + 34 * t), 255)
    end
    box(ctx, 0, 0, W, 5, 0x55e7ff)
    box(ctx, 0, 0, 180, 5, 0xff77dc)
    box(ctx, 0, H - 5, W, 5, 0x5a58b8)
    if with_squares then
        for i = 0, 8 do
            local x = 620 + i * 20
            box(ctx, x, 34, 9, 9, i % 2 == 0 and 0x55e7ff or 0xff77dc)
        end
    end
end

local function draw_logo(ctx)
    text(ctx, "PRISM RIOT", 52, 39, 0xf8f5ff, 52, "left", 0x121639)
    text(ctx, "FAITHFUL OPENLF2 RESKIN", 56, 108, 0x79e8ff, 16)
    text(ctx, "LOCAL PLAY", 742, 46, 0xff9de4, 16, "right")
end

local function draw_button(ctx, input, label, x, y, w, h, focused, accent)
    local hover = inside(input, x, y, w, h)
    local active = focused or hover
    box(ctx, x + 4, y + 5, w, h, 0x030513, 150)
    box(ctx, x, y, w, h, active and accent or 0x1d2654)
    frame(ctx, x, y, w, h, active and 0xffffff or 0x6374b6, 255)
    if active then box(ctx, x, y, 7, h, accent) end
    text(ctx, label, x + 24, y + math.floor((h - 22) / 2), active and 0xffffff or 0xe4e7ff, 21)
end

local function p_keys(player)
    local settings = controls.current()
    local set = settings.sets[player]
    local parts = {}
    for index = 1, 7 do parts[index] = key_label(set.keys[index]) end
    return parts
end

local function draw_controls_hint(ctx, y)
    local p1, p2 = p_keys(1), p_keys(2)
    box(ctx, 446, y, 290, 126, 0x11183c)
    frame(ctx, 446, y, 290, 126, 0x536ab7)
    text(ctx, "QUICK CONTROLS", 456, y + 6, 0x8eefff, 14)
    text(ctx, "P1  " .. p1[1] .. " " .. p1[3] .. " " .. p1[2] .. " " .. p1[4]
        .. "   " .. p1[5] .. " attack   " .. p1[6] .. " jump   " .. p1[7] .. " guard", 456, y + 27, 0xf4f3ff, 11)
    text(ctx, "P2  " .. p2[1] .. " " .. p2[2] .. " " .. p2[3] .. " " .. p2[4]
        .. "   " .. p2[5] .. " attack   " .. p2[6] .. " jump   " .. p2[7] .. " guard", 456, y + 45, 0xf4f3ff, 11)
    text(ctx, "Four local sets (P1-P4). P3/P4 and remapping: CONTROLS.", 456, y + 68, 0xc8d5f4, 11)
    text(ctx, "Each human selects in place with their own keys.", 456, y + 84, 0xc8d5f4, 11)
    text(ctx, "In a match: F10 opens the MOVE GUIDE.", 456, y + 104, 0xffdc8d, 12)
end

local function draw_menu(state, input, ctx)
    draw_logo(ctx)
    text(ctx, "Up to 8 fighters. Local humans and CPU.", 56, 145, 0xc6d0f2, 16)
    draw_button(ctx, input, "START LOCAL DUEL", 52, 185, 348, 66, state.focus == 1, 0x2e52b7)
    draw_button(ctx, input, "CONTROLS", 52, 270, 348, 54, state.focus == 2, 0x49338e)
    draw_button(ctx, input, "EXIT TO DESKTOP", 52, 342, 348, 50, state.focus == 3, 0x4b315a)
    text(ctx, "Press ATTACK to join. Pick fighter and team in place.", 56, 407, 0xb8c5e8, 12)
    box(ctx, 52, 438, 348, 62, 0x151b39)
    frame(ctx, 52, 438, 348, 62, 0x445b9b)
    text(ctx, "UP / DOWN: select     ENTER: activate", 67, 446, 0xffdc8d, 13)
    text(ctx, "Mouse clicks work on every button.", 67, 467, 0xffdc8d, 13)
    box(ctx, 432, 149, 318, 333, 0x0f1537)
    frame(ctx, 432, 149, 318, 333, 0x4b61a8)
    text(ctx, "HOW TO PLAY", 450, 165, 0x8eefff, 17)
    local steps = {"1.  START LOCAL DUEL", "2.  Each human presses ATTACK to join", "3.  LEFT/RIGHT changes, ATTACK confirms", "4.  Countdown -> pick total fighters"}
    for index, step in ipairs(steps) do
        text(ctx, step, 450, 194 + (index - 1) * 24, 0xf4f3ff, 14)
    end
    text(ctx, "Original damage, timing, hitboxes and AI.", 450, 300, 0xbfc7ee, 13)
    text(ctx, "Only the art, audio and menus are new.", 450, 318, 0xff9de4, 13)
    draw_controls_hint(ctx, 346)
    if state.notice then text(ctx, state.notice, 397, 515, 0xffd67d, 12, "center") end
end

local function control_panel_rect(player)
    local column, row = (player - 1) % 2, math.floor((player - 1) / 2)
    return 18 + column * 396, 84 + row * 188, 378, 180
end

local function draw_controls(state, input, ctx)
    text(ctx, "CONTROLS - FOUR LOCAL KEYBOARD SETS", 28, 18, 0xf8f5ff, 32)
    text(ctx, "Click a key box, then press the key you want.  Esc cancels a capture; SAVE & BACK returns to the menu.", 30, 58, 0xc4d0f4, 12)
    for player = 1, MAX_HUMANS do
        local px, py = control_panel_rect(player)
        local accent = PANEL_ACCENTS[player]
        box(ctx, px, py, 378, 180, 0x0f1537)
        frame(ctx, px, py, 378, 180, accent)
        text(ctx, "PLAYER " .. player, px + 12, py + 5, accent, 17)
        text(ctx, "Keyboard set " .. player, px + 366, py + 8, 0xaebbe1, 11, "right")
        for index = 1, 7 do
            local y = py + 30 + (index - 1) * 20
            local key = state.editing.sets[player].keys[index]
            local capturing = state.capture and state.capture.player == player and state.capture.index == index
            text(ctx, ACTION_LABELS[index], px + 12, y + 1, 0xdde4ff, 12)
            local hovered = state.capture == nil and inside(input, px + 206, y, 158, 19)
            box(ctx, px + 206, y, 158, 19, capturing and 0x80502a or (hovered and 0x30458b or 0x1a2450))
            frame(ctx, px + 206, y, 158, 19, capturing and 0xffd376 or (hovered and 0xffffff or 0x5d70b3))
            text(ctx, capturing and "PRESS A KEY..." or key_label(key), px + 285, y + 1,
                capturing and 0xffffff or 0xf4f3ff, 12, "center")
        end
    end
    local hover_reset = state.capture == nil and inside(input, 18, 466, 260, 38)
    local hover_back = state.capture == nil and inside(input, 414, 466, 200, 38)
    box(ctx, 18, 466, 260, 38, hover_reset and 0x533d87 or 0x1f2858)
    frame(ctx, 18, 466, 260, 38, hover_reset and 0xffffff or 0x6d79bd)
    text(ctx, "RECOMMENDED DEFAULTS", 148, 475, 0xffffff, 15, "center")
    box(ctx, 414, 466, 200, 38, hover_back and 0x294691 or 0x1a2450)
    frame(ctx, 414, 466, 200, 38, hover_back and 0xffffff or 0x6374b6)
    text(ctx, "SAVE & BACK", 514, 475, 0xffffff, 16, "center")
    if state.capture then
        text(ctx, "PRESS ANY KEY FOR " .. ACTION_LABELS[state.capture.index] .. "  -  ESC cancels", 400, 510, 0xffdf8a, 13, "center")
    elseif state.notice then
        text(ctx, state.notice, 400, 512, 0xffdf8a, 12, "center")
    end
end

local function choice_name(state, index)
    if index == 0 then return "Random" end
    return state.fighters[index].name
end

local function ready_count(state)
    local count = 0
    for index = 1, MAX_HUMANS do
        if state.slots[index].phase == "ready" then count = count + 1 end
    end
    return count
end

local function all_joined_ready(state)
    if ready_count(state) == 0 then return false end
    for index = 1, MAX_HUMANS do
        local phase = state.slots[index].phase
        if phase ~= "empty" and phase ~= "ready" then return false end
    end
    return true
end

local function slot_rect(index)
    local column, row = (index - 1) % 4, math.floor((index - 1) / 4)
    return 16 + column * 190, 106 + row * 163, 182, 153
end

local function draw_slot_card(state, ctx, index)
    local slot = state.slots[index]
    local x, y, w, h = slot_rect(index)
    local accent = PANEL_ACCENTS[index <= 4 and index or 4]
    local active = slot.phase == "fighter" or slot.phase == "team" or slot.phase == "ready"
    local focus = slot.phase == "fighter" or slot.phase == "team"
    local bg = focus and 0x162a56 or (slot.phase == "ready" and 0x123d39 or 0x0e1430)
    box(ctx, x + 3, y + 4, w, h, 0x030513, 160)
    box(ctx, x, y, w, h, bg)
    frame(ctx, x, y, w, h, slot.phase == "ready" and 0x70e7bd or (active and accent or 0x3c4672))
    text(ctx, "P" .. index, x + 10, y + 2, active and 0xffffff or 0x9ba7cc, 23)
    if index > MAX_HUMANS then
        text(ctx, "CPU SLOT", x + w / 2, y + 54, 0x7785af, 15, "center")
        text(ctx, "Filled after the countdown", x + w / 2, y + 86, 0x5e6a90, 10, "center")
        return
    end
    local phase = slot.phase
    if phase == "empty" then
        local attack = key_label(controls.current().sets[index].keys[5])
        text(ctx, "PRESS ATTACK KEY", x + w / 2, y + 39, 0xbfd2f7, 11, "center")
        text(ctx, attack, x + w / 2, y + 56, 0xffdc8d, 30, "center")
        text(ctx, "TO JOIN", x + w / 2, y + 105, 0xbfd2f7, 12, "center")
    elseif phase == "fighter" then
        text(ctx, "CHOOSE FIGHTER", x + w - 8, y + 9, accent, 10, "right")
        local name = choice_name(state, slot.fighter)
        text(ctx, name, x + w / 2, y + 40, slot.fighter == 0 and 0xffa4e8 or 0xffffff, 23, "center")
        text(ctx, "LEFT / RIGHT: change", x + w / 2, y + 86, 0xbfe5ff, 11, "center")
        text(ctx, "ATTACK: confirm   JUMP: back", x + w / 2, y + 106, 0xd5dcf6, 10, "center")
    elseif phase == "team" then
        local team = TEAM_INFO[slot.team]
        text(ctx, "CHOOSE TEAM", x + w - 8, y + 9, accent, 10, "right")
        text(ctx, team.label, x + w / 2, y + 39, team.color, 25, "center")
        text(ctx, "Fighter: " .. choice_name(state, slot.fighter), x + w / 2, y + 75, 0xd5def7, 12, "center")
        text(ctx, "LEFT / RIGHT: change", x + w / 2, y + 97, 0xbfe5ff, 11, "center")
        text(ctx, "ATTACK: ready   JUMP: back", x + w / 2, y + 116, 0xd5dcf6, 10, "center")
    elseif phase == "ready" then
        local team = TEAM_INFO[slot.team]
        text(ctx, "READY", x + w - 8, y + 9, 0x8df1c6, 12, "right")
        text(ctx, choice_name(state, slot.fighter), x + w / 2, y + 38, 0xffffff, 24, "center")
        text(ctx, "TEAM: " .. team.label, x + w / 2, y + 83, team.color, 18, "center")
        text(ctx, "JUMP: undo", x + w / 2, y + 119, 0xb9d5cf, 11, "center")
    end
end

local function player_keys_line(player)
    local set = controls.current().sets[player]
    return "P" .. player .. "  L/R: " .. key_label(set.keys[3]) .. "/" .. key_label(set.keys[4])
        .. "   ATK: " .. key_label(set.keys[5]) .. "   JMP: " .. key_label(set.keys[6])
end

local function draw_select(state, ctx)
    text(ctx, "VERSUS - CHOOSE YOUR FIGHTER", 24, 18, 0xf8f5ff, 30)
    text(ctx, "Press ATTACK to join. LEFT/RIGHT changes fighter or team. ATTACK confirms. JUMP undoes.", 26, 62, 0xc4d0f4, 13)
    local ready = ready_count(state)
    if state.countdown < COUNTDOWN_FRAMES and all_joined_ready(state) and state.countdown > 0 then
        text(ctx, "STARTING IN", 780, 20, 0xffe7ad, 12, "right")
        text(ctx, tostring(math.ceil(state.countdown / 30)), 780, 34, 0xffdc8d, 32, "right")
    elseif ready == 0 then
        text(ctx, "WAITING FOR PLAYERS", 780, 30, 0xaebbe1, 14, "right")
    else
        text(ctx, "WAITING FOR CONFIRMATIONS", 780, 30, 0xffdc8d, 13, "right")
    end
    for index = 1, MAX_SLOTS do draw_slot_card(state, ctx, index) end
    text(ctx, "Each human uses their own set. Unjoined free slots become AI after the total is chosen.", 397, 430, 0xaebbe1, 11, "center")
    for index = 1, MAX_HUMANS do
        local column, row = (index - 1) % 2, math.floor((index - 1) / 2)
        text(ctx, player_keys_line(index), 17 + column * 393, 448 + row * 17, PANEL_ACCENTS[index], 10)
    end
    text(ctx, "ESC: main menu    |    after all joined humans are READY: 5-second countdown -> total fighters", 397, 487, 0x8fa2d0, 11, "center")
    if state.lobby_message then text(ctx, state.lobby_message, 397, 510, 0xffdc8d, 11, "center") end
end

local function draw_total(ctx, state)
    box(ctx, 0, 0, W, H, 0x030616, 190)
    box(ctx, 140, 146, 514, 258, 0x0e1536)
    frame(ctx, 140, 146, 514, 258, 0xffcf70)
    text(ctx, "TOTAL FIGHTERS IN THIS FIGHT", 397, 163, 0xffe7ad, 24, "center")
    text(ctx, "LEFT / RIGHT to change", 397, 194, 0x9fe8ff, 12, "center")
    text(ctx, "<", 217, 208, 0x9fe8ff, 40, "center")
    text(ctx, tostring(state.total), 397, 202, 0xffffff, 52, "center")
    text(ctx, ">", 577, 208, 0x9fe8ff, 40, "center")
    local cpu = state.total - state.human_count
    text(ctx, "HUMANS: " .. state.human_count .. "     +     CPU AI: " .. cpu, 397, 273, 0xffe7ad, 22, "center")
    text(ctx, cpu == 0 and "No computer fighters will be added." or (cpu .. " original OpenLF2 CPU fighter" .. (cpu == 1 and "" or "s") .. " will be added with random fighters."), 397, 305, 0xc4d0f4, 13, "center")
    text(ctx, "The CPU slots use the original OpenLF2 AI, moves, damage and timing.", 397, 326, 0xc4d0f4, 12, "center")
    text(ctx, "ATTACK: start the fight     JUMP: back to character select", 397, 354, 0x9fe8ff, 14, "center")
    text(ctx, "At least 2 fighters total.", 397, 379, 0xaebbe1, 11, "center")
end

function screen.draw(state, context)
    context.viewport(W, H, 16, 32, 108)
    local input = {pointer_x = state.pointer_x or 0, pointer_y = state.pointer_y or 0}
    draw_background(context, state.page == "menu")
    if state.page == "menu" then
        draw_menu(state, input, context)
    elseif state.page == "controls" then
        draw_controls(state, input, context)
    elseif state.page == "total" then
        draw_select(state, context)
        draw_total(context, state)
    else
        draw_select(state, context)
    end
    local cx = math.max(0, math.min(state.pointer_x or 0, W - 16))
    local cy = math.max(0, math.min(state.pointer_y or 0, H - 24))
    context.image("pe/lf2_cursor", cx, cy, true)
end

local function choice_position(state, fighter)
    for position, index in ipairs(state.choices) do
        if index == fighter then return position end
    end
    return 1
end

local function cycle_fighter(state, slot, delta)
    local position = choice_position(state, slot.fighter)
    position = ((position - 1 + delta) % #state.choices) + 1
    slot.fighter = state.choices[position]
end

local function action_edges(state, input)
    local current, previous = {}, state.prev_actions or {}
    for player = 1, MAX_HUMANS do current[player] = input[player - 1] or "" end
    local function pressed(player, key)
        if not current[player]:find(key, 1, true) then return false end
        return not (previous[player] or ""):find(key, 1, true)
    end
    return current, pressed
end

local start_match
local function update_select_actions(state, input, context, fresh)
    if fresh[27] then
        state.page, state.focus, state.lobby_message = "menu", 1, nil
        return
    end
    local current, pressed = action_edges(state, input)
    if state.page == "lobby" then
        for player = 1, MAX_HUMANS do
            local slot = state.slots[player]
            if slot.phase == "empty" then
                if pressed(player, "c") then
                    slot.phase, slot.fighter = "fighter", slot.fighter or 0
                    state.lobby_message = nil
                end
            elseif slot.phase == "fighter" then
                if pressed(player, "l") then cycle_fighter(state, slot, -1)
                elseif pressed(player, "r") then cycle_fighter(state, slot, 1)
                elseif pressed(player, "c") then slot.phase = "team"
                elseif pressed(player, "b") then slot.phase = "empty" end
            elseif slot.phase == "team" then
                if pressed(player, "l") then slot.team = (slot.team + 4) % 5
                elseif pressed(player, "r") then slot.team = (slot.team + 1) % 5
                elseif pressed(player, "c") then slot.phase = "ready"
                elseif pressed(player, "b") then slot.phase = "fighter" end
            elseif slot.phase == "ready" then
                if pressed(player, "b") then slot.phase = "team" end
            end
        end
        state.prev_actions = current
        local ready = ready_count(state)
        if ready > 0 and all_joined_ready(state) then
            state.countdown = state.countdown - 1
            if state.countdown <= 0 then
                state.human_count = ready
                state.total = math.max(ready, 2)
                state.page = "total"
                state.countdown = 0
            end
        else
            state.countdown = COUNTDOWN_FRAMES
        end
    elseif state.page == "total" then
        local left, right, confirm, back = false, false, false, false
        for player = 1, MAX_HUMANS do
            left = left or pressed(player, "l")
            right = right or pressed(player, "r")
            confirm = confirm or pressed(player, "c")
            back = back or pressed(player, "b")
        end
        state.prev_actions = current
        local minimum, maximum = math.max(state.human_count, 2), MAX_SLOTS
        if left then state.total = ((state.total - minimum - 1) % (maximum - minimum + 1)) + minimum end
        if right then state.total = ((state.total - minimum + 1) % (maximum - minimum + 1)) + minimum end
        if back then
            state.page, state.countdown, state.lobby_message = "lobby", COUNTDOWN_FRAMES, nil
        elseif confirm then
            state.page = "starting"
            start_match(state, context)
        end
    end
    -- The total popup uses the current action state on its first frame; keep it
    -- in sync when the page changed during this update as well.
    state.prev_actions = current
end

local function random_fighter(state, taken)
    local candidates = {}
    local limit = constants.record_id_ranges.random_fighter_end_exclusive
    for index, fighter in ipairs(state.fighters) do
        if fighter.record >= 1 and fighter.id < limit and not taken[index] then candidates[#candidates + 1] = index end
    end
    if #candidates == 0 then
        for index, fighter in ipairs(state.fighters) do
            if fighter.record >= 1 and fighter.id < limit then candidates[#candidates + 1] = index end
        end
    end
    return candidates[engine.random(#candidates) + 1]
end

start_match = function(state, context)
    local selection = require("base/ui/character_select")
    local characters = selection.create({mode = "versus"})
    local taken = {}
    for index = 1, MAX_HUMANS do
        local slot = state.slots[index]
        if slot.phase == "ready" and slot.fighter ~= 0 then taken[slot.fighter] = true end
    end
    for index = 1, MAX_HUMANS do
        local slot = state.slots[index]
        local target = characters.slots[index - 1]
        if slot.phase == "ready" then
            local fighter = slot.fighter
            if fighter == 0 then
                fighter = random_fighter(state, taken)
                taken[fighter] = true
            end
            target.phase, target.fighter, target.team = 3, fighter, slot.team
        else
            target.phase, target.fighter, target.team = 0, 0, 0
        end
    end
    local cpu_needed = state.total - state.human_count
    for index = 1, MAX_SLOTS do
        if cpu_needed <= 0 then break end
        local target = characters.slots[index - 1]
        if target.phase == 0 then
            local fighter = random_fighter(state, taken)
            taken[fighter] = true
            target.phase, target.fighter, target.team = 13, fighter, 0
            cpu_needed = cpu_needed - 1
        end
    end
    state.last_roster = {}
    for index = 1, MAX_SLOTS do
        local target = characters.slots[index - 1]
        state.last_roster[index] = {mode = target.phase >= 11 and "cpu" or (target.phase > 0 and "human" or "off"),
            fighter = target.fighter, team = target.team}
    end
    if state._flow_state then state._flow_state.characters = characters end
    state.return_to_prism = true
    state.lobby_message = nil
    context.action("start_match")
end

local function capture_key(state, code)
    local capture = state.capture
    if code == 27 then
        state.capture = nil
        state.notice = "Key capture cancelled."
        return
    end
    state.editing.sets[capture.player].keys[capture.index] = code
    state.capture = nil
    local ok, problem = controls.save(state.editing)
    state.notice = ok and ("Saved: Player " .. capture.player .. " " .. ACTION_LABELS[capture.index] .. " = " .. key_label(code))
        or ("Could not save controls: " .. tostring(problem))
end

local function update_controls(state, input)
    if state.capture then
        local code = new_key(input, state.prev_keys)
        if code then capture_key(state, code) end
        return
    end
    if input.click then
        for player = 1, MAX_HUMANS do
            local px, py = control_panel_rect(player)
            for index = 1, 7 do
                if inside(input, px + 206, py + 30 + (index - 1) * 20, 158, 19) then
                    state.capture = {player = player, index = index}
                    state.notice = nil
                    return
                end
            end
        end
        if inside(input, 18, 466, 260, 38) then
            local editing = controls.copy(controls.current())
            apply_recommended(editing)
            local ok, problem = controls.save(editing)
            state.editing = controls.copy(controls.current())
            state.notice = ok and "Recommended controls saved for all four sets." or ("Could not save controls: " .. tostring(problem))
            return
        end
        if inside(input, 414, 466, 200, 38) then
            state.page = "menu"
            state.focus = 2
            state.editing, state.capture = nil, nil
            return
        end
    end
end

function screen.update(state, input, context)
    state.pointer_x, state.pointer_y = input.pointer_x or 0, input.pointer_y or 0
    local fresh = {}
    for _, code in ipairs({13, 27, 37, 38, 39, 40}) do
        if (input.keys or {})[code] and not (state.prev_keys or {})[code] then fresh[code] = true end
    end
    if state.page == "menu" then
        local boxes = {{52, 185, 348, 66}, {52, 270, 348, 54}, {52, 342, 348, 50}}
        if fresh[38] then state.focus = ((state.focus or 1) - 2) % #boxes + 1
        elseif fresh[40] then state.focus = (state.focus or 1) % #boxes + 1 end
        local clicked
        if input.click then
            for index, b in ipairs(boxes) do
                if inside(input, b[1], b[2], b[3], b[4]) then clicked = index; state.focus = index; break end
            end
        end
        if clicked or (fresh[13] and not input.click) then
            local action = clicked or state.focus
            if action == 1 then
                reset_selection(state)
                state.page, state.focus, state.notice = "lobby", 1, nil
            elseif action == 2 then
                state.page = "controls"
                state.editing = controls.copy(controls.current())
                state.capture, state.notice = nil, nil
            elseif action == 3 then
                context.action("quit")
            end
        end
    elseif state.page == "controls" then
        if fresh[27] and not state.capture then
            state.page, state.focus, state.capture = "menu", 2, nil
            state.editing, state.notice = nil, nil
        else
            update_controls(state, input)
        end
    else
        update_select_actions(state, input, context, fresh)
    end
    state.prev_keys = copy_keys(input.keys)
end

function screen.describe(state)
    local info = "launch_page=" .. state.page
    if state.page == "controls" then
        local parts = {}
        for player = 1, MAX_HUMANS do parts[player] = "p" .. player .. "=" .. table.concat(p_keys(player), ",") end
        info = info .. " prism_controls " .. table.concat(parts, " ")
    elseif state.page == "lobby" or state.page == "total" or state.page == "starting" then
        local parts = {}
        for index = 1, MAX_SLOTS do
            local slot = state.slots[index]
            parts[index] = slot.phase .. ":" .. slot.fighter .. ":" .. slot.team
        end
        info = info .. " prism_vs_slots=" .. table.concat(parts, ",") .. " countdown=" .. tostring(state.countdown)
        if state.page == "total" or state.page == "starting" then
            info = info .. " humans=" .. tostring(state.human_count) .. " total=" .. tostring(state.total)
        end
    end
    return info
end

return screen
