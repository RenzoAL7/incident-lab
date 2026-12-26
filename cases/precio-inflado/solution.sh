cd /srv/modelo
python3 - <<'PY'
import re
s = open("api.py").read()
s = re.sub(r"def variables\(aviso\):.*?\n\n\n", "", s, flags=re.S)
s = s.replace("from http.server", "from variables import variables\nfrom http.server", 1)
open("api.py", "w").write(s)
PY
rc-service modelo restart
sleep 1
