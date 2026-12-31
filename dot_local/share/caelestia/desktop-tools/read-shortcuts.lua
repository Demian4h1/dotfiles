-- Read declarative key values without starting Hyprland or running session hooks.
local home = arg[1] or os.getenv("HOME")
package.path = home .. "/.config/hypr/?.lua;" .. package.path
local json = require("utils.json")
local vars = require("variables")
local override_path = home .. "/.config/caelestia/hypr-vars.lua"
local overrides = dofile(override_path)
if type(overrides) == "table" then
    for key, value in pairs(overrides) do vars[key] = value end
end
local f = assert(io.open(home .. "/.config/hypr/hyprland/keybinds.lua"))
local source = f:read("*a"); f:close()
local referenced, entries, literal = {}, {}, {}
for name in source:gmatch("vars%.(kb[%w_]+)") do referenced[name] = true end
for name in pairs(referenced) do
    local keys = vars[name]
    if type(keys) == "string" or type(keys) == "table" then
        entries[#entries + 1] = { variable = name, keys = keys }
    end
end
-- Literal bindings include hardware keys, mouse dragging, and shell restart.
for key in source:gmatch('"([^"]+)"') do
    if key:match("^XF86[%w_]+$") or key:match("^SUPER%s*%+") or key:match("^CTRL%s*%+") or key:match("^ALT%s*%+") then
        literal[#literal + 1] = key
    end
end
local custom = dofile(home .. "/.config/caelestia/desktop-tools/bindings.lua")
for _, name in ipairs({ "workflow-bindings.lua", "wallpaper-bindings.lua" }) do
    local path = home .. "/.config/caelestia/desktop-tools/" .. name
    local file = io.open(path, "r")
    if file then
        file:close()
        for _, entry in ipairs(dofile(path)) do custom[#custom + 1] = entry end
    end
end
local user_file = assert(io.open(home .. "/.config/caelestia/hypr-user.lua"))
local user_source = user_file:read("*a");user_file:close()
print(json.encode({ variables = entries, literals = literal, custom = custom,
    layouts = user_source:match('kb_layout%s*=%s*"([^"]+)"') or "",
    layoutToggle = user_source:find("grp:alt_shift_toggle",1,true) ~= nil }))
