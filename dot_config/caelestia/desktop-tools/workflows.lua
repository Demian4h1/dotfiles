local home = os.getenv("HOME")

-- Keep the same terminal alive on its own hidden workspace between toggles.
hl.window_rule({
    name = "desktop-dropdown-terminal",
    match = { class = "^desktop-dropdown$" },
    workspace = "special:dropdown silent",
    float = true,
    center = false,
    size = "(monitor_w*0.72) (monitor_h*0.5)",
    move = "(monitor_w*0.14) (monitor_h*0.08)",
})

for _, binding in ipairs(dofile(home .. "/.config/caelestia/desktop-tools/workflow-bindings.lua")) do
    hl.bind(binding.key, hl.dsp.exec_cmd(binding.command))
end
