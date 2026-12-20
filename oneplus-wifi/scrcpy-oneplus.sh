#!/usr/bin/env bash
set +x
set -euo pipefail
export LC_ALL=C
readonly managed='scrcpy-oneplus-wifi.service'
readonly title='OnePlus Nord CE 2 · scrcpy'
action=${1:-}; shift || true

has_gui() { [[ -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]] && command -v kdialog >/dev/null; }
note() { printf '%s\n' "$1"; if has_gui; then kdialog --title 'OnePlus por Wi-Fi' --msgbox "$1" || true; fi; }
fail() { note "$1"; exit 1; }
input() {
  if has_gui; then kdialog --title 'OnePlus por Wi-Fi' --inputbox "$1" "${2-}"
  else local s; printf '%s ' "$1" >&2; IFS= read -r s; printf '%s\n' "${s:-${2-}}"; fi
}
passcode() {
  if has_gui; then kdialog --title 'Emparejar OnePlus' --password 'Escribe el código de seis cifras que aparece en el móvil:'
  else local s; IFS= read -r -s -p 'Código de seis cifras: ' s; printf '\n' >&2; printf '%s\n' "$s"; fi
}
valid_endpoint() {
  python3 - "$1" <<'PY'
import ipaddress,re,sys
m=re.fullmatch(r'(\d{1,3}(?:\.\d{1,3}){3}):(\d{1,5})',sys.argv[1])
if not m: sys.exit(1)
try: ip=ipaddress.IPv4Address(m[1])
except ValueError: sys.exit(1)
local=any(ip in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','100.64.0.0/10','169.254.0.0/16'))
sys.exit(0 if local and 1024<=int(m[2])<=65535 and int(m[2])!=5555 else 1)
PY
}
model_transport() {
  adb devices -l | awk '$2=="device" && $0 ~ /model:IV2201([[:space:]]|$)/ && ($1 ~ /_adb-tls-connect/ || ($1 ~ /^[0-9.]+:[0-9]+$/ && $1 !~ /:5555$/)) {print $1}'
}
active_unit() {
  for u in "$managed"; do
    if systemctl --user is-active --quiet "$u"; then printf '%s\n' "$u"; return 0; fi
  done
  return 1
}
for c in adb scrcpy systemctl systemd-run timeout python3; do command -v "$c" >/dev/null || fail "Falta la dependencia: $c."; done

case "$action" in
  start)
    if a=$(active_unit); then
      printf 'scrcpy ya está abierto (%s); no abrí otra ventana.\n' "$a"
      if [[ ${1:-} != --check ]]; then note 'scrcpy ya está abierto. Busca la ventana «OnePlus Nord CE 2 · scrcpy».'; fi
      exit 0
    fi
    if [[ ${1:-} == --check ]];then
      model_transport; exit
    fi
    transport=$(model_transport)
    [[ -n "$transport" ]] || fail 'No encuentro el OnePlus. Deja activa la depuración inalámbrica y, si aún no está vinculado, abre «Emparejar OnePlus».'
    [[ "$transport" != *$'\n'* ]] || fail 'Aparecen dos conexiones válidas. Deja solo una conexión inalámbrica y vuelve a probar.'
    systemd-run --user --collect --unit="$managed" "$(command -v scrcpy)" --serial="$transport" --no-audio --max-size=1280 --max-fps=60 --window-title="$title" || fail 'No se pudo iniciar scrcpy.'
    sleep 1
    systemctl --user is-active --quiet "$managed" || fail 'scrcpy se cerró al arrancar. Comprueba que el OnePlus siga conectado.'
    ;;
  stop)
    stopped=0
    for u in "$managed"; do
      if systemctl --user is-active --quiet "$u"; then
        systemctl --user stop "$u" || fail 'No se pudo cerrar la ventana de scrcpy.'
        stopped=1
      fi
    done
    if ((stopped)); then note 'scrcpy cerrado. El OnePlus sigue emparejado.'
    else note 'Ya estaba detenido. No cambié la vinculación.'
    fi
    ;;
  pair)
    if [[ ${1:-} == --check ]];then
      adb mdns services | awk '$2=="_adb-tls-pairing._tcp" {print $3}'; exit
    fi
    detected=''
    endpoint=$(input 'En el móvil abre Depuración inalámbrica → Emparejar con código. Copia aquí la IP y el puerto de ESE recuadro.' "$detected") || exit 0
    endpoint=${endpoint//[[:space:]]/}
    valid_endpoint "$endpoint" || fail 'Usa una dirección privada y el puerto del recuadro de emparejamiento, no el puerto 5555.'
    code=$(passcode) || exit 0
    [[ "$code" =~ ^[0-9]{6}$ ]] || fail 'El código debe tener seis cifras.'
    # El secreto pasa por stdin, nunca por la línea de comandos ni por un archivo.
    if result=$(printf '%s\n' "$code" | timeout 15 adb pair "$endpoint" 2>&1); then paired=1; else paired=0; fi
    unset code
    ((paired)) && [[ "$result" == *'Successfully paired'* ]] || fail 'No se completó el emparejamiento. Abre un recuadro nuevo en el móvil y repite con su IP, puerto y código.'
    if [[ -n $(model_transport) ]]; then note 'OnePlus emparejado. Abre «Iniciar scrcpy» para verlo.'
    else note 'Emparejamiento aceptado. Mantén activa la depuración inalámbrica y luego abre «Iniciar scrcpy».'
    fi
    ;;
  *) printf 'Uso: %s {start|stop|pair}\n' "${0##*/}" >&2; exit 64;;
esac
