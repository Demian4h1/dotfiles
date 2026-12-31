-- Follow Caelestia's fixed Ember palette while keeping the existing OneDark plugin and integrations.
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
        bg = c("surface", "0b0c0c"),
        panel = c("surfaceContainer", "1d1c1a"),
        fg = c("onSurface", "ebe9e4"),
        muted = c("onSurfaceVariant", "a39e96"),
        accent = c("primary", "df6124"),
        on_accent = c("onPrimary", "0b0c0c"),
        lowest = c("surfaceContainerLowest", "060707"),
        high = c("surfaceContainerHigh", "232321"),
        accent_container = c("primaryContainer", "3a2117"),
        outline = c("outline", "8a857d"),
        outline_variant = c("outlineVariant", "363636"),
        purple = c("mauve", "c39aa8"),
        green = c("green", "9aad6b"),
        orange = c("peach", "e88a5c"),
        blue = c("blue", "8fa8c8"),
        yellow = c("yellow", "e3b56f"),
        red = c("red", "e46876"),
    }
end

function M.setup()
    local p = M.palette()
    vim.opt.termguicolors = true
    vim.opt.background = "dark"
    require("onedark").setup({
        style = "darker",
        transparent = true,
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
            Normal = { fg = p.fg },
            NormalNC = { fg = p.fg },
            NormalFloat = { fg = p.fg, bg = p.panel },
            FloatBorder = { fg = p.outline_variant, bg = p.panel },
            WinSeparator = { fg = p.outline_variant },
            LineNr = { fg = p.outline },
            CursorLineNr = { fg = p.accent },
            StatusLine = { fg = p.muted, bg = p.panel },
            StatusLineNC = { fg = p.outline, bg = p.panel },
            Visual = { bg = p.accent_container },
            PmenuSel = { fg = p.on_accent, bg = p.accent },
            -- Keep the built-in intro and matching syntax accents in Ember's orange family.
            Special = { fg = p.accent },
            Identifier = { fg = p.orange },
            NonText = { fg = p.outline_variant },
            SpecialKey = { fg = p.outline },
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
