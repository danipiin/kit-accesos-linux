# Android PC portátil para Linux

Bliss OS 16.9.7 FOSS en una máquina virtual KVM, con almacenamiento persistente.
No incluye Bluetooth Atlas, ningún APK ni los datos del otro PC. No usa discos,
particiones ni USB físicos. No añade tarjeta de red al invitado. El visor solo
acepta conexiones locales. Esta compilación archivada de 2024 no está pensada
para navegar, iniciar sesión con cuentas personales ni usar servicios sensibles.

## Primer uso en un PC limpio

1. Necesitas Linux x86_64 con virtualización activada, permisos en `/dev/kvm`,
   unos 8 GB libres para preparar la máquina (más según los datos que guardes)
   y una sesión gráfica si quieres ver Android. No ejecutes los scripts con sudo.
2. Instala las dependencias con el gestor de tu distribución. En Debian/Ubuntu,
   los paquetes habituales son: `qemu-system-x86 qemu-utils libvirt-clients
   libvirt-daemon-system libvirt-daemon-driver-qemu virt-viewer libarchive-tools
   e2fsprogs curl util-linux python3`. En Arch/CachyOS: `qemu-desktop libvirt
   virt-viewer libarchive e2fsprogs curl util-linux python`. En algunas
   distribuciones el administrador deberá habilitar el servicio de virtualización
   de usuario o dar acceso a KVM antes de iniciar sesión otra vez. Los scripts
   no modifican grupos, servicios del sistema ni configuración de seguridad.
3. En una terminal abierta en esta carpeta, ejecuta una de estas opciones:

   ```bash
   ./01-instalar.sh --descargar
   ./01-instalar.sh --iso "/ruta/a/Bliss-v16.9.7-x86_64-OFFICIAL-foss-20241011.iso"
   ```

   Solo se acepta la ISO que coincide con la suma oficial incluida. La descarga
   y la preparación pueden tardar; no es necesario tener Internet si ya tienes
   esa ISO y las dependencias. Se conservan una copia verificada de la ISO y
   dos discos virtuales en `${XDG_DATA_HOME:-~/.local/share}/android-pc-portable`.
   El disco de datos tiene capacidad de 16 GiB y crece según se use.

## Uso normal

- `./02-iniciar.sh`: abre Android en virt-viewer o virt-manager.
- `./03-detener.sh`: solicita apagado normal. Si no responde, apaga desde el
  menú de Android; el script no fuerza el apagado.
- `./04-desinstalar.sh`: quita el registro de libvirt; guarda todos los discos.
  Reinstala con `./01-instalar.sh` para recuperar el mismo Android.
- `./05-borrar-datos.sh`: opcional, solo tras desinstalar. Requiere escribir
  `BORRAR DATOS` y manda únicamente el disco personal a la Papelera mediante
  `gio`. Si no hay Papelera disponible, para sin borrarlo permanentemente.
- `./android-pc estado` y `./android-pc verificar-iso RUTA`: comprobaciones.

## Origen del sistema invitado

[Archivo oficial BlissOS-x86 de Bliss OS 16 FOSS](https://sourceforge.net/projects/blissos-x86/files/Official/BlissOS16/FOSS/Generic/).
ISO exacta: `Bliss-v16.9.7-x86_64-OFFICIAL-foss-20241011.iso`.
SHA-256: `735cb962ec6bd92b62eb82a812831a38d79a0dfdf12b7973d2d0f7ab001ba68e`.
