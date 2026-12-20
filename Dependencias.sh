#!/usr/bin/env bash
set -euo pipefail
case "${1:-}" in
  "") action=list;;
  --instalar) action=install;;
  *) printf 'Uso: %s [--instalar]\n' "$0"; exit 2;;
esac
if command -v pacman >/dev/null; then
 cmd=(sudo pacman -S --needed bash python python-pyqt6 curl git openssh xdg-utils flatpak networkmanager qemu-desktop libvirt virt-manager virt-viewer libarchive e2fsprogs util-linux)
elif command -v apt-get >/dev/null; then
 cmd=(sudo apt-get install bash python3 python3-pyqt6 curl git openssh-client xdg-utils flatpak network-manager qemu-system-x86 qemu-utils libvirt-clients libvirt-daemon-system libvirt-daemon-driver-qemu virt-manager virt-viewer libarchive-tools e2fsprogs util-linux)
else
 echo 'Instala Python 3, PyQt6, OpenSSH, Flatpak, NetworkManager y QEMU/libvirt según las herramientas que quieras. No se hacen cambios automáticos en esta distribución.'
 exit 0
fi
printf '%q ' "${cmd[@]}"; echo
if [[ $action == install ]]; then
 echo 'Instalar toda la lista es opcional; puedes elegir solo los paquetes que necesitas.'
 read -r -p 'Escribe DEPENDENCIAS para aceptar: ' p
 [[ $p == DEPENDENCIAS ]] || exit 1
 "${cmd[@]}"
fi
