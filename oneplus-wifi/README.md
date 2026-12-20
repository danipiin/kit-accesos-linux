# OnePlus mediante scrcpy por Wi‑Fi

Requisitos: `adb`, `scrcpy`, Bash, systemd de usuario y preferiblemente `kdialog`. Usar una red de confianza.

- `./emparejar-oneplus.sh`: abre **Depuración inalámbrica → Emparejar con código** en el móvil e introduce la IP:puerto de ese recuadro y sus seis cifras. Se usa el emparejamiento inalámbrico de Android, no el puerto heredado 5555.
- `./iniciar-scrcpy.sh`: detecta un OnePlus IV2201 ya autorizado y abre la ventana sin audio. Para otro modelo, cambia el identificador de modelo en el script tras comprobarlo con `adb devices -l`.
- `./detener-scrcpy.sh`: cierra únicamente la instancia iniciada por este script; conserva la vinculación.
