"""Un `claude` finto: parla davvero col server delle letture, poi risponde. Il primo argomento dice come comportarsi."""
import json
import os
import sys
import time
import urllib.request

modo, a = sys.argv[1], sys.argv[2:]
domanda = sys.stdin.buffer.read().decode("utf-8")
with open(a[a.index("--mcp-config") + 1], encoding="utf-8") as f:
    casa = json.load(f)["mcpServers"]["casa"]


def dico(**m):
    print(json.dumps(m), flush=True)


def chiama(metodo, **p):
    r = urllib.request.Request(casa["url"], json.dumps({"jsonrpc": "2.0", "id": 1, "method": metodo, "params": p})
                               .encode(), {**casa["headers"], "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=10) as x:
        return json.load(x)["result"]


if modo == "scaduto":
    dico(type="result", subtype="success", is_error=True, result="Not logged in")
    sys.exit(1)
if modo == "muto":
    time.sleep(30)
nomi = [f"mcp__casa__{x['name']}" for x in chiama("tools/list")["tools"]]
dico(type="system", subtype="init", tools=nomi + (["Bash"] if modo == "troppo" else []))
letto = chiama("tools/call", name="cerca", arguments={"parole": "luce guardaroba"})
male = chiama("tools/call", name="accendi", arguments={"id": "light.x"})
chiavi = sorted(k for k in os.environ if k.upper().startswith(("ANTHROPIC", "CLAUDE")))
dico(type="result", subtype="success", is_error=False, num_turns=3, result="<breve>Fatto.</breve><resoconto>"
     + json.dumps({"domanda": domanda, "letto": letto, "male": male["isError"], "chiavi": chiavi,
                   "cartella": os.listdir("."), "argomenti": [x for x in a if "\n" not in x]}) + "</resoconto>")
