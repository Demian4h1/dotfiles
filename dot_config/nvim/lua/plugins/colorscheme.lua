return {
    {
        "navarasu/onedark.nvim",
        priority = 1000,
        lazy = false,
        config = function()
            require("graphite_teal").setup()
        end,
    },
}
