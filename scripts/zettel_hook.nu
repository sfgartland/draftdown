# 1. Define the Editor Commands
def --env run_zk_file [code: string] {
    if ("zk_files" in $env) and ($code in $env.zk_files) {
        let file = ($env.zk_files | get $code)
        # Use hxm as requested
        hxm $file
    } else {
        print $"($code) is not currently mapped to a file."
    }
}

export def --env e1 [] { run_zk_file "e1" }
export def --env e2 [] { run_zk_file "e2" }
export def --env e3 [] { run_zk_file "e3" }
export def --env e4 [] { run_zk_file "e4" }
export def --env e5 [] { run_zk_file "e5" }

# 2. Define the Directory Change Hook logic
let zk_hook = { |before, after|
    let roots = [
        "/home/severingartland/Study/_Zettlekasten",
        "/home/severingartland/windows/Users/sfgar/Documents/Study/_Zettlekasten"
    ]
    
    let is_in_zk = ($roots | any { |root| $after | str starts-with $root })
    
    if not $is_in_zk {
        return {}
    }

    let recent = (
        try { 
            if (which fd | is-not-empty) {
                ^fd . $after --type file --changed-within "1 month" 
                | lines 
                | each { |it| ls $it } 
                | flatten
                | sort-by modified -r 
                | first 5
            } else {
                ls **/* | where type == file 
                | sort-by modified -r 
                | first 5 
            }
        } catch { [] }
    )

    if ($recent | is-empty) {
        let empty_zk = { zk_files: {} }
        load-env $empty_zk
        return $empty_zk
    }

    print $"
(ansi magenta_bold)RECENTLY EDITED IN THIS SUBTREE:(ansi reset)"

    let codes = ["e1", "e2", "e3", "e4", "e5"]
    let now = (date now)
    mut zk_files = {}

    for i in 0..(($recent | length) - 1) {
        let file = ($recent | get $i)
        let code = ($codes | get $i)
        
        let abs_file = $file.name
        let rel_path = ($abs_file | str replace $"($after)/" "")
        
        # Smart Trimming
        let target_total = 50
        mut current_total = ($rel_path | str length)
        mut display_name = $rel_path

        if $current_total > $target_total {
            let parts = ($rel_path | split row "/")
            mut lens = ($parts | each { str length })
            
            while $current_total > $target_total {
                let max_len = ($lens | math max)
                if $max_len <= 5 { break }
                let max_idx = ($lens | enumerate | where item == $max_len | first | get index)
                $lens = ($lens | update $max_idx ($max_len - 1))
                $current_total -= 1
            }
            
            mut truncated_parts = []
            for j in 0..(($parts | length) - 1) {
                let p = ($parts | get $j)
                let l = ($lens | get $j)
                if ($p | str length) > $l {
                    let left_len = ([0 (($l - 3) // 2)] | math max)
                    let right_len = ([0 ($l - 3 - $left_len)] | math max)
                    let left_str = ($p | str substring 0..<$left_len)
                    let right_str = ($p | str substring (($p | str length) - $right_len)..)
                    $truncated_parts = ($truncated_parts | append $"($left_str)...($right_str)")
                } else {
                    $truncated_parts = ($truncated_parts | append $p)
                }
            }
            $display_name = ($truncated_parts | str join "/")
        }

        # Time calculation
        let duration = ($now - $file.modified)
        let diff_sec = ($duration / 1sec | math floor)
        
        let time_str = if $diff_sec < 60 {
            $"($diff_sec)s ago"
        } else if $diff_sec < 3600 {
            $"(($diff_sec // 60))m ago"
        } else if $diff_sec < 86400 {
            $"(($diff_sec // 3600))h ago"
        } else {
            $"(($diff_sec // 86400))d ago"
        }

        $zk_files = ($zk_files | insert $code $abs_file)
        let padded_name = ($display_name | fill -w 50 -c ' ')
        print $" (ansi green_bold)[($code)](ansi reset) ($padded_name) (ansi dark_gray_italic)(($time_str))(ansi reset)"
    }
    print ""

    let env_update = { zk_files: $zk_files }
    load-env $env_update
    return $env_update
}

# Ensure hooks and env_change exist
if not ("hooks" in $env.config) { $env.config = ($env.config | upsert hooks {}) }
if not ("env_change" in $env.config.hooks) { $env.config.hooks = ($env.config.hooks | upsert env_change {}) }
if not ("PWD" in $env.config.hooks.env_change) { $env.config.hooks.env_change = ($env.config.hooks.env_change | upsert PWD []) }

$env.config.hooks.env_change.PWD = ($env.config.hooks.env_change.PWD | append $zk_hook)
