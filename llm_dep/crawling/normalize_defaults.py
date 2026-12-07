"""Drop `default_changed` events whose old and new default are the same value written differently, then merge
every milestone left without a change into the previous one.

Same value, other spelling (compared after normalisation):
- numbers: `1` / `1.0`; booleans written as integers: `0` / `False`, `1` / `True`;
- quotes: `'deprecated'` / `deprecated`;
- renamed aliases of one value: `Image.X` / `PIL.Image.X` / `PILImageResampling.X`, `AnnotionFormat` (typo) /
  `AnnotationFormat`, `CollectiveCommunication.AUTO` / `CommunicationImplementation.AUTO`;
- a string and a dotted name ending with it: `'coco_detection'` / `AnnotionFormat.COCO_DETECTION`, `np.mean` /
  `'mean'`;
- `...`: a default read from a stub (`.pyi`) or an overload, not a value.

A merged milestone's interval joins the previous one; the next milestone is then compared to that previous
version. The first milestone of a path is never merged. Reads data/<lib>/migration_evolution.json, writes
<out>/<lib>/migration_evolution.json (default: dry run, prints what would change).
"""
import argparse
import json
import re
from pathlib import Path

from .evolution import LIBS

ALIASES = [(r"^(PIL\.)?Image\.|^PILImageResampling\.", "RESAMPLE."),
           (r"AnnotionFormat", "AnnotationFormat"),
           (r"^[\w.]*CollectiveCommunication\.AUTO$|^[\w.]*CommunicationImplementation\.AUTO$", "COMMUNICATION.AUTO")]


def _norm(v: str) -> str:
    s = v.strip().strip("'\"")
    for pat, rep in ALIASES:
        s = re.sub(pat, rep, s)
    return s


def same_default(old, new) -> bool:
    """True when two non-null defaults are one value written differently (see the module docstring)."""
    if old is None or new is None:
        return False
    if old == "..." or new == "...":
        return True
    try:
        if float(old) == float(new):
            return True
    except ValueError:
        pass
    if {old, new} in ({"0", "False"}, {"1", "True"}):
        return True
    a, b = _norm(old), _norm(new)
    if a == b:
        return True
    return a.lower() == b.split(".")[-1].lower() or b.lower() == a.split(".")[-1].lower()


def normalize(evolution: list):
    """In place; returns (dropped events, merged milestones) as lists of (mapping_id, version, detail)."""
    dropped, merged = [], []
    for m in evolution:
        kept = []
        for i, ms in enumerate(m["milestones"]):
            changes = []
            for c in ms["changes"]:
                if c["type"] == "default_changed" and same_default(c["old_value"], c["new_value"]):
                    dropped.append((m["mapping_id"], ms["version"], (c["api"], c["parameter"], c["old_value"], c["new_value"])))
                else:
                    changes.append(c)
            had_changes = bool(ms["changes"])
            ms["changes"] = changes
            if i > 0 and had_changes and not changes:
                merged.append((m["mapping_id"], ms["version"], kept[-1]["version"]))
                continue
            if kept and ms.get("compared_to_version") is not None:
                ms["compared_to_version"] = kept[-1]["version"]
            kept.append(ms)
        m["milestones"] = kept
    return dropped, merged


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", help="write <out>/<lib>/migration_evolution.json (omit for a dry run)")
    args = ap.parse_args()
    total_d = total_m = 0
    for lib in LIBS:
        evolution = json.load(open(Path(args.data) / lib / "migration_evolution.json", encoding="utf-8"))
        dropped, merged = normalize(evolution)
        total_d += len(dropped)
        total_m += len(merged)
        for mid, v, (api, p, o, n) in dropped:
            print(f"{lib} #{mid} {v}: drop default_changed {api}({p}) {o!r} -> {n!r}")
        for mid, v, prev in merged:
            print(f"{lib} #{mid}: merge milestone {v} into {prev}")
        if args.out:
            f = Path(args.out) / lib / "migration_evolution.json"
            f.parent.mkdir(parents=True, exist_ok=True)
            with open(f, "w", encoding="utf-8") as out:
                json.dump(evolution, out, indent=2, ensure_ascii=False)
                out.write("\n")
    print(f"dropped events: {total_d}; merged milestones: {total_m}" + ("" if args.out else " (dry run)"))


if __name__ == "__main__":
    main()
