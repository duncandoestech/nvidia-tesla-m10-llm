import json,os,urllib.request
URL=os.environ.get("MODEL_URL","http://127.0.0.1:8080"); MODEL=os.environ.get("MODEL","qwen4")
def post(d): return json.load(urllib.request.urlopen(urllib.request.Request(URL+"/v1/chat/completions",json.dumps({**d,"model":MODEL}).encode(),{"Content-Type":"application/json"}),timeout=90))
