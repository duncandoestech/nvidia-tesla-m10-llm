import time, reader
eyes = reader.Eyes()
def see():
    t = time.time(); f = eyes.look()
    while f["state"] == "running" and not f.get("piece") and time.time() - t < .6: time.sleep(.05); f = eyes.look()
    return f
