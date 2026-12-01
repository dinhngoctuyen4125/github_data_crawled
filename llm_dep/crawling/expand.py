"""Write data/<lib>/{O,U}_expand.json: {O,U}_all.json with the `versions` of some samples widened so that
short cells get filled, ignoring whether the call really works at the added versions.

For each (mapping, O/U) cell below its target (the crawl's target: max(largest U/O cell of BEFORE,
--min-target), at most the library's crawl --cap, CAPS; report has no cap), the samples of that mapping
closest to the cell get their version range widened contiguously, left or right, just up to the cell (the
feasible milestones in between are added too), until the cell reaches the target or no sample is left.
Cells are taken nearest first, so a sample already widened towards one cell is reused for the next. A cell
can reach at most the number of samples of its mapping: this only fills version gaps, never a lack of samples.
`versions` is shared by every mapping a U sample counts for, so a widening also counts for those mappings.
"""
import argparse
import collections
import json
from pathlib import Path

from packaging.version import Version

from .evolution import LIBS, Evolution
from .quota import Quota, parse_counts_md

CAPS = {"tensorflow": 500}       # run.py --cap of each library's crawl (run_others.ps1, crawling/README.md)


def sample_paths(ev: Evolution, lib: str, kind: str, s: dict):
    """The paths (mappings) a sample of {kind}_all.json counts for."""
    if kind == "O":
        ps = ev.paths_for("O", s["deprecated api"][0])
    else:
        ps = [p for p in ev.paths_for("U", s["replacement api"]) if p.deprecated_api in s["deprecated api"]]
    return [p for p in ps if p.library == lib]


def widen(i: int, cov: set, feas: set) -> list:
    """Feasible milestone indices to add to `cov` (i not in it) so that it covers index i: the milestones
    from its nearest end up to i, or i alone when i lies in a gap inside its range."""
    lo, hi = min(cov), max(cov)
    if lo < i < hi:
        return [i]
    return [x for x in (range(i, lo) if i < lo else range(hi + 1, i + 1)) if x in feas]


def expand_path(p, kind: str, target: int, members: list, vers: list, max_steps,
                spent: collections.Counter):
    """Widen the versions (vers[j], sets of milestone strings) of members[...] for one mapping and kind;
    spent[j] = milestones already added to sample j (by any mapping), checked against max_steps.
    Returns (stats, log line or None)."""
    feas = {i for i, ms in enumerate(p.milestones) if p.feasible(kind, ms)}
    cov = {j: {i for i in feas if p.milestones[i] in vers[j]} for j in members}
    cov = {j: c for j, c in cov.items() if c}           # a sample with no version of this mapping has no anchor
    have = collections.Counter(i for c in cov.values() for i in c)
    short0 = {i for i in feas if have[i] < target}

    def candidates(i):
        """(milestones to add, sample, those milestones) for the samples not covering i, nearest first."""
        cands = sorted((len(w), j, w) for j, c in cov.items() if i not in c for w in [widen(i, c, feas)])
        return [x for x in cands if max_steps is None or spent[x[1]] + x[0] <= max_steps]

    changed = collections.Counter()
    short = set(short0)
    while short:
        d0, i, cands = min(((cs[0][0] if cs else float("inf")), i, cs)
                           for i in sorted(short) for cs in [candidates(i)])
        if not cands:                                   # no cell has a candidate left
            break
        short.discard(i)
        for d, j, w in cands[:max(0, target - have[i])]:
            for x in w:
                cov[j].add(x)
                vers[j].add(p.milestones[x])
                have[x] += 1
            changed[j] += d
            spent[j] += d
    stats = collections.Counter(cells=len(short0), filled=sum(have[i] >= target for i in short0),
                                deficit=sum(max(0, target - have[i]) for i in feas))
    line = None
    if changed:
        line = (f"  #{p.mapping_id} {kind} {p.deprecated_api} -> {p.replacement_api} (target {target}): "
                f"{len(changed)} samples widened by {sum(changed.values())} milestones "
                f"(max {max(changed.values())}), cells filled {stats['filled']}/{stats['cells']}")
    return stats, line


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    ap.add_argument("--before", default="manual_reviews/API_MIGRATION_COUNTS_BEFORE.md")
    ap.add_argument("--min-target", type=int, default=50, help="same value as report --min-target")
    ap.add_argument("--cap", type=int, default=None,
                    help="at most this target for every library (0: none); default: the crawl's caps, %s" % CAPS)
    ap.add_argument("--max-steps", type=int, default=None,
                    help="widen a sample by at most this many milestones (default: no limit)")
    ap.add_argument("--libs", nargs="+", default=LIBS)
    args = ap.parse_args()

    data = Path(args.data)
    ev = Evolution(data)
    before = parse_counts_md(Path(args.before), ev)
    for lib in args.libs:
        cap = CAPS.get(lib) if args.cap is None else (args.cap or None)
        quota = Quota(ev, before, cap=cap, min_target=args.min_target)
        for kind in "OU":
            src = data / lib / f"{kind}_all.json"
            if not src.exists():
                print(f"{src}: missing, skipped")
                continue
            with open(src, encoding="utf-8") as f:
                samples = json.load(f)
            vers = [set(s["versions"]) for s in samples]
            members = collections.defaultdict(list)
            for j, s in enumerate(samples):
                for p in sample_paths(ev, lib, kind, s):
                    members[p.mapping_id].append(j)
            total, log, spent = collections.Counter(), [], collections.Counter()
            for p in sorted(ev.library_paths(lib), key=lambda p: p.mapping_id):
                stats, line = expand_path(p, kind, quota.target[p.mapping_id], members[p.mapping_id], vers,
                                          args.max_steps, spent)
                total += stats
                if line:
                    log.append(line)
            widened = [j for j, n in spent.items() if n]  # samples with at least one added milestone
            for j in widened:
                samples[j]["versions"] = sorted(vers[j], key=Version)
            n_changed = len(widened)
            out = data / lib / f"{kind}_expand.json"
            with open(out, "w", encoding="utf-8") as f:
                json.dump(samples, f, indent=2, ensure_ascii=False)
            print(f"{out}: {len(samples)} samples, {n_changed} with widened versions; short cells filled "
                  f"{total['filled']}/{total['cells']}, remaining deficit {total['deficit']:,}")
            for line in log:
                print(line)


if __name__ == "__main__":
    main()
