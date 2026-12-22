"""Owner-side export from c_dev.py V2 and c_batch.py V3 CPU. Never re-run inference or export candidate IDs."""
import argparse
import hashlib
import json
from pathlib import Path

from rank_transitions import GROUPS, identify


def require(ok):
    if not ok:
        raise ValueError("inconsistent Graph ON report, rank or reference")


def decode(raw):
    def unique(items):
        result = dict(items)
        require(len(result) == len(items))
        return result
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)


def checked_pool(ids):
    require(isinstance(ids, list) and len(ids) <= 8 and all(isinstance(x, str) and x for x in ids))
    require(len(ids) == len(set(ids)))
    return ids


def extract(before, after, group, params, manual):
    require(group in GROUPS)
    left, right = before["rows"][group], after["rows"][group]
    check = after["quality"][group][1]
    require(left.keys() == right.keys() and check["n"] == params[0])
    result = {}
    saved = check["8"]["saved"]
    require(isinstance(manual, dict) and set(manual) == set(saved))
    for key, pair in left.items():
        require(len(pair) == len(right[key]) == 2)
        old = pair[1]
        require(not old["fallback"])
        prior, new = checked_pool(old["ids"]), checked_pool(right[key][1])
        rank = old["rank"]
        if rank is None:
            # CPU reports contain no target ID for an old miss. Only the owner can supply a newly found rank.
            current = manual.get(key)
            if key in saved:
                require(type(current) is int and 1 <= current <= len(new))
                require(new[current-1] not in prior)
        else:
            require(type(rank) is int and 1 <= rank <= len(prior))
            target = prior[rank-1]
            current = new.index(target)+1 if target in new else None
        result[key] = [rank, current]
    verified = identify(result, params)
    for k in ("5", "8"):
        require(check[k]["hits"] == sum((v[1] or 9) <= int(k) for v in result.values()))
        for field in ("lost", "saved"):
            require(sorted(check[k][field]) == sorted(verified[field+k]))
    require(sorted(check["rank_changes"]) == sorted(key for key,(a,b) in result.items() if a != b))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("protected_v2", "v3_cpu_dir", "metrics", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--saved", type=Path, help="Only missing V3 ranks for new Top 8 hits, grouped by Dev set")
    args = parser.parse_args()
    try:
        raw = args.protected_v2.read_bytes()
        ref = decode((args.v3_cpu_dir / "manifest.json").read_bytes())
        require(ref["comparison"] == "V3_vs_V2" and ref["graph"] == "ON" and ref["provider"] == "CPUExecutionProvider")
        require(ref["reference_sha256"] == hashlib.sha256(raw).hexdigest())
        before, after = decode(raw), decode((args.v3_cpu_dir / "batch_1.json").read_bytes())
        data = args.metrics.read_bytes()
        require(hashlib.sha256(data).hexdigest() == "408d203da19904267e3136d8328dcb232692ded2337d44bd09f3b973c896fd2b")
        metrics = decode(data)
        need = {g:after["quality"][g][1]["8"]["saved"] for g in GROUPS}
        # Never print a supplied identifier before checking it belongs to the anonymous roster.
        import re
        for group, keys in need.items():
            require(isinstance(keys, list) and len(keys) == metrics["gained_lost_at5_at8"][group][1][0])
            require(all(re.fullmatch(r"[1-4]\.[1-9][0-9]?", x) for x in keys))
        if any(need.values()) and not args.saved:
            parser.exit(2, "Supply --saved for new hits only. Replace null with 1..8: " +
                        json.dumps({g:dict.fromkeys(ids) for g, ids in need.items() if ids})+"\n")
        manual = decode(args.saved.read_bytes()) if args.saved else {}
        require(isinstance(manual,dict) and not set(manual).difference(GROUPS))
        output = {}
        for group in GROUPS:
            row = metrics["counts_at5_at8"][group]
            params = (row["n"], *row["values"][-2:], metrics["gained_lost_at5_at8"][group])
            output[group] = extract(before, after, group, params, manual.get(group, {}))
        for group in ("D1","D2"):
            require(output[group].keys() == output[group+"_runtime"].keys())
        with args.output.open("x",encoding="utf-8") as file:
            json.dump(output,file,sort_keys=True)
    except (ValueError, KeyError, TypeError, OSError, IndexError, AttributeError):
        parser.error("Invalid input, inconsistent reference or output already exists. No benchmark was run.")


if __name__ == "__main__":
    main()
