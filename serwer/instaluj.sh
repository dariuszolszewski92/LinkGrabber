#!/bin/sh
# Instalacja LinkGrabber Relay na serwerze z Linuksem (Debian / Ubuntu) – VPS albo serwer domowy.
# Zwykle nie trzeba uruchamiać tego ręcznie: LinkGrabber robi to sam (Z telefonu → Poza domem → Skonfiguruj).
# Uruchom jako root w folderze z plikami.
#
#  Serwer z publicznym adresem i domeną (HTTPS zapewni Caddy na portach 80 i 443):
#      sh instaluj.sh lg.example.com
#  Jeśli porty 80/443 zajmuje już inny serwer WWW (nginx, Nginx Proxy Manager, Traefik…), instalator
#  nie rusza go – pośrednik słucha wtedy na porcie 8787, a domenę trzeba skierować na niego w tamtym serwerze.
#
#  Dostawca sam daje adres HTTPS do wybranego portu (np. Mikrus: srvNN-PORT.wykr.es):
#      sh instaluj.sh --port PORT adres.example.com
#  Pośrednik słucha wtedy bezpośrednio na tym porcie (IPv6 i IPv4), bez Caddy.
set -eu

PORT=""
if [ "${1:-}" = "--port" ]; then
  PORT="${2:-}"; DOMAIN="${3:-}"
  case "$PORT" in ''|*[!0-9]*) echo "Podaj numer portu, np.: sh instaluj.sh --port 8787 lg.example.com"; exit 1;; esac
else
  DOMAIN="${1:-}"
fi
if [ -z "$DOMAIN" ]; then
  echo "Podaj adres serwera, np.:  sh instaluj.sh lg.example.com"
  echo "              albo:       sh instaluj.sh --port 8787 lg.example.com"
  exit 1
fi
if [ "$(id -u)" != 0 ]; then
  echo "Uruchom jako root (np. sudo sh instaluj.sh ...)"; exit 1
fi
HERE="$(cd "$(dirname "$0")" && pwd)"
PROXY_NOTE=""
if [ -z "$PORT" ] && command -v ss >/dev/null; then
  BUSY="$(ss -tlnpH 2>/dev/null | awk '$4 ~ /:(80|443)$/' | grep -v '"caddy"' || true)"
  if [ -n "$BUSY" ]; then
    WHO="$(printf '%s' "$BUSY" | sed -n 's/.*users:(("\([^"]*\)".*/\1/p' | sort -u | tr '\n' ' ')"
    PORT=8787
    PROXY_NOTE="Porty 80/443 zajmuje już ${WHO:-inny serwer WWW}. Pośrednik słucha na porcie 8787 – w tamtym serwerze skieruj https://$DOMAIN na http://ADRES-TEGO-SERWERA:8787 (np. nowy Proxy Host w Nginx Proxy Manager)."
    echo "== $PROXY_NOTE"
  fi
fi

echo "== Python i użytkownik usługi"
command -v python3 >/dev/null || { apt-get update && apt-get install -y python3; }
id lg-relay >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin lg-relay
install -d -m 755 /opt/lg-relay
install -m 644 "$HERE/lg_relay.py" /opt/lg-relay/lg_relay.py
[ -f "$HERE/lgdb.py" ] && install -m 644 "$HERE/lgdb.py" /opt/lg-relay/lgdb.py
[ -f "$HERE/ikona.png" ] && install -m 644 "$HERE/ikona.png" /opt/lg-relay/ikona.png
install -d -m 700 -o lg-relay -g lg-relay /var/lib/lg-relay

echo "== Usługa systemd"
install -m 644 "$HERE/lg-relay.service" /etc/systemd/system/lg-relay.service
install -d /etc/systemd/system/lg-relay.service.d
if [ -n "$PORT" ]; then
  printf '[Service]\nEnvironment=LG_HOST=:: LG_PORT=%s LG_DATA=/var/lib/lg-relay/lg_relay.json\n' "$PORT" \
    > /etc/systemd/system/lg-relay.service.d/port.conf
else
  rm -f /etc/systemd/system/lg-relay.service.d/port.conf
fi
systemctl daemon-reload
systemctl enable lg-relay >/dev/null 2>&1 || true
systemctl restart lg-relay || true
sleep 2
if ! systemctl is-active --quiet lg-relay; then
  # w kontenerach (LXC/OpenVZ) część zabezpieczeń systemd bywa niedostępna – uruchom bez nich
  echo "   (usługa nie wystartowała z pełnymi zabezpieczeniami – uruchamiam w trybie dla kontenerów)"
  cat > /etc/systemd/system/lg-relay.service.d/kontener.conf <<'EOF'
[Service]
ProtectSystem=no
ProtectHome=no
PrivateTmp=no
PrivateDevices=no
EOF
  systemctl daemon-reload
  systemctl restart lg-relay
  sleep 2
fi
if ! systemctl is-active --quiet lg-relay; then
  echo "!! Usługa nie działa. Szczegóły:"; journalctl -u lg-relay -n 20 --no-pager; exit 1
fi

if [ -z "$PORT" ]; then
  echo "== Caddy (HTTPS z darmowym certyfikatem)"
  if ! command -v caddy >/dev/null; then
    apt-get update
    apt-get install -y debian-keyring debian-archive-keyring apt-transport-https curl gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
      | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
      > /etc/apt/sources.list.d/caddy-stable.list
    apt-get update
    apt-get install -y caddy
  fi
  CF=/etc/caddy/Caddyfile
  if ! grep -q "# lg-relay" "$CF" 2>/dev/null; then
    # domyślna strona powitalna Caddy zajmuje port 80 – usuń ją, jeśli plik nie był zmieniany
    if grep -q "^:80" "$CF" 2>/dev/null && ! grep -q "reverse_proxy" "$CF"; then : > "$CF"; fi
    cat >> "$CF" <<EOF

# lg-relay
$DOMAIN {
	reverse_proxy 127.0.0.1:8787
	log {
		output discard
	}
}
EOF
  fi
  systemctl reload caddy || systemctl restart caddy
  PORTS="80/tcp 443/tcp"
else
  PORTS="$PORT/tcp"
fi

if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
  echo "== Zapora ufw: otwieram $PORTS"
  for p in $PORTS; do ufw allow "$p"; done
fi

sleep 1
[ -n "$PROXY_NOTE" ] && printf '\n!! %s\n' "$PROXY_NOTE"
runuser -u lg-relay -- python3 /opt/lg-relay/lg_relay.py kod "https://$DOMAIN" --data /var/lib/lg-relay/lg_relay.json
