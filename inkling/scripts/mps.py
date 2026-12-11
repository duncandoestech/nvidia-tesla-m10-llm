import json, sys, collections
rows = collections.OrderedDict()
for l in open("/data/inkling2/m10-4x/results.jsonl"):
    d = json.loads(l)
    if d["test"] != "fresh" or "draft" not in d or not d.get("draft"): continue
    acc = int(d["draft"].split("/")[0]); steps = d["gen_tokens"] - acc
    lab = d["label"].rsplit("-r", 1)[0]
    rows.setdefault(lab, []).append((d["write_tps"], 1000 * d["write_s"] / steps, acc / d["gen_tokens"]))
want = sys.argv[1:]
for lab, v in rows.items():
    if want and lab not in want: continue
    print("%-8s write %s | ms/step %s | accepted share %s" % (lab, " ".join("%.1f" % a for a, _, _ in v), " ".join("%.1f" % b for _, b, _ in v), " ".join("%.2f" % c for _, _, c in v)))
