#!/usr/bin/env python3
"""Kit personal de accesos. Acciones locales, sin secretos ni borrado de datos."""
import argparse, configparser, os, re, shlex, shutil, subprocess as sp, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parent
HOME = Path.home()
DATA = Path(os.environ.get("XDG_DATA_HOME",str(HOME/".local/share")))
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME",str(HOME/".config")))/"kit-linux"
CFG = CONFIG/"conexiones.ini"
NAME = "kit-linux-portable"
APPS = {
"android": ("Android PC","vm",()),
"nexo-web": ("Consulta Nexo · Web de prueba","web",("nexo_web",)),
"nexo-demo": ("Consulta Nexo · Demo privada","tunnel",("nexo_demo_port","nexo_demo_remoto")),
"nexo-ssh": ("Consulta Nexo · SSH","ssh",()),
"cockpit": ("Google Cloud · Panel privado","web",("cockpit_url",)),
"hermes-cloud": ("Hermes Cloud · Interfaz","web",("hermes_cloud_url",)),
"hermes-local": ("Hermes Agent · Local","hermes",()),
"hermes-web-local": ("Hermes Agent · Navegador local","hermes-web",("hermes_local_url",)),
"openclaw-cloud": ("OpenClaw Cloud · Panel","tunnel",("openclaw_port","openclaw_remoto")),
"unsloth-studio": ("Unsloth Studio · Nube","tunnel",("unsloth_studio_port","unsloth_studio_remoto")),
"unsloth-api": ("Unsloth · Túnel API antiguo","tunnel",("unsloth_api_port","unsloth_api_remoto")),
"ia-local": ("IA en tu PC","python",("ia-local","panel.py")),
"wifi": ("Centro WiFi · Diagnóstico propio","wifi",()),
"epic": ("Epic Games · Heroic","flatpak",()),
"phantom": ("Mapa de vuelos · Vista local","map",("mapa_html",)),
"timbre": ("Timbre Android","python",("timbre","timbre.py")),
"vpn": ("VPN Tailscale · Google Cloud","vpn",()),
"windows-vm": ("Windows 11 · Máquina virtual","winvm",("windows_vm",)),
"windows-native": ("Windows 11 · Arranque nativo","manual",()),
}
ACTIONS={"instalar":"Instalar","desinstalar":"Desinstalar","iniciar":"Iniciar","detener":"Detener"}
def stop(s): raise SystemExit(s)
def run(*args,check=True,**kw):
    return sp.run([str(x) for x in args],check=check,**kw)
def need(name): return shutil.which(name) or stop("Falta "+name+". Consulta Empieza aquí.md.")
def cfg():
    c=configparser.ConfigParser(interpolation=None)
    c.read([BASE/"conexiones.example.ini",CFG],encoding="utf-8")
    return c["ajustes"]
def setting(k):
    val=cfg().get(k,"").strip()
    if not val: stop("Configura "+k+" en "+str(CFG))
    return val
def port(k):
    n=setting(k)
    if not n.isdecimal() or not 1<=int(n)<=65535: stop("Puerto inválido en "+k)
    return int(n)
def short_name(k):
    v=setting(k)
    if not re.fullmatch(r"[a-zA-Z0-9._-]+",v) or v.startswith("-"): stop("Nombre de configuración no válido: "+k)
    return v
def weburl(s):
    u=urlparse(s)
    if u.scheme not in ("https","http") or not u.hostname or u.username or u.password: stop("Usa una URL HTTP(S) sin credenciales.")
    if u.scheme=="http" and u.hostname not in ("127.0.0.1","localhost","::1"): stop("Para direcciones remotas usa HTTPS.")
    return s
def homepath(k):
    return Path(os.path.expanduser(setting(k))).resolve()
def marker(app): return CONFIG/("instalado-"+app)
def unit(app): return "kit-linux-"+app+".service"
def uid_env():
    return ["--setenv="+k+"="+os.environ[k] for k in ("DISPLAY","WAYLAND_DISPLAY","XDG_RUNTIME_DIR","DBUS_SESSION_BUS_ADDRESS") if k in os.environ]
