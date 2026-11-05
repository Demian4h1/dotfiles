-- Follow Caelestia's palette while keeping the existing OneDark plugin and integrations.
local M = {}

local function read_scheme()
    local palette = {}
    local path = vim.fn.expand("~/.local/state/caelestia/scheme.json")
    local file = io.open(path, "r")
    if file then
        local contents = file:read("*a")
        file:close()
        local ok, scheme = pcall(vim.json.decode, contents)
        if ok and type(scheme) == "table" then
            palette = scheme.colours or {}
        end
    end
    return palette
end

function M.palette()
    local palette = read_scheme()
    local function c(name, fallback)
        local value = palette[name]
        return "#" .. (type(value) == "string" and value:match("^%x%x%x%x%x%x$") and value or fallback)
    end

    return {
        bg = c("surface", "111315"),
        panel = c("surfaceContainer", "1a1d21"),
        fg = c("onSurface", "e6e8eb"),
        muted = c("onSurfaceVariant", "a5adb6"),
        accent = c("primary", "9bd0cc"),
        on_accent = c("onPrimary", "153330"),
        lowest = c("surfaceContainerLowest", "0d0f11"),
        high = c("surfaceContainerHigh", "21252a"),
        accent_container = c("primaryContainer", "263c3a"),
        outline = c("outline", "727b85"),
        outline_variant = c("outlineVariant", "383f47"),
        purple = c("mauve", "b5accd"),
        green = c("green", "9fbd9a"),
        orange = c("peach", "c9ab91"),
        blue = c("blue", "9bafc9"),
        yellow = c("yellow", "cbb98a"),
        red = c("red", "d99a96"),
    }
end

function M.setup()
    local p = M.palette()
    vim.opt.termguicolors = true
    vim.opt.background = "dark"
    require("onedark").setup({
        style = "darker",
        transparent = false,
        term_colors = true,
        ending_tildes = false,
        code_style = {
            comments = "none",
            keywords = "none",
            functions = "none",
            strings = "none",
            variables = "none",
        },
        colors = {
            black = p.lowest,
            bg0 = p.bg,
            bg1 = p.panel,
            bg2 = p.high,
            bg3 = p.accent_container,
            bg_d = p.lowest,
            bg_blue = p.accent,
            bg_yellow = p.yellow,
            fg = p.fg,
            grey = p.outline,
            light_grey = p.muted,
            purple = p.purple,
            green = p.green,
            orange = p.orange,
            blue = p.blue,
            yellow = p.yellow,
            cyan = p.accent,
            red = p.red,
            diff_add = "#203025",
            diff_delete = "#352326",
            diff_change = "#243039",
            diff_text = "#32474b",
        },
        highlights = {
            Normal = { fg = p.fg, bg = p.bg },
            NormalNC = { fg = p.fg, bg = p.bg },
            NormalFloat = { fg = p.fg, bg = p.panel },
            FloatBorder = { fg = p.outline_variant, bg = p.panel },
            WinSeparator = { fg = p.outline_variant, bg = p.bg },
            SignColumn = { bg = p.bg },
            LineNr = { fg = p.outline, bg = p.bg },
            CursorLineNr = { fg = p.accent, bg = p.bg },
            StatusLine = { fg = p.muted, bg = p.panel },
            StatusLineNC = { fg = p.outline, bg = p.panel },
            Visual = { bg = p.accent_container },
            PmenuSel = { fg = p.on_accent, bg = p.accent },
        },
        diagnostics = { darker = true, undercurl = true, background = false },
    })
    require("onedark").load()
end

function M.lualine()
    local p = M.palette()
    local function section(a_fg, a_bg)
        return {
            a = { fg = a_fg, bg = a_bg, gui = "bold" },
            b = { fg = p.fg, bg = p.panel },
            c = { fg = p.muted, bg = p.bg },
        }
    end

    return {
        normal = section(p.on_accent, p.accent),
        insert = section(p.on_accent, p.green),
        visual = section(p.on_accent, p.purple),
        replace = section(p.on_accent, p.red),
        command = section(p.on_accent, p.yellow),
        inactive = {
            a = { fg = p.muted, bg = p.panel },
            b = { fg = p.muted, bg = p.panel },
            c = { fg = p.muted, bg = p.bg },
        },
    }
end

return M
