
# Default code editor and terminal
set -gx EDITOR nvim
set -gx VISUAL nvim
set -gx TERMINAL foot

if status is-interactive
    # Use columns for ls; the existing ll/lla abbreviations keep long listings.
    if command -q eza
        alias ls='eza --icons --group-directories-first'
    end

    # Fuzzy history (Ctrl+R), files (Ctrl+T), and directories (Alt+C).
    if command -q fzf
        if not set -q FZF_DEFAULT_OPTS
            set -gx FZF_DEFAULT_OPTS '--height=50% --layout=reverse --border=sharp'
        end
        if command -q fd
            set -gx FZF_DEFAULT_COMMAND 'fd --type f --hidden --exclude .git'
            set -gx FZF_ALT_C_COMMAND 'fd --type d --hidden --exclude .git'
        end
        if command -q bat; and command -q eza
            set -gx FZF_CTRL_T_OPTS "--walker-skip .git,node_modules,target --preview 'bat --color=always --style=numbers --paging=never --line-range=:200 -- {} 2>/dev/null || eza --color=always --icons --group-directories-first -- {}' --preview-window 'right,55%,border-left,<90(down,50%)'"
        end
        fzf --fish | source
    end

    # Create a directory and enter it.
    function take
        if test (count $argv) -ne 1
            echo 'usage: take <directory>'
            return 1
        end
        mkdir -p -- $argv[1]; and cd -- $argv[1]
    end

    # Pick a file with fd + fzf and open it in the editor.
    function fe
        if not command -q fd; or not command -q fzf
            echo 'fe: fd and fzf are required'
            return 1
        end
        set -l file (fd --type f --hidden --exclude .git | fzf --preview 'bat --color=always --style=numbers --paging=never --line-range=:200 -- {} 2>/dev/null')
        test -n "$file"; and $EDITOR -- $file
    end

    # Tree view up to two levels deep.
    abbr lt 'eza --tree --level=2 --icons --group-directories-first'

    # Replace the Caelestia startup banner with a compact Berserk greeting.
    function fish_greeting
        set_color white
        if command -q figlet
            command figlet -f small -w 80 BERSERK
        else
            printf '\n  B E R S E R K\n\n'
        end
        set_color red
        printf '  𒉭'
        set_color brblack
        printf '  STRUGGLER\n\n'
        set_color normal
        if command -q fastfetch
            command fastfetch --key-padding-left 5
        end
    end
end
