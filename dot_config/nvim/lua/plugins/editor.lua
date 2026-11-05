return {
    {
        "folke/flash.nvim",
        event = "VeryLazy",
        opts = {
            modes = {
                search = { enabled = true },
                char = { enabled = false },
            },
        },
        keys = {
            { "s", mode = { "n", "x", "o" }, function() require("flash").jump() end, desc = "Flash" },
            { "S", mode = { "n", "x", "o" }, function() require("flash").treesitter() end, desc = "Flash Treesitter" },
            { "r", mode = "o", function() require("flash").remote() end, desc = "Remote Flash" },
            { "R", mode = { "o", "x" }, function() require("flash").treesitter_search() end, desc = "Treesitter Search" },
            { "<C-s>", mode = "c", function() require("flash").toggle() end, desc = "Toggle Flash Search" },
        },
    },
    {
        "lukas-reineke/indent-blankline.nvim",
        main = "ibl",
        event = { "BufReadPost", "BufNewFile" },
        opts = {
            indent = { char = "│", tab_char = "│" },
            scope = { enabled = true, show_start = false, show_end = false },
            exclude = {
                filetypes = { "help", "lazy", "mason", "oil", "telescope", "toggleterm", "terminal" },
            },
        },
    },
    {
        "numToStr/Comment.nvim",
        event = "VeryLazy",
        opts = {},
    },
    {
        "windwp/nvim-autopairs",
        event = "InsertEnter",
        opts = {},
    },
    {
        "tpope/vim-sleuth",
        event = { "BufReadPost", "BufNewFile" },
    },
    {
        "farmergreg/vim-lastplace",
        event = "BufReadPost",
    },
    {
        "stevearc/oil.nvim",
        dependencies = { "nvim-tree/nvim-web-devicons" },
        keys = {
            { "-", function() require("oil").open_float() end, desc = "Oil: open parent directory" },
        },
        opts = {
            delete_to_trash = true,
            skip_confirm_for_simple_edits = true,
            view_options = { show_hidden = true },
            float = { padding = 2, max_width = 0.8, max_height = 0.8, border = "rounded" },
        },
    },
    {
        "nvim-telescope/telescope.nvim",
        version = "*",
        dependencies = {
            "nvim-lua/plenary.nvim",
            { "nvim-telescope/telescope-fzf-native.nvim", build = "make" },
            "nvim-tree/nvim-web-devicons",
        },
        cmd = "Telescope",
        keys = {
            { "<leader><leader>", "<cmd>Telescope find_files<CR>", desc = "Find files" },
            { "<leader>/", "<cmd>Telescope live_grep<CR>", desc = "Search project" },
            { "<leader>,", "<cmd>Telescope buffers<CR>", desc = "Find buffers" },
            { "<leader>fr", "<cmd>Telescope oldfiles<CR>", desc = "Recent files" },
            { "<leader>fg", "<cmd>Telescope git_files<CR>", desc = "Git files" },
            { "<leader>fh", "<cmd>Telescope help_tags<CR>", desc = "Help tags" },
            { "<leader>fk", "<cmd>Telescope keymaps<CR>", desc = "Keymaps" },
            { "<leader>fc", "<cmd>Telescope commands<CR>", desc = "Commands" },
            { "<leader>fd", "<cmd>Telescope diagnostics<CR>", desc = "Diagnostics" },
            { "<leader>fs", "<cmd>Telescope lsp_document_symbols<CR>", desc = "Document symbols" },
            { "<leader>fS", "<cmd>Telescope lsp_workspace_symbols<CR>", desc = "Workspace symbols" },
            { "<leader>fq", "<cmd>Telescope quickfix<CR>", desc = "Quickfix" },
        },
        config = function()
            local telescope = require("telescope")
            telescope.setup({
                defaults = {
                    prompt_prefix = "  ",
                    selection_caret = " ",
                    path_display = { "smart" },
                    file_ignore_patterns = { "%.git/", "node_modules/", "%.cache/", "%.venv/" },
                    mappings = {
                        i = {
                            ["<C-j>"] = "move_selection_next",
                            ["<C-k>"] = "move_selection_previous",
                            ["<C-q>"] = "send_selected_to_qflist",
                        },
                        n = { ["q"] = "close" },
                    },
                },
                extensions = {
                    fzf = {
                        fuzzy = true,
                        override_generic_sorter = true,
                        override_file_sorter = true,
                        case_mode = "smart_case",
                    },
                },
            })
            pcall(telescope.load_extension, "fzf")
        end,
    },
    {
        "folke/which-key.nvim",
        event = "VeryLazy",
        opts = { preset = "modern", delay = 300 },
        config = function(_, opts)
            local wk = require("which-key")
            wk.setup(opts)
            wk.add({
                { "<leader>b", group = "buffer" },
                { "<leader>c", group = "code" },
                { "<leader>f", group = "find" },
                { "<leader>g", group = "git" },
                { "<leader>s", group = "split" },
                { "<leader>t", group = "terminal" },
                { "<leader>x", group = "quickfix" },
            })
        end,
    },
    {
        "akinsho/toggleterm.nvim",
        version = "*",
        keys = {
            { "<C-\\>", "<cmd>ToggleTerm<CR>", desc = "Toggle terminal", mode = { "n", "t" } },
            { "<leader>tt", "<cmd>ToggleTerm<CR>", desc = "Toggle terminal" },
        },
        opts = {
            direction = "float",
            float_opts = { border = "rounded" },
            shade_terminals = true,
            size = 20,
        },
    },
}
