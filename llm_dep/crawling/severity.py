"""Write data/<lib>/migration_evolution_modified.json: migration_evolution.json with a `change_severity` field
(major, moderate or low) added to every change, right after its `type`, then print the counts per level.

- major: the set of names or access paths of the API changes (it appears, disappears, is renamed or re-exported,
  gains or loses a method).
- moderate: names and paths are kept, but the signature changes.
- low: names, paths and parameter structure are kept; only a default value changes, or nothing visible at the
  interface does.
- `active` entries (the API is present at the first milestone) are not changes: they get no `change_severity`
  and are not counted.

The exact conditions per change type are in `severity()`.
"""
import argparse
import collections
import json
import re
from pathlib import Path
from typing import Optional

from .evolution import CALL_AFFECTING, LIBS

MAJOR = {"introduced", "deprecated", "removed", "declared_method_added", "declared_method_removed"}
# Signature changes; default_changed is decided per change. positional_to_keyword_only is not in CALL_AFFECTING
# (which also drives `--unchanged signature` placement) but is a signature change.
MODERATE = CALL_AFFECTING - MAJOR - {"default_changed"} | {"positional_to_keyword_only"}
NO_SEVERITY = {"active"}      # the API is present at the first milestone: a starting state, not a change
LOW = {"implementation_changed", "source_path_changed", "error_message_changed", "class_bases_changed",
       "definition_kind_changed", "assignment_expression_changed", "assignment_targets_changed"}
ANNOTATION = {"parameter_annotation_changed", "return_annotation_changed",
              "declared_method_return_annotation_changed"}
LEVELS = ("major", "moderate", "low")


def norm_annotation(a: str) -> str:
    """Spelling-independent form of an annotation: no quotes or spaces, no `typing.`, builtin generics,
    Optional/Union written with `|`, the members of a top-level `|` sorted."""
    s = re.sub(r"\btyping\.", "", a.replace('"', "").replace("'", "").replace(" ", ""))
    for k in ("List", "Dict", "Tuple", "Set", "Type"):
        s = re.sub(rf"\b{k}\[", k.lower() + "[", s)
    m = re.fullmatch(r"Optional\[(.*)\]", s)
    if m:
        s = m.group(1) + "|None"
    m = re.fullmatch(r"Union\[(.*)\]", s)
    if m:
        s = m.group(1).replace(",", "|")
    return "|".join(sorted(s.split("|")))


def _export_pairs(binding):
    """Set of (v1/v2, exported name) of a tf_export binding, None when it has no export_names."""
    e = binding.get("export_names")
    return None if e is None else frozenset((k, n) for k, names in e.items() for n in names)


def _param_shape(method):
    """(name, kind) of the parameters of a declared method, in order."""
    return [(p["name"], p["kind"]) for p in method.get("parameters", [])]


def severity(c: dict) -> Optional[str]:
    """Level of a change, None for the NO_SEVERITY types."""
    t, old, new = c["type"], c["old_value"], c["new_value"]
    if t in NO_SEVERITY:
        return None
    if t in MAJOR:
        return "major"
    if t in MODERATE:
        return "moderate"
    if t in LOW:
        return "low"
    if t == "declared_methods_changed":                  # list of method names; order alone does not count
        return "major" if set(json.loads(old)) != set(json.loads(new)) else "low"
    if t == "public_binding_changed":                    # only tf_export names (tensorflow) are access paths
        po, pn = _export_pairs(json.loads(old)), _export_pairs(json.loads(new))
        return "major" if po is not None and pn is not None and po != pn else "low"
    if t == "default_changed":                           # JSON null = no default (required parameter)
        return "moderate" if (old is None) != (new is None) else "low"
    if t in ANNOTATION:
        if old is None:                                  # annotation only added
            return "low"
        if new is None:                                  # annotation removed
            return "moderate"
        return "low" if norm_annotation(old) == norm_annotation(new) else "moderate"
    if t == "declared_method_implementation_changed":
        return "moderate" if _param_shape(json.loads(old)) != _param_shape(json.loads(new)) else "low"
    raise ValueError(f"unknown change type {t!r} ({c['api']})")


def _with_severity(c: dict, lv: str) -> dict:
    """Copy of the change with `change_severity` right after `type`."""
    out = {}
    for k, v in c.items():
        out[k] = v
        if k == "type":
            out["change_severity"] = lv
    return out


def _row(name: str, counts: collections.Counter) -> str:
    return f"{name:14}" + "".join(f"{counts[lv]:>10,}" for lv in LEVELS) + f"{sum(counts.values()):>10,}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    ap.add_argument("--libs", nargs="+", default=LIBS)
    args = ap.parse_args()

    total = collections.Counter()
    print(f"{'library':14}" + "".join(f"{lv:>10}" for lv in LEVELS) + f"{'total':>10}")
    for lib in args.libs:
        src = Path(args.data) / lib / "migration_evolution.json"
        with open(src, encoding="utf-8") as f:
            evolution = json.load(f)
        counts = collections.Counter()
        for mapping in evolution:
            for ms in mapping["milestones"]:
                changes = []
                for c in ms["changes"]:
                    lv = severity(c)
                    if lv:
                        counts[lv] += 1
                        c = _with_severity(c, lv)
                    changes.append(c)
                ms["changes"] = changes
        with open(src.with_name("migration_evolution_modified.json"), "w", encoding="utf-8") as f:
            json.dump(evolution, f, indent=2, ensure_ascii=False)   # same layout as migration_evolution.json
            f.write("\n")
        total += counts
        print(_row(lib, counts))
    print(_row("total", total))


if __name__ == "__main__":
    main()
