hl.config({
    xwayland = {
        force_zero_scaling = true,
    },
})
hl.config({
    input = {
        kb_layout = "us,mn",
        kb_options = "grp:alt_shift_toggle",
    },
})

-- BEGIN graphite-teal: all animations disabled.
hl.animation({ leaf = "windowsIn", enabled = false, speed = 2, bezier = "minimalEase" })
hl.animation({ leaf = "windowsOut", enabled = false, speed = 1.5, bezier = "minimalEase" })
hl.animation({ leaf = "windowsMove", enabled = false, speed = 2.5, bezier = "minimalEase" })
hl.animation({ leaf = "workspaces", enabled = false, speed = 2.5, bezier = "minimalEase" })
hl.animation({ leaf = "layersIn", enabled = false, speed = 2, bezier = "minimalEase", style = "fade" })
hl.animation({ leaf = "layersOut", enabled = false, speed = 1.5, bezier = "minimalEase", style = "fade" })
hl.animation({ leaf = "fade", enabled = false, speed = 2, bezier = "minimalEase" })
hl.animation({ leaf = "fadeLayers", enabled = false, speed = 2, bezier = "minimalEase" })
-- END graphite-teal

-- Default editor and terminal for apps launched by Hyprland.
hl.env("EDITOR", "nvim")
hl.env("VISUAL", "nvim")
hl.env("TERMINAL", "kitty")

-- BEGIN desktop-tools: on-demand project and shortcut menus.
do
    local path = os.getenv("HOME") .. "/.config/caelestia/desktop-tools/bindings.lua"
    local file = io.open(path, "r")
    if file then
        file:close()
        for _, binding in ipairs(dofile(path)) do
            hl.bind(binding.key, hl.dsp.exec_cmd(binding.command))
        end
    end
end
-- END desktop-tools

-- BEGIN desktop-workflows
-- Shortcuts and placement for the on-demand terminal, focus mode, and OCR.
do
    local path = os.getenv("HOME") .. "/.config/caelestia/desktop-tools/workflows.lua"
    local file = io.open(path, "r")
    if file then
        file:close()
        dofile(path)
    end
end
-- END desktop-workflows

-- BEGIN flat-topbar-and-wallpaper
local wallpaper_bindings = os.getenv("HOME") .. "/.config/caelestia/desktop-tools/wallpaper-bindings.lua"
local wallpaper_file = io.open(wallpaper_bindings, "r")
if wallpaper_file then
    wallpaper_file:close()
    for _, binding in ipairs(dofile(wallpaper_bindings)) do
        hl.bind(binding.key, hl.dsp.exec_cmd(binding.command))
    end
end
hl.on("hyprland.start", function()
    hl.exec_cmd(os.getenv("HOME") .. "/.local/bin/desktop-bar start --no-reload")
end)
-- END flat-topbar-and-wallpaper

-- BEGIN spotify-normal-window
-- Keep Spotify on a normal workspace instead of the music overlay.
do
    local function is_spotify(win)
        local class = (win.class or ""):lower()
        local initial_class = (win.initial_class or ""):lower()
        local title = win.initial_title or ""
        local spotify_title = title == "Spotify" or title == "Spotify Free" or title == "Spotify Premium"
        return class == "spotify" or initial_class == "spotify"
            or ((class == "" or class == "org.chromium.chromium") and spotify_title)
    end

    for index, match in ipairs({
        { class = "[Ss]potify" },
        { class = "(org\\.chromium\\.[Cc]hromium)?", initial_title = "Spotify( Free| Premium)?" },
    }) do
        hl.window_rule({
            name = "spotify-normal-window-" .. index,
            match = match,
            tile = true,
            pin = false,
        })
    end

    local function normalize_spotify(win)
        if not win or not is_spotify(win) then return end

        if win.pinned then
            hl.dispatch(hl.dsp.window.pin({ window = win, action = "off" }))
        end
        if win.workspace and win.workspace.name == "special:music" then
            local workspace = hl.get_active_workspace()
            if workspace and not workspace.special then
                hl.dispatch(hl.dsp.window.move({ window = win, workspace = workspace, follow = false }))
            end
        end
        if win.floating then
            hl.dispatch(hl.dsp.window.float({ window = win, action = "off" }))
        end
    end

    -- Static window rules only apply on open; repair the running window too.
    hl.on("config.reloaded", function()
        for _, win in ipairs(hl.get_windows() or {}) do
            normalize_spotify(win)
        end
    end)
    -- The default music shortcut moves Spotify back onto the overlay.
    local function open_spotify()
        for _, win in ipairs(hl.get_windows() or {}) do
            if is_spotify(win) then
                normalize_spotify(win)
                hl.dispatch(hl.dsp.focus({ window = win }))
                return
            end
        end
        local workspace = hl.get_active_workspace()
        local rules = workspace and not workspace.special and { workspace = tostring(workspace.id) } or nil
        hl.dispatch(hl.dsp.exec_cmd("spotify", rules))
    end

    local keys = require("variables").kbMusicWs
    if type(keys) == "string" then keys = { keys } end
    for _, key in ipairs(keys or {}) do
        hl.unbind(key)
        hl.bind(key, open_spotify, { description = "Launch or focus Spotify" })
    end
