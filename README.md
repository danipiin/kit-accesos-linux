# Kit de accesos para Linux

Colección de plantillas y scripts organizados por tarea. Preparado principalmente para un escritorio Linux con Bash, Python y systemd de usuario; las dependencias se detectan en CachyOS/Arch y Debian/Ubuntu. **No es una copia de un PC** y no incluye sesiones, contraseñas, claves, direcciones privadas, discos virtuales, APK ni mapas personales.

## Instalar

```bash
bash "Configurar todo.sh" --comprobar
bash "Configurar todo.sh" --solo-accesos
```

La primera orden comprueba; la segunda crea accesos del usuario sin sudo ni red. `bash "Configurar todo.sh"`, sin argumentos, ofrece instalar dependencias y aplicaciones. Cada instalador informa sus cambios. Edita una copia privada de `conexiones.example.ini` para tus propios servicios; no la publiques. Para SSH, verifica la huella del servidor por un canal de confianza y regístrala en `~/.ssh/known_hosts`; el kit no deshabilita esa comprobación.

## Qué incluye

| Carpeta o acceso original | Qué reproduce esta edición pública |
|---|---|
| Android PC | Bliss OS en QEMU/libvirt; instalar, iniciar, detener y desinstalar. Borrar datos es una operación separada y confirmada que mueve el disco virtual a la Papelera. No toca discos físicos. |
| Tailscale | Cliente y nodo de salida configurable con una vuelta automática a la conexión normal si no se confirma. |
| Consulta Nexo, Cockpit, Hermes, OpenClaw y Unsloth | Plantillas web y de túneles para instancias propias ya desplegadas. No desplegan los servidores ni incorporan cuentas o claves. |
| IA local | Panel y perfiles locales, más instaladores para motores compatibles. |
| Centro WiFi y Heroic | Diagnóstico de solo lectura y acceso para gestionar Heroic. No hay modo monitor ni captura de terceros. |
| Mapa de vuelos | Visor de un HTML que proporciones. No incluye coordenadas, mapas personales ni rutina de extracción del dron. |
| Timbre Android | Interfaz y protocolo local configurables; requiere un dispositivo propio, credenciales nuevas y verificación de SSH. |
| Windows en VM y arranque | VM de disco virtual; para arrancar Windows físico, guía manual. No incluye comandos que cambien UEFI o reinicien el equipo. |
| OnePlus por Wi‑Fi | Tres scripts de scrcpy en `oneplus-wifi/`. El código se escribe en el PC sin guardarlo ni pasarlo como argumento. |
| Control visual IA | Publicado por separado como proyecto MCP; no se mezcla con la configuración de los accesos. |

Los accesos duplicados o ligados a un equipo se reemplazan por plantillas, no se suben los originales. Tampoco se incluye una copia de las credenciales de los paneles. Bluetooth Atlas, volcados DJI y otros proyectos fuera de esta colección no se publican desde aquí.

## Comprobar y retirar

Ejecuta `bash -n` en los scripts y prueba primero `--solo-accesos` en un perfil temporal. Los scripts de parada solo detienen su aplicación o túnel local; no apagan servidores remotos. Usa la opción **Desinstalar** de cada acceso. Antes de borrar datos, lee el aviso y confirma el archivo virtual exacto.

- [ADB inalámbrico](https://developer.android.com/tools/adb#wireless)
- [scrcpy oficial](https://github.com/Genymobile/scrcpy)
- [Tailscale para Linux](https://tailscale.com/docs/install/linux)
