"""MCP server (stdio) with one read-only tool: look."""
import json, os, sys, time
import reader, spots
eyes = reader.Eyes()
def see():
    """right after a drop or a cleared row there is no piece for a moment: wait for it (at most 0.6 s)"""
    t = time.time(); f = eyes.look()
    while f["state"] == "running" and not f.get("piece") and time.time() - t < .6: time.sleep(.05); f = eyes.look()
    return f
NEW = "/tmp/tetris-new"; LAST = "/tmp/tetris-last.json"; top = {}
def guard(f):
    """space on the GAME OVER screen starts a new game. If the score falls, the game Hermes was playing is over: say so, with its last
    seen numbers. The runner creates NEW before each game."""
    global top
    if os.path.exists(NEW): os.remove(NEW); top = {}
    if top.get("over"): return top
    if top and f["state"] in ("running", "game over") and f["score"] is not None and f["score"] < top["score"]:
        time.sleep(.15); f = eyes.look()                                 # read twice before believing it
        if f["score"] is not None and f["score"] < top["score"]: top = {**top, "state": "game over", "over": True}; json.dump(top, open(LAST, "w")); return top
    if f["state"] in ("running", "game over", "paused") and f["score"] is not None:
        top = {k: f[k] for k in ("state", "score", "lines", "level")}; json.dump(top, open(LAST, "w"))
    return f
def show(f):
    f = guard(f)
    if f.get("over"): return f"state: game over   score {f['score']}   lines {f['lines']}   level {f['level']}\nThis game is finished (last numbers seen). A key press afterwards started a new game; do not play it."
    t = reader.text(f)
    return t + "\n" + spots.text(f["stack"], f["piece"]) if f["state"] == "running" and f.get("piece") else t
TOOL = {"name": "look", "description": "Read the Tetris window from the screen: state, score, lines, level, current piece, hold, next pieces, the settled stack row by row the column heights, and every place where the current piece can land with plain facts (not ranked). Looks only; it cannot press keys.", "inputSchema": {"type": "object", "properties": {}}, "annotations": {"readOnlyHint": True}}
for line in sys.stdin:
    try: m = json.loads(line)
    except ValueError: continue
    if "id" not in m: continue
    k = m.get("method"); r = None; e = None
    if k == "initialize": r = {"protocolVersion": m["params"].get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "eyes", "version": "1"}}
    elif k == "tools/list": r = {"tools": [TOOL]}
    elif k == "ping": r = {}
    elif k == "tools/call":
        try: r = {"content": [{"type": "text", "text": show(see())}]}
        except Exception as x: r = {"content": [{"type": "text", "text": f"cannot read the screen: {x}"}], "isError": True}
    else: e = {"code": -32601, "message": "unknown method"}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], **({"error": e} if e else {"result": r})}), flush=True)
