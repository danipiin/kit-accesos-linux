# Configurar el PC Linux nuevo

1. Descomprime este paquete en una carpeta tuya.
2. En esa carpeta ejecuta `bash "Configurar todo.sh"`, sin sudo. Deja **Accesos y scripts · Portable** en el Escritorio y ofrece instalar dependencias y aplicaciones. Solo los gestores de paquetes pueden pedir sudo.
3. Entra en Tailscale con tu cuenta habitual y en Heroic con tu cuenta de Epic. El acceso a Hermes Cloud, Cockpit y Consulta Nexo apunta a la VM que ya tienes; no crea otra máquina ni cambia la facturación.
4. Si necesitas ajustar un destino, abre `~/.config/kit-linux/conexiones.ini`. No pongas contraseñas ni claves privadas en este archivo.
5. Cada herramienta tiene **Instalar**, **Iniciar**, **Detener** y **Desinstalar**. Varias son accesos web: detener cierra, cuando es posible, su ventana o túnel local, nunca el servidor remoto.

### Comprobación sin instalar nada

```bash
bash "Configurar todo.sh" --comprobar
bash "Configurar todo.sh" --solo-accesos
```

La primera orden no cambia nada; la segunda solo crea los accesos del usuario, sin red ni sudo. Para instalar paquetes por separado, usa `Dependencias.sh --instalar`. Está preparado para CachyOS/Arch y Debian/Ubuntu; en otras distribuciones instala las dependencias con su gestor. Android PC requiere x86-64 y KVM.

### Límites de la copia

No es un clon del sistema. No incluye contraseñas, sesiones, claves privadas, modelos, juegos, discos, datos de vuelo, capturas, perfiles de navegador ni paquetes de Bluetooth Atlas. Los programas que ya estaban instalados no se desinstalan por sorpresa. Los instaladores descargan desde fuentes oficiales con autorización interactiva. No cambian el gestor de arranque, particiones ni permisos de administrador.

El nuevo PC tendrá otro identificador de Tailscale. El acceso SSH con contraseña está limitado a tus dispositivos antiguos: autoriza el nuevo equipo o registra una clave nueva en el servidor. Se incluye solo la **clave pública** conocida del servidor para validarlo. No desactives la verificación SSH.
