#!/bin/sh
# Run from the portfolio root in the environment documented in README.md.
set -eu
parent=81452287aee213f947675d300fc3e2083c966689
proposal=bcf0849e5a919976f2d0e644eaf4ad1ceaf8fccb
cache=.work/contributions
mkdir -p "$cache"
repo="$cache/torcheval"
if [ ! -d "$repo" ]; then
    git init -q --bare "$repo"
fi
if ! git -C "$repo" cat-file -e "$proposal^{commit}" 2>/dev/null; then
    git -C "$repo" fetch -q --depth=2 https://github.com/RahmatullohToirov/torcheval.git "$proposal"
fi
test "$(git -C "$repo" rev-parse "$proposal^")" = "$parent"
for rev in "$parent" "$proposal"; do
    tree="$cache/torcheval-$rev"
    if [ ! -d "$tree" ]; then
        git -C "$repo" worktree add -q --detach "../torcheval-$rev" "$rev"
    fi
    test "$(git -C "$tree" rev-parse HEAD)" = "$rev"
    git -C "$tree" diff --exit-code HEAD -- torcheval
    if [ "$rev" = "$parent" ]; then
        PYTHONPATH="$tree" python studies/contributions/weighted_auroc.py --baseline
    else
        PYTHONPATH="$tree" python studies/contributions/weighted_auroc.py --device "${1:-cpu}"
    fi
done
