error=$(sh /opt/lab/error.sh) || { echo '{"ok": false, "value": "sin respuesta"}'; exit; }
awk -v e="$error" 'BEGIN { printf "{\"ok\": %s, \"value\": \"%.0f %%\"}", e < 8 ? "true" : "false", e }'
