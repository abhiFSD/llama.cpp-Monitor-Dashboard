#!/usr/bin/env bash
# Starts the mock server in both modes and checks the endpoints the dashboard reads.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m py_compile mock-server.py hw-metrics.py

python3 mock-server.py --port 18089 & P1=$!
python3 mock-server.py --port 18090 --router & P2=$!
trap 'kill $P1 $P2 2>/dev/null || true' EXIT
sleep 1

code() { curl -s -o /dev/null -w '%{http_code}' "$1"; }
expect() { [ "$(code "$2")" = "$1" ] || { echo "FAIL: $2 expected $1, got $(code "$2")"; exit 1; }; }

expect 200 localhost:18089/monitor.html
expect 200 localhost:18089/metrics
expect 200 localhost:18089/slots
expect 200 localhost:18089/hw
expect 400 localhost:18090/slots
expect 400 "localhost:18090/metrics?model=wrong"
expect 200 "localhost:18090/slots?model=demo-model"
expect 200 localhost:18090/v1/models

curl -s localhost:18089/slots | python3 -c 'import json,sys; s=json.load(sys.stdin); assert len(s)==4 and all("is_processing" in x and "next_token" in x for x in s), s'
curl -s localhost:18089/metrics | grep -q '^llamacpp:tokens_predicted_total '

# The dashboard script must parse.
python3 - <<'PY'
import re,subprocess,tempfile
html=open('monitor.html').read()
js="\n".join(re.findall(r"<script>(.*?)</script>",html,re.S))
assert "api('/metrics')" in js and "api('/slots')" in js
f=tempfile.NamedTemporaryFile('w',suffix='.js',delete=False); f.write(js); f.close()
subprocess.check_call(['node','--check',f.name])
PY
echo "smoke: ok"
