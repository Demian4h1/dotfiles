local opt = vim.opt

vim.g.mapleader = " "
vim.g.maplocalleader = "\\"

-- Keep undo, swap, and backup files out of the working tree.
local state = vim.fn.stdpath("state")
vim.fn.mkdir(state .. "/undo", "p")
vim.fn.mkdir(state .. "/swap", "p")
vim.fn.mkdir(state .. "/backup", "p")
opt.undodir = state .. "/undo"
opt.directory = state .. "/swap"
opt.backupdir = state .. "/backup"
opt.undofile = true
opt.swapfile = true
opt.backup = false
opt.writebackup = false

-- Interface
opt.termguicolors = true
opt.background = "dark"
opt.number = true
opt.relativenumber = true
opt.cursorline = true
opt.signcolumn = "yes"
opt.wrap = false
opt.scrolloff = 8
opt.sidescrolloff = 8
opt.list = true
opt.listchars = { tab = "» ", trail = "·", nbsp = "␣" }
opt.fillchars = { eob = " " }
opt.laststatus = 3
opt.showmode = false
opt.cmdheight = 1
opt.pumheight = 10
opt.splitbelow = true
opt.splitright = true
opt.splitkeep = "screen"
opt.mouse = "a"
opt.guifont = "JetBrainsMono Nerd Font:h11"

-- Search
opt.ignorecase = true
opt.smartcase = true
opt.incsearch = true
opt.hlsearch = true

-- Editing
opt.expandtab = true
opt.tabstop = 4
opt.softtabstop = 4
opt.shiftwidth = 4
opt.autoindent = true
opt.smartindent = true
opt.breakindent = true
opt.undolevels = 10000
opt.updatetime = 250
opt.timeoutlen = 300
opt.ttimeoutlen = 10
opt.completeopt = { "menu", "menuone", "noselect" }
opt.clipboard = "unnamedplus"
opt.confirm = true
opt.fileencoding = "utf-8"
opt.virtualedit = "block"
opt.inccommand = "split"
opt.diffopt:append("linematch:60")
opt.redrawtime = 10000

-- Folding (Tree-sitter overrides this per buffer when a parser exists)
opt.foldlevel = 99
opt.foldlevelstart = 99
opt.foldenable = true
