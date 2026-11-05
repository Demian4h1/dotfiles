local home = os.getenv("HOME")
return {
    { key = "SUPER + O", description = "Open a project or course workspace", group = "Tools", command = home .. "/.local/bin/desktop-projects" },
    { key = "SUPER + Slash", description = "Search keyboard shortcuts", group = "Tools", command = home .. "/.local/bin/desktop-shortcuts" },
}
