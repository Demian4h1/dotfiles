return {
    {
        "mason-org/mason.nvim",
        cmd = { "Mason", "MasonInstall", "MasonLog", "MasonUpdate" },
        opts = {
            ui = {
                border = "rounded",
            },
        },
    },
    {
        "mason-org/mason-lspconfig.nvim",
        event = { "BufReadPre", "BufNewFile" },
        dependencies = {
            "mason-org/mason.nvim",
            "neovim/nvim-lspconfig",
        },
    },
    {
        "neovim/nvim-lspconfig",
        event = { "BufReadPre", "BufNewFile" },
        dependencies = {
            "mason-org/mason.nvim",
            "mason-org/mason-lspconfig.nvim",
            "hrsh7th/cmp-nvim-lsp",
        },
        config = function()
            local servers = {
                "lua_ls",
                "pyright",
                "gopls",
                "rust_analyzer",
                "clangd",
                "bashls",
                "jsonls",
                "yamlls",
            }

            require("mason").setup()
            require("mason-lspconfig").setup({
                ensure_installed = servers,
                automatic_installation = true,
                automatic_enable = { exclude = { "gopls" } },
            })

            vim.diagnostic.config({
                virtual_text = { prefix = "●", spacing = 2, source = "if_many" },
                signs = true,
                underline = true,
                update_in_insert = false,
                severity_sort = true,
                float = { border = "rounded", source = "if_many", header = "", prefix = "" },
            })

            vim.lsp.config("*", {
                capabilities = require("cmp_nvim_lsp").default_capabilities(),
            })

            vim.lsp.config("lua_ls", {
                settings = {
                    Lua = {
                        runtime = { version = "LuaJIT" },
                        diagnostics = { globals = { "vim" } },
                        workspace = { checkThirdParty = false },
                        telemetry = { enable = false },
                    },
                },
            })

            local enabled = {}
            for _, name in ipairs(servers) do
                if name ~= "gopls" or vim.fn.executable("go") == 1 then
                    enabled[#enabled + 1] = name
                end
            end

            vim.lsp.enable(enabled)

            vim.api.nvim_create_autocmd("LspAttach", {
                group = vim.api.nvim_create_augroup("UserLspAttach", { clear = true }),
                callback = function(event)
                    local bufnr = event.buf
                    local map = function(mode, lhs, rhs, desc)
                        vim.keymap.set(mode, lhs, rhs, { buffer = bufnr, desc = desc, silent = true })
                    end

                    map("n", "gd", vim.lsp.buf.definition, "Go to definition")
                    map("n", "gD", vim.lsp.buf.declaration, "Go to declaration")
                    map("n", "gi", vim.lsp.buf.implementation, "Go to implementation")
                    map("n", "go", vim.lsp.buf.type_definition, "Go to type definition")
                    map("n", "gr", vim.lsp.buf.references, "Go to references")
                    map("n", "K", vim.lsp.buf.hover, "Hover documentation")
                    map("n", "<C-k>", vim.lsp.buf.signature_help, "Signature help")
                    map("n", "<leader>cr", vim.lsp.buf.rename, "Rename symbol")
                    map("n", "<leader>ca", vim.lsp.buf.code_action, "Code action")
                    map("v", "<leader>ca", vim.lsp.buf.code_action, "Code action")
                    map("n", "<leader>cf", function()
                        vim.lsp.buf.format({ async = true })
                    end, "Format buffer")
                    map("n", "<leader>cd", vim.diagnostic.open_float, "Line diagnostics")
                    map("n", "[d", function()
                        vim.diagnostic.jump({ count = -1, float = true })
                    end, "Previous diagnostic")
                    map("n", "]d", function()
                        vim.diagnostic.jump({ count = 1, float = true })
                    end, "Next diagnostic")
                end,
            })
        end,
    },
}