def managed(app,args):
    need("systemd-run"); need("systemctl")
    if run("systemctl","--user","is-active","--quiet",unit(app),check=False).returncode==0:
        print("Ya está abierto:",APPS[app][0]); return
    run("systemd-run","--user","--collect","--unit="+unit(app),*uid_env(),*args)
def managed_stop(app):
    if shutil.which("systemctl"):
        run("systemctl","--user","stop",unit(app),check=False)
def browser(app,url):
    url=weburl(url) if not url.startswith("file://") else url
    b=next((x for x in ("brave","brave-browser","chromium","google-chrome","firefox") if shutil.which(x)),None)
    if not b:
        print("Abrir en navegador predeterminado; ciérralo manualmente al terminar.")
        run(need("xdg-open"),url); return
    d=DATA/NAME/"perfiles"/app
    d.mkdir(mode=0o700,parents=True,exist_ok=True)
    if b=="firefox": args=[b,"--no-remote","--profile",d,url]
    else: args=[b,"--user-data-dir="+str(d),"--app="+url]
    managed(app,args)
def authssh():
    return [need("ssh"),"-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=8",
            "-o","UserKnownHostsFile=\""+str(HOME/".ssh/known_hosts")+"\"",
            "-p",str(port("ssh_puerto"))]
def sshtarget(): return short_name("ssh_usuario")+"@"+short_name("ssh_host")
def tunnel(app,params):
    local,remote=map(port,params)
    d=Path(os.environ.get("XDG_RUNTIME_DIR","/tmp"))/("kit-linux-ssh-"+str(os.getuid()))
    if d.is_symlink(): stop("Directorio de conexiones no válido.")
    d.mkdir(mode=0o700,parents=True,exist_ok=True)
    if d.stat().st_uid!=os.getuid() or d.stat().st_mode&0o077: stop("El directorio de conexiones no es privado.")
    sock=str(d/app)
    mod=authssh()+["-S",sock]
    target=sshtarget()
    if run(*mod,"-O","check",target,check=False,stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode:
        run(*mod,"-fNT","-M","-o","ControlPersist=15m","-o","ExitOnForwardFailure=yes",
            "-L",f"127.0.0.1:{local}:127.0.0.1:{remote}",target)
    if app=="unsloth-api":
        print(f"API histórica: http://127.0.0.1:{local}/v1. No se instaló un modelo ni se guardó una API key.")
    else:
        if app=="openclaw-cloud":
            print("Panel de OpenClaw: completa el emparejamiento local. No se copia ni se genera una clave de administración.")
        browser(app,f"http://127.0.0.1:{local}/")
def tunnel_stop(app):
    d=Path(os.environ.get("XDG_RUNTIME_DIR","/tmp"))/("kit-linux-ssh-"+str(os.getuid()))
    if (d/app).exists():
        # The control socket is local. No password or network login is needed to close it.
        run(need("ssh"),"-S",d/app,"-O","exit","localhost",check=False)
def confirm(word,what):
    print(what)
    if not sys.stdin.isatty() or input("Escribe "+word+" para seguir: ").strip()!=word: stop("Cancelado; no se cambió nada.")
def vpn_start():
    binary=need("tailscale"); need("sudo"); need("systemd-run")
    addr=setting("tailscale_salida")
    import ipaddress
    ipaddress.ip_address(addr)
    confirm("ACTIVAR","Cambiará la ruta de Internet de este PC. Habrá una vuelta automática en 90 segundos.")
    run("sudo","-v")
    timer="kit-linux-vpn-rollback-"+str(time.time_ns())
    run("sudo","systemd-run","--unit="+timer,"--on-active=90s",binary,"set","--exit-node=")
    try:
        run("sudo",binary,"set","--exit-node="+addr,"--exit-node-allow-lan-access=true")
        print("Prueba una web y ChatGPT. Solo escribe MANTENER si conservas la conexión.")
        import select
        if select.select([sys.stdin],[],[],50)[0] and sys.stdin.readline().strip()=="MANTENER":
            run("sudo","systemctl","stop",timer+".timer")
            print("Salida por Google Cloud mantenida.")
            return
    except Exception:
        run("sudo",binary,"set","--exit-node=",check=False)
        raise
    run("sudo",binary,"set","--exit-node=")
    print("Vuelta a la conexión normal; la red privada de Tailscale sigue encendida.")
def winvm(action):
    v=[need("virsh"),"-c","qemu:///session"]
    n=short_name("windows_vm")
    result=run(*v,"dumpxml",n,capture_output=True,text=True)
    dom=ET.fromstring(result.stdout)
    ds=dom.findall("./devices/disk")
    if dom.findall("./devices/hostdev"): stop("La VM Windows tiene dispositivos físicos asignados; no se toca.")
    for d in ds:
        if d.get("type")!="file" or d.find("source") is None: stop("Disco no portable; no se inicia ni se apaga desde este kit.")
        f=Path(d.find("source").get("file","")).resolve()
        if not f.is_file(): stop("La VM no tiene un disco virtual regular.")
    state=run(*v,"domstate",n,capture_output=True,text=True,env={**os.environ,"LC_ALL":"C"}).stdout.strip()
    if action=="iniciar":
        if state=="shut off": run(*v,"start",n)
        run(need("virt-manager"),"--connect","qemu:///session","--show-domain-console",n)
    elif state!="shut off":
        run(*v,"shutdown",n)
        print("Solicitado apagado normal; no se fuerza.")
def req(app):
    typ=APPS[app][1]
    return {"vm":("virsh","qemu-img","virt-manager","xorriso","mke2fs"),
            "web":("xdg-open",),"tunnel":("ssh","xdg-open"),"ssh":("ssh",),"hermes":("hermes",),"hermes-web":("hermes","xdg-open"),
            "python":("python3","systemd-run"),"wifi":("nmcli","xdg-open"),"flatpak":("flatpak",),
            "map":("xdg-open",),"vpn":("tailscale","sudo"),"winvm":("virsh","virt-manager"),"manual":()}.get(typ,())
def check(app):
    miss=[x for x in req(app) if not shutil.which(x)]
    print(APPS[app][0]+": "+("faltan "+", ".join(miss) if miss else "herramientas básicas presentes"))
def desktop(name,command,terminal=True):
    # Exec desktop syntax: quote paths, escape dollars/backticks/backslash, and double literal percent.
    def dq(s):
        return '"'+str(s).replace("\\","\\\\").replace('"','\\"').replace("`","\\`").replace("$","\\$").replace("%","%%")+'"'
    exe=" ".join(dq(x) for x in command)
    return f"[Desktop Entry]\nType=Application\nName={name}\nExec={exe}\nTerminal={'true' if terminal else 'false'}\nIcon=applications-system\nCategories=Utility;\n"
def desktop_target(app):
    return DATA/"applications"/("kit-linux-"+app+".desktop")
def install_launcher(app):
    dest=desktop_target(app); dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(desktop(APPS[app][0],[sys.executable,BASE/"kit.py","iniciar",app]))
    CONFIG.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not CFG.exists():
        shutil.copyfile(BASE/"conexiones.example.ini",CFG); CFG.chmod(0o600)
    marker(app).touch()
def uninstall_launcher(app):
    t=desktop_target(app)
    if t.is_file() and not t.is_symlink() and "kit.py" in t.read_text(): t.unlink()
    marker(app).unlink(missing_ok=True)
    print("Retirado el acceso local. No se borraron datos ni se detuvo un servidor remoto.")
def installer(app):
    typ=APPS[app][1]
    if typ=="vm":
        confirm("INSTALAR","Prepara una VM Android aislada; descargará la ISO verificada si no está guardada.")
        run("bash",BASE/"android-pc"/"android-pc","instalar","--descargar")
    elif typ=="flatpak":
        need("flatpak")
        if run("flatpak","info","com.heroicgameslauncher.hgl",check=False,stdout=sp.DEVNULL,stderr=sp.DEVNULL).returncode:
            confirm("INSTALAR","Se instalará Heroic desde Flathub para este usuario.")
            run("flatpak","remote-add","--user","--if-not-exists","flathub","https://flathub.org/repo/flathub.flatpakrepo")
            run("flatpak","install","--user","flathub","com.heroicgameslauncher.hgl")
            CONFIG.mkdir(mode=0o700,parents=True,exist_ok=True)
            (CONFIG/"heroic-instalado-por-kit").touch()
    elif typ=="hermes":
        if not shutil.which("hermes") and not (HOME/".local/bin/hermes").is_file():
            confirm("INSTALAR","Descarga y ejecuta el instalador oficial de Hermes como usuario, no como root.")
            with tempfile.TemporaryDirectory() as td:
                p=Path(td)/"install.sh"
                run(need("curl"),"--proto","=https","-fsSL","https://hermes-agent.nousresearch.com/install.sh","-o",p)
                run("bash","-n",p)
                run("bash",p)
            CONFIG.mkdir(mode=0o700,parents=True,exist_ok=True)
            (CONFIG/"hermes-instalado-por-kit").touch()
    elif typ=="vpn" and not shutil.which("tailscale"):
        confirm("INSTALAR","Instala Tailscale desde su fuente oficial. Linux puede pedir sudo; la cuenta se vincula después.")
        if shutil.which("pacman"):
            run(need("sudo"),"pacman","-S","--needed","tailscale")
            run(need("sudo"),"systemctl","enable","--now","tailscaled")
        else:
            with tempfile.TemporaryDirectory() as td:
                p=Path(td)/"install.sh"
                run(need("curl"),"--proto","=https","-fsSL","https://tailscale.com/install.sh","-o",p)
                run("sh","-n",p); run("sh",p)
        CONFIG.mkdir(mode=0o700,parents=True,exist_ok=True)
        (CONFIG/"tailscale-instalado-por-kit").touch()
        print("Vincula el PC con `sudo tailscale up` y la misma cuenta. No se activa la salida hasta pulsar Iniciar.")
    install_launcher(app); check(app)
def local_apps(app,args,action):
    if app=="ia-local":
        root=BASE/"recursos"/"ia-local"
        if action=="detener":
            run(sys.executable,root/"backend.py","stop","todo",check=False)
            managed_stop(app); return
        need("opencode"); need("ollama")
        run(sys.executable,root/"backend.py","install")
        managed(app,[sys.executable,root/"panel.py"]); return
    if action=="detener": managed_stop(app); return
    runtime=CONFIG/"timbre"
    if not (runtime/"config.json").is_file(): stop("Configura Timbre Android con una instalación propia y una clave nueva verificada. No se exportó su acceso antiguo.")
    managed(app,[sys.executable,BASE/"recursos"/args[0]/args[1]])
def start_stop(app,action):
    _,typ,args=APPS[app]
    if typ=="vm":
        run("bash",BASE/"android-pc"/"android-pc",action); return
    if typ=="tunnel":
        if action=="iniciar": tunnel(app,args)
        else: managed_stop(app); tunnel_stop(app)
    elif typ=="web":
        if action=="iniciar": browser(app,setting(args[0]))
        else: managed_stop(app)
    elif typ=="ssh":
        if action=="iniciar":
            print("Si es un PC nuevo, vincula Tailscale, autoriza ese dispositivo y verifica la identidad SSH antes de conectar.")
            run(*authssh(),sshtarget())
        else: print("Escribe exit en la terminal SSH para cerrarla; no se detiene la VM.")
    elif typ in ("hermes","hermes-web"):
        if action=="detener":
            managed_stop(app+"-ventana")
            managed_stop(app)
            print("No se detiene un gateway de Hermes que ya existía.")
        elif typ=="hermes":
            binary=shutil.which("hermes") or HOME/".local/bin/hermes"
            if not Path(binary).exists(): stop("Primero usa Instalar Hermes Agent.")
            run(binary,cwd=HOME)
        else:
            binary=shutil.which("hermes") or HOME/".local/bin/hermes"
            if not Path(binary).exists(): stop("Primero usa Instalar Hermes Agent.")
            url=weburl(setting(args[0]))
            u=urlparse(url)
            if u.hostname not in ("127.0.0.1","localhost") or not u.port: stop("El dashboard local debe usar localhost y un puerto.")
            managed(app,[str(binary),"dashboard","--host","127.0.0.1","--port",str(u.port),"--no-open"])
            browser(app+"-ventana",url)
    elif typ=="python": local_apps(app,args,action)
    elif typ=="wifi":
        if action=="iniciar":
            run(need("nmcli"),"-t","-f","DEVICE,TYPE,STATE","device","status")
            run("nmcli","-f","IN-USE,CHAN,RATE,SIGNAL,SECURITY","device","wifi","list","--rescan","no")
            print("Solo se lee el estado que ya conoce NetworkManager; no se capturan paquetes ni se cambia la red.")
        else: print("El diagnóstico termina al devolver el informe; no queda un servicio.")
    elif typ=="flatpak":
        if action=="iniciar": managed(app,[need("flatpak"),"run","com.heroicgameslauncher.hgl"])
        else: managed_stop(app)
    elif typ=="map":
        if action=="iniciar":
            p=homepath(args[0])
            if not p.is_file() or p.suffix.lower() not in (".html",".htm"): stop("Configura la ruta a un mapa HTML local existente.")
            browser(app,p.as_uri())
        else: managed_stop(app)
    elif typ=="vpn":
        if action=="iniciar": vpn_start()
        else: run(need("sudo"),need("tailscale"),"set","--exit-node=")
    elif typ=="winvm": winvm(action)
    else:
        print("Elige Windows en el menú UEFI del nuevo PC. No se reutiliza el reinicio automático ni se escriben discos o entradas UEFI.")
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("accion",choices=["lista","comprobar",*ACTIONS])
    a.add_argument("programa",nargs="?",choices=APPS)
    args=a.parse_args()
    if args.accion=="lista":
        for key,(title,*_) in APPS.items(): print(key+"  "+title)
        return
    if args.accion=="comprobar":
        for app in [args.programa] if args.programa else APPS: check(app)
        return
    app=args.programa or stop("Indica un programa; usa `lista` para verlos.")
    if args.accion=="instalar": installer(app)
    elif args.accion=="desinstalar":
        typ=APPS[app][1]
        if typ=="vm": run("bash",BASE/"android-pc"/"android-pc","desinstalar")
        elif typ=="flatpak" and (CONFIG/"heroic-instalado-por-kit").is_file():
            confirm("RETIRAR","Quita solo Heroic instalado por el kit. No elimina datos ni juegos.")
            run("flatpak","uninstall","--user","com.heroicgameslauncher.hgl")
            (CONFIG/"heroic-instalado-por-kit").unlink()
        elif typ=="hermes" and (CONFIG/"hermes-instalado-por-kit").is_file():
            confirm("RETIRAR","Abre el desinstalador oficial de Hermes. Elige conservar datos y no elijas borrado completo.")
            binary=shutil.which("hermes") or HOME/".local/bin/hermes"
            if Path(binary).is_file(): run(binary,"uninstall")
            if not Path(binary).is_file(): (CONFIG/"hermes-instalado-por-kit").unlink()
        elif typ=="vpn" and (CONFIG/"tailscale-instalado-por-kit").is_file():
            confirm("RETIRAR","Este PC dejará de pertenecer a la red privada hasta reinstalar Tailscale. No se toca el servidor.")
            if shutil.which("pacman"): run(need("sudo"),"pacman","-R","tailscale")
            elif shutil.which("apt-get"): run(need("sudo"),"apt-get","remove","tailscale")
            else: stop("Usa el gestor de paquetes de tu sistema para desinstalar Tailscale conservando la configuración.")
            (CONFIG/"tailscale-instalado-por-kit").unlink()
        elif app=="ia-local": local_apps(app,APPS[app][2],"detener")
        uninstall_launcher(app)
    else: start_stop(app,args.accion)
if __name__=="__main__":
    try: main()
    except (OSError,ValueError,sp.CalledProcessError) as e:
        print("No se completó el paso:",e,file=sys.stderr); sys.exit(1)
