codigo=$(curl -s -o /dev/null -m 5 -w '%{http_code}' localhost)
[ "$codigo" = 200 ] && ok=true || ok=false
printf '{"ok": %s, "value": "%s"}' "$ok" "$codigo"
