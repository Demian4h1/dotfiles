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

-- BEGIN graphite-teal: shorter transitions with a gentle ease-out.
hl.curve("minimalEase", { type = "bezier", points = { { 0.2, 0.8 }, { 0.2, 1 } } })
hl.animation({ leaf = "windowsIn", enabled = true, speed = 2, bezier = "minimalEase" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 1.5, bezier = "minimalEase" })
hl.animation({ leaf = "windowsMove", enabled = true, speed = 2.5, bezier = "minimalEase" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 2.5, bezier = "minimalEase" })
hl.animation({ leaf = "layersIn", enabled = true, speed = 2, bezier = "minimalEase", style = "fade" })
hl.animation({ leaf = "layersOut", enabled = true, speed = 1.5, bezier = "minimalEase", style = "fade" })
hl.animation({ leaf = "fade", enabled = true, speed = 2, bezier = "minimalEase" })
hl.animation({ leaf = "fadeLayers", enabled = true, speed = 2, bezier = "minimalEase" })
-- END graphite-teal

-- Default editor and terminal for apps launched by Hyprland.
hl.env("EDITOR", "nvim")
hl.env("VISUAL", "nvim")
hl.env("TERMINAL", "foot")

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

-- BEGIN flat-topbar-and-themes
local theme_bindings = os.getenv("HOME") .. "/.config/caelestia/desktop-tools/theme-bindings.lua"
local theme_file = io.open(theme_bindings, "r")
if theme_file then
    theme_file:close()
    for _, binding in ipairs(dofile(theme_bindings)) do
        hl.bind(binding.key, hl.dsp.exec_cmd(binding.command))
    end
end
hl.on("hyprland.start", function()
    hl.exec_cmd(os.getenv("HOME") .. "/.local/bin/desktop-bar start --no-reload")
end)
-- END flat-topbar-and-themes
