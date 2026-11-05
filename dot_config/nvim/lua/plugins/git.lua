return {
    {
        "lewis6991/gitsigns.nvim",
        event = { "BufReadPre", "BufNewFile" },
        opts = {
            signs = {
                add = { text = "▎" },
                change = { text = "▎" },
                delete = { text = "" },
                topdelete = { text = "" },
                changedelete = { text = "▎" },
                untracked = { text = "▎" },
            },
            preview_config = { border = "rounded" },
        },
        keys = {
            { "]h", function() require("gitsigns").next_hunk() end, desc = "Next hunk" },
            { "[h", function() require("gitsigns").prev_hunk() end, desc = "Previous hunk" },
            { "<leader>gs", function() require("gitsigns").stage_hunk() end, desc = "Stage hunk" },
            { "<leader>gr", function() require("gitsigns").reset_hunk() end, desc = "Reset hunk" },
            { "<leader>gS", function() require("gitsigns").stage_buffer() end, desc = "Stage buffer" },
            { "<leader>gR", function() require("gitsigns").reset_buffer() end, desc = "Reset buffer" },
            { "<leader>gp", function() require("gitsigns").preview_hunk() end, desc = "Preview hunk" },
            { "<leader>gb", function() require("gitsigns").blame_line({ full = true }) end, desc = "Blame line" },
            { "<leader>gd", function() require("gitsigns").diffthis() end, desc = "Diff this" },
        },
    },
    {
        "NeogitOrg/neogit",
        cmd = "Neogit",
        dependencies = { "nvim-lua/plenary.nvim" },
        keys = {
            { "<leader>gg", "<cmd>Neogit<CR>", desc = "Neogit" },
            { "<leader>gc", "<cmd>Neogit commit<CR>", desc = "Commit" },
        },
        opts = {
            graph_style = "ascii",
            integrations = { diffview = false },
        },
    },
}
