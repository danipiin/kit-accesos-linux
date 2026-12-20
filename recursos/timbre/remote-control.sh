#!/system/bin/sh
# Protocolo por stdin. Cada H caduca por sí misma a los 750 ms.
cd / || exit 1
v=/sys/class/timed_output/vibrator/enable
[ -w "$v" ] || { echo 'ERROR: no se puede controlar el vibrador' >&2; exit 1; }
case "$(id)" in *uid=0*) ;; *) echo 'ERROR: se necesita root' >&2; exit 1;; esac
lock=timbre_pc_$$
locked=0
keep_awake() {
    if [ -w /sys/power/wake_lock ] && [ -w /sys/power/wake_unlock ]; then
        # El plazo del kernel se expresa en ns; caduca aunque se corte SSH.
        if echo "$lock 5000000000" > /sys/power/wake_lock; then locked=1; fi
    fi
}
cleanup() {
    echo 0 > "$v"
    if [ "$locked" = 1 ]; then echo "$lock" > /sys/power/wake_unlock; fi
}
trap cleanup EXIT
trap 'exit 0' HUP INT TERM
keep_awake
echo 0 > "$v" || exit 1
printf 'READY %s\n' "$(getprop ro.product.model)"
while IFS= read -r command; do
    keep_awake
    case "$command" in
        H) echo 750 > "$v" || exit 1; printf 'ACK H\n';;
        S) echo 0 > "$v" || exit 1; printf 'ACK S\n';;
        P) printf 'ACK P\n';;
        Q) break;;
        *) echo 0 > "$v"; printf 'ERROR comando desconocido\n';;
    esac
done
