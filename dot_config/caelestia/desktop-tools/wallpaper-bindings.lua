local home = os.getenv("HOME")
return {
    { key = "SUPER + ALT + W", description = "Choose a wallpaper", group = "Tools", command = home .. "/.local/bin/desktop-wallpaper --pick-wallpaper" },
    { key = "SUPER + ALT + N", description = "Next wallpaper", group = "Tools", command = home .. "/.local/bin/desktop-wallpaper --cycle-wallpaper" },
    { key = "SUPER + ALT + M", description = "Open desktop menu", group = "Tools", command = home .. "/.local/bin/desktop-menu" },
    { key = "SUPER + ALT + A", description = "Open quick actions", group = "Tools", command = home .. "/.local/bin/desktop-quick" },
}
