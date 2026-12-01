# Check the top-level counters for each explicitly requested TLAPS proof module.
BEGIN {
    split(modules, files, " ")
    for (i in files) {
        sub(/\.tla$/, "", files[i])
        expected[files[i]] = 1
    }
}

/^---- summary of module "[^"]+" ----$/ {
    current = $0
    sub(/^---- summary of module "/, "", current)
    sub(/" ----$/, "", current)
    if (current in expected) seen[current]++
    next
}

/^====$/ {
    if (current in expected) closed[current]++
    current = ""
    next
}

current in expected && /^  obligations_count = [0-9]+$/ {
    obligation_counts[current]++
    obligations[current] = $3
}

current in expected && /^  (missing|omitted)_proofs_count / {
    if ($0 !~ / = 0$/) incomplete[current] = 1
}

END {
    for (module in expected) {
        if (seen[module] != 1 || closed[module] != 1) {
            problem = "requires one complete TLAPS summary"
        } else if (incomplete[module]) {
            problem = "contains missing or omitted proofs"
        } else if (obligation_counts[module] != 1 || obligations[module] < 1) {
            problem = "has no valid positive obligation count"
        } else {
            continue
        }
        printf "%s: %s\n", module, problem > "/dev/stderr"
        failed = 1
    }
    exit failed
}
