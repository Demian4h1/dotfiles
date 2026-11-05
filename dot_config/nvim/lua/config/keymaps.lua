local map = function(mode, lhs, rhs, desc)
    vim.keymap.set(mode, lhs, rhs, { desc = desc, silent = true })
end

-- Quality of life
map("n", "<Esc>", "<cmd>nohlsearch<CR>", "Clear search highlight")
map("n", "<C-s>", "<cmd>write<CR>", "Save buffer")
map("n", "<leader>w", "<cmd>write<CR>", "Save buffer")
map("n", "<leader>q", "<cmd>quit<CR>", "Quit window")
map("n", "<leader>Q", "<cmd>quitall!<CR>", "Quit Neovim")
map("n", "J", "mzJ`z", "Join lines keeping cursor")

-- Buffers
map("n", "<S-l>", "<cmd>bnext<CR>", "Next buffer")
map("n", "<S-h>", "<cmd>bprevious<CR>", "Previous buffer")
map("n", "<leader>bd", "<cmd>bdelete<CR>", "Delete buffer")
map("n", "<leader>bl", "<cmd>buffer #<CR>", "Last buffer")

-- Windows
map("n", "<C-h>", "<C-w>h", "Window left")
map("n", "<C-j>", "<C-w>j", "Window down")
map("n", "<C-k>", "<C-w>k", "Window up")
map("n", "<C-l>", "<C-w>l", "Window right")
map("n", "<leader>sv", "<C-w>v", "Split vertical")
map("n", "<leader>sh", "<C-w>s", "Split horizontal")
map("n", "<leader>sx", "<cmd>close<CR>", "Close split")
map("n", "<leader>so", "<cmd>only<CR>", "Only this split")

-- Move lines and selections
map("n", "<A-j>", "<cmd>m .+1<CR>==", "Move line down")
map("n", "<A-k>", "<cmd>m .-2<CR>==", "Move line up")
map("v", "<A-j>", ":m '>+1<CR>gv=gv", "Move selection down")
map("v", "<A-k>", ":m '<-2<CR>gv=gv", "Move selection up")
map("v", "<", "<gv", "Indent left")
map("v", ">", ">gv", "Indent right")
map("x", "<leader>p", "\"_dP", "Paste without yanking")

-- Quickfix
map("n", "<leader>xo", "<cmd>copen<CR>", "Open quickfix")
map("n", "<leader>xc", "<cmd>cclose<CR>", "Close quickfix")
map("n", "]q", "<cmd>cnext<CR>", "Next quickfix")
map("n", "[q", "<cmd>cprev<CR>", "Previous quickfix")

-- Terminal
map("t", "<Esc><Esc>", "<C-\\><C-n>", "Leave terminal mode")
