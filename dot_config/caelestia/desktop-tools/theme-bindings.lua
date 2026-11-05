local home = os.getenv("HOME")
return {
    { key = "SUPER + SHIFT + T", description = "Choose a desktop theme", group = "Tools", command = home .. "/.local/bin/desktop-theme" },
    { key = "SUPER + ALT + W", description = "Choose a wallpaper", group = "Tools", command = home .. "/.local/bin/desktop-theme --pick-wallpaper" },
}
