# throwaway game, not a Hermes game: random spots from the list, is the board afterwards exactly what the list promised?
import random, subprocess, time, reader, spots, server_see as V
def keys(*k): subprocess.run(["xdotool", "key", "--delay", "30", *k])
random.seed(3); keys("Return"); time.sleep(.6); ok = n = rows = 0; ms = []
for i in range(45):
    f = V.see()
    if f["state"] != "running" or not f.get("piece"): print("stop", f["state"], f.get("piece")); break
    t = time.time(); l = spots.spots(f["stack"], f["piece"]); ms.append(time.time() - t)
    good = [s for s in l if s[3]] or sorted(l, key=lambda s: (s[2], s[4]))[:5]; s = random.choice(good)
    keys(*[k if k in ("space", "z") else k.capitalize() for k in s[5].split()]); time.sleep(.35); g = V.see(); n += 1; rows += s[3]
    want = [[int(x) for x in r] for r in s[6][:20]]; got = [[int(x not in ".?") for x in r] for r in g["stack"]]
    ok += want == got
    if want != got: print("DIFFERENT", i, f["piece"], s[:6], "\n", reader.text(g))
print(f"landings as predicted {ok}/{n}, rows predicted {rows}, screen: score {g['score']} lines {g['lines']}, list takes {max(ms)*1000:.0f} ms at most")
