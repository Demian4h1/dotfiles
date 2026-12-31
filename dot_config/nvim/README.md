# Ember Neovim

Modular Neovim 0.12 configuration themed from Caelestia's fixed Ember palette
(`~/.local/state/caelestia/scheme.json`).

## Install

Clone this repository directly into the Neovim config directory:

```sh
git clone https://github.com/Demian4h1/nvim.git ~/.config/nvim
nvim
```

On first start, `lazy.nvim` bootstraps itself and installs the plugin revisions
pinned in `lazy-lock.json`. Use `:Lazy restore` after updating the lockfile on
another machine.

The repository is private. It expects the editor dependencies listed at the
bottom of this file; language servers are installed separately with `:Mason`.

## Layout

```
init.lua                  entry point
lua/config/options.lua    editor defaults, undo/swap paths, clipboard
lua/config/keymaps.lua    global shortcuts
lua/config/lazy.lua       lazy.nvim bootstrap and plugin import
lua/plugins/              plugin specs, grouped by purpose
  colorscheme.lua         OneDark "darker" driven by graphite_teal.lua
  lsp.lua                 Mason, native vim.lsp.config/enable, diagnostics
  completion.lua          nvim-cmp, LuaSnip, completion sources/icons
  treesitter.lua          parsers, highlighting, Tree-sitter folding
  editor.lua              Telescope, Oil, Flash, IBL, which-key, toggleterm
  ui.lua                  lualine with LSP-aware statusline
  git.lua                 gitsigns and Neogit
lua/graphite_teal.lua     palette reader, OneDark mapping, lualine theme
```

`lazy-lock.json` pins plugin revisions; keep it in sync when plugins change.

## Keymaps

Leader is `Space`. Local leader is `\`.

### General

| Key | Action |
| --- | --- |
| `<Esc>` | Clear search highlight |
| `<C-s>` / `<leader>w` | Save buffer |
| `<leader>q` / `<leader>Q` | Quit window / quit all |
| `J` | Join lines keeping cursor |
| `<S-h>` / `<S-l>` | Previous / next buffer |
| `<leader>bd` / `<leader>bl` | Delete / last buffer |
| `<C-hjkl>` | Window navigation |
| `<leader>sv` / `<leader>sh` | Vertical / horizontal split |
| `<leader>sx` / `<leader>so` | Close split / only split |
| `<A-j>` / `<A-k>` | Move line or selection down / up |
| `<leader>p` (visual) | Paste without yanking |
| `<leader>xo` / `<leader>xc` | Open / close quickfix |
| `]q` / `[q` | Next / previous quickfix |
| `<Esc><Esc>` (terminal) | Leave terminal mode |
| `<C-\>` | Toggle floating terminal |

### Find (Telescope)

| Key | Action |
| --- | --- |
| `<leader><leader>` | Find files |
| `<leader>/` | Live grep |
| `<leader>,` | Buffers |
| `<leader>fr` / `<leader>fg` | Recent / git files |
| `<leader>fh` / `<leader>fk` / `<leader>fc` | Help / keymaps / commands |
| `<leader>fd` | Diagnostics |
| `<leader>fs` / `<leader>fS` | Document / workspace symbols |
| `<leader>fq` | Quickfix |

### Code

| Key | Action |
| --- | --- |
| `gd` / `gD` / `gi` / `go` | Definition / declaration / implementation / type definition |
| `gr` | References |
| `K` / `<C-k>` | Hover / signature help |
| `<leader>cr` | Rename symbol |
| `<leader>ca` | Code action (normal and visual) |
| `<leader>cf` | Format buffer |
| `<leader>cd` | Line diagnostics |
| `]d` / `[d` | Next / previous diagnostic |
| `s` / `S` | Flash jump / Tree-sitter Flash |
| `-` | Oil file browser (parent directory) |
| `gcc` / `gc` (visual) | Comment toggle |

### Git

| Key | Action |
| --- | --- |
| `]h` / `[h` | Next / previous hunk |
| `<leader>gs` / `<leader>gr` | Stage / reset hunk |
| `<leader>gS` / `<leader>gR` | Stage / reset buffer |
| `<leader>gp` / `<leader>gb` | Preview hunk / blame line |
| `<leader>gd` | Diff this |
| `<leader>gg` / `<leader>gc` | Neogit / commit |

## Language servers

Mason installs and manages the servers; Neovim 0.12 starts them with the
native `vim.lsp.config` / `vim.lsp.enable` API.

| Filetype | Server |
| --- | --- |
| Lua | `lua_ls` |
| Python | `pyright` |
| Rust | `rust_analyzer` |
| C / C++ | `clangd` |
| Bash | `bashls` |
| JSON | `jsonls` |
| YAML | `yamlls` |
| Go | `gopls` (guarded) |

`gopls` is skipped while the `go` toolchain is missing, because its lspconfig
resolver shells out to `go`. Once Go is installed, restart Neovim and it will
enable automatically; no config edit is required.

Useful commands:

```
:Mason                 manage installed tools
:MasonUpdate           refresh the registry
:Lazy sync             install/update plugins
:TSUpdate              update Tree-sitter parsers
:checkhealth           verify the whole setup
```

## Theme

`lua/graphite_teal.lua` reads Caelestia's `scheme.json` at startup and maps the
fixed Ember palette onto OneDark. The editor surface is transparent so it shares
Kitty's frosted background, while lualine and highlights use Ember's `#df6124`
accent. Re-run `desktop-wallpaper --from-wallpaper` and restart Neovim if
`scheme.json` changes.

## External dependencies

- Neovim 0.12+
- `git`, `curl`, `tar`, `make`, a C compiler
- `tree-sitter` CLI 0.26.1+ in `PATH` (`~/.local/bin/tree-sitter`)
- `node`/`npm` for Mason's Node-based servers
- `wl-clipboard` on Wayland for the system clipboard
- `rg` and `fd` for Telescope search
