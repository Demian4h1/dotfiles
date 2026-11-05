local home = os.getenv("HOME")
return {
    { key = "SUPER + grave", description = "Show or hide drop-down terminal", group = "Tools", command = home .. "/.local/bin/desktop-dropdown" },
    { key = "SUPER + SHIFT + D", description = "Toggle focus mode (notification popups)", group = "Desktop", command = home .. "/.local/bin/desktop-focus" },
    { key = "SUPER + SHIFT + O", description = "Copy text from a screen region", group = "Capture", command = home .. "/.local/bin/desktop-ocr" },
}