end
-- END spotify-normal-window

-- BEGIN hdmi-tv-fix: mirror the laptop panel to the TV and keep the panel on.
hl.monitor({
    output = "eDP-1",
    mode = "preferred",
    position = "0x0",
    scale = 1.25,
})
hl.monitor({
    output = "HDMI-A-1",
    mode = "1920x1080@60",
    position = "0x0",
    scale = 1.25,
    mirror = "eDP-1",
})
hl.monitor({
    output = "HDMI-A-2",
    mode = "1920x1080@60",
    position = "0x0",
    scale = 1.25,
    mirror = "eDP-1",
})
-- END hdmi-tv-fix

-- BEGIN hyprimate: terminal-only Smoke animations on open and close.
do
    local plugin_path = os.getenv("HOME") .. "/.local/lib/hyprimate.so"
    local plugin_file = io.open(plugin_path, "rb")
    if plugin_file then
        plugin_file:close()
        hl.plugin.load(plugin_path)
    end

    -- Hyprimate requires Hyprland's built-in wobble to stay off.
    hl.config({
        decoration = {
            wobble = { enabled = false },
        },
    })

    local loaded = false
    for _, plugin in ipairs(hl.get_loaded_plugins() or {}) do
        if plugin.name == "hyprimate" then
            loaded = true
            break
        end
    end

    -- Plugin options register when the plugin loads; apply them on the next pass.
    if loaded then
        hl.config({
            plugin = {
                hyprimate = {
                    window = {
                        enabled = true,
                        style = "smoke",
                        app_id = "kitty",
                        during_workspace_switch = false,
                        open = { enabled = true },
                        close = { enabled = true },
                        movement = {
                            enabled = false,
                            workspace_movement = false,
                        },
                    },
                    workspace = { enabled = false },
                },
            },
        })

        -- Hyprimate detects tiled openings through the native windowsIn transition
        -- and binds closes from Hyprland's fadeout snapshot. Enable only those
        -- leaves, and opt every other window out of Hyprland's animations.
        hl.config({ animations = { enabled = true } })
        hl.animation({ leaf = "windowsIn", enabled = true, speed = 3, bezier = "default" })
        hl.animation({ leaf = "windowsOut", enabled = true, speed = 3, bezier = "default" })
        hl.animation({ leaf = "fadeOut", enabled = true, speed = 3, bezier = "default" })
        -- Keep every other default-on leaf off so animations=true only serves
        -- Hyprimate's window lifecycle detection and retained close fadeout.
        for _, leaf in ipairs({
            "fadeIn", "fadePopups", "fadePopupsIn", "fadePopupsOut",
            "fadeDpms", "fadeGlow", "fadeShadow", "fadeSwitch",
            "fadeLayersIn", "fadeLayersOut", "layers",
            "specialWorkspaceIn", "specialWorkspaceOut",
            "workspacesIn", "workspacesOut",
            "monitorAdded", "zoomFactor",
        }) do
            hl.animation({ leaf = leaf, enabled = false })
        end
        hl.window_rule({
            name = "hyprimate-disable-native-anim",
            match = { class = ".*" },
            no_anim = true,
        })
        hl.window_rule({
            name = "hyprimate-kitty-native-anim",
            match = { class = "kitty" },
            no_anim = false,
        })
        -- Frosted rounded terminal: undo the base opaque tag and give Kitty
        -- its own rounding and borderless edge while other windows stay flush.
        hl.window_rule({
            name = "pocket-dots-kitty-glass",
            match = { class = "kitty" },
            opaque = false,
            rounding = 16,
            rounding_power = 2.2,
            border_size = 0,
        })
    end
end
-- END hyprimate
