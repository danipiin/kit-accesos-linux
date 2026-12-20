# Qué se ha trasladado

| En la carpeta original | Qué hace en el PC nuevo | Qué queda por vincular |
|---|---|---|
| Android PC: instalar, iniciar, detener, desinstalar y borrar datos | Crea una VM offline con disco nuevo; prepara Bliss OS desde una ISO verificada. Conserva el disco al retirar la VM | KVM y dependencias; los USB se eligen manualmente. No incluye Bluetooth Atlas |
| VPN Tailscale, activar por Google Cloud y volver a conexión normal | Reinstala el cliente si falta y permite activar la salida con reversión automática | Vincular el nuevo PC a la misma cuenta. No desinstala clientes preexistentes |
| Consulta Nexo, web de prueba | Acceso al HTTPS existente | Nada, si la web está arriba |
| Consulta Nexo, SSH y demo privada | SSH y túnel local, sin apagar la VM remota al cerrar | Registrar credencial para el PC nuevo; el usuario del túnel debe tener permiso de reenvío |
| Google Cloud, panel privado | Abre Cockpit por HTTPS privado | Tailscale y el usuario/contraseña que ya usas. No instala otro Cockpit |
| Hermes con DeepSeek, interfaz oficial, escritorio, navegador y terminal | Agrupa duplicados en **Hermes Cloud**, **Hermes Agent · Local** y **Hermes Agent · Navegador local**. Cloud sigue usando su configuración existente | Inicia sesión en Cloud; para el Hermes local configura el proveedor en Hermes. No importa sesiones ni claves |
| Hermes Cloud, acceso móvil | La guía apunta a la misma interfaz privada y al inicio de sesión | No se copia el archivo que mostraba la contraseña |
| OpenClaw Cloud, panel | Abre su túnel privado con la instancia existente | Seleccionar una identidad SSH autorizada para reenviar puertos y emparejar el navegador según OpenClaw |
| Unsloth Studio y Conectar API | Recrea únicamente los túneles históricos con puertos ajustables | Úsalos solo si vuelves a activar el servicio. No se incluyen modelos ni claves |
| IA en tu PC | Panel adaptado, perfiles y servicios de usuario separados; instalador de Ollama y OpenCode | Instala motores oficiales y descarga un modelo local. Si quieres API, configúrala dentro del panel |
| Centro WiFi | Diagnóstico de solo lectura de NetworkManager | No restaura capturas, modo monitor, interfaces antiguas ni reglas del router |
| Epic Games | Instala Heroic desde Flathub para este usuario | Inicia sesión en Epic; instala los juegos que necesites |
| Mapa de vuelos Phantom | Abre un mapa HTML que indiques, sin importar ni extraer vuelos | Introduce `mapa_html` si retomas el proyecto. El dron sigue en pausa |
| Timbre Android | Instala el acceso y lleva su interfaz, sin la credencial antigua | Crea `~/.config/kit-linux/timbre/config.json` siguiendo `recursos/timbre/config.example.json`. El teléfono debe permitir SSH con una cuenta que pueda activar su vibrador. Las claves quedan en ~/.ssh; no se reactivan algoritmos antiguos |
| Windows 11, VM | Abre y para una VM de archivos virtuales especificada | Crea o importa Windows en libvirt y pon su nombre en `windows_vm`. No admite discos físicos ni passthrough automático |
| Windows 11, reiniciar en Windows | Instrucción para elegir Windows en UEFI | El identificador de arranque dependía del hardware anterior; no se ejecuta en el PC nuevo |

## Fuentes de los instaladores

- [Tailscale para Linux](https://tailscale.com/docs/install/linux)
- [Hermes Agent](https://hermes-agent.nousresearch.com/)
- [Heroic para Linux](https://github.com/Heroic-Games-Launcher/HeroicGamesLauncher/wiki/Linux-Quick-Start-Guide)
- [Ollama para Linux](https://docs.ollama.com/linux) y [OpenCode](https://opencode.ai/docs)
- [Archivo Bliss OS](https://blissos.org/download.html), usado aislado y sin red.
