#!/usr/bin/env python3
from pathlib import Path
import argparse, os, shutil, subprocess as sp, sys, tempfile
import kit
def shellquote(s):
    import shlex
    return shlex.quote(str(s))
def desktop_root():
    if shutil.which("xdg-user-dir"):
        p=sp.run(["xdg-user-dir","DESKTOP"],capture_output=True,text=True,check=False).stdout.strip()
        if p.startswith("/") and Path(p).resolve()!=kit.HOME.resolve():
            return Path(p)
    for name in ("Escritorio","Desktop"):
        d=kit.HOME/name
        if d.is_dir(): return d
    return kit.HOME/"Desktop"
def prepare():
    kit.DATA.mkdir(parents=True,exist_ok=True)
    persistent=kit.DATA/"kit-linux-portable"/"programa"
    if persistent.resolve()!=kit.BASE.resolve():
        if persistent.is_symlink(): kit.stop("El directorio de instalación no puede ser un enlace.")
        persistent.mkdir(mode=0o700,parents=True,exist_ok=True)
        for n in ("recursos","android-pc"):
            shutil.copytree(kit.BASE/n,persistent/n,dirs_exist_ok=True,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
        for n in ("kit.py","configurar_todo.py","Configurar todo.sh","Dependencias.sh","Instalar motores IA.sh","conexiones.example.ini","Empieza aquí.md","Inventario.md"):
            shutil.copy2(kit.BASE/n,persistent/n)
    out=desktop_root()/"Accesos y scripts · Portable"
    if out.is_symlink(): kit.stop("La carpeta de salida no puede ser un enlace.")
    out.mkdir(parents=True,exist_ok=True)
    for name in ("Empieza aquí.md","Inventario.md"):
        shutil.copy2(persistent/name,out/name)
    kit.CONFIG.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not kit.CFG.exists():
        with kit.CFG.open("x") as f: f.write((persistent/"conexiones.example.ini").read_text())
        kit.CFG.chmod(0o600)
    for key,(title,*_) in kit.APPS.items():
        d=out/title.replace("/","-")
        if d.is_symlink(): kit.stop("Una subcarpeta de salida es un enlace; no se tocará.")
        d.mkdir(exist_ok=True)
        for verb,label in kit.ACTIONS.items():
            f=d/(label+".desktop")
            command=[sys.executable,persistent/"kit.py",verb,key]
            # Keeps the terminal open for authorization prompts and diagnostics.
            script=d/(label+".sh")
            script.write_text("#!/usr/bin/env bash\n"+sh_join(command)+' "$@"\nrc=$?\nif [[ -t 0 ]]; then read -r -p "Pulsa Intro para cerrar…" || true; fi\nexit "$rc"\n')
            script.chmod(0o700)
            f.write_text(kit.desktop(label+" "+title,["/usr/bin/bash",script]))
            f.chmod(0o700)
        if key=="android":
            shutil.copy2(persistent/"android-pc"/"README.md",d/"Guía Android PC.md")
            a=d/"Borrar datos.desktop"
            a.write_text(kit.desktop("Borrar datos Android PC",["/usr/bin/bash",persistent/"android-pc"/"android-pc","borrar-datos"]))
            a.chmod(0o700)
    print("Accesos creados en:",out,flush=True)
    print("Configuración:",kit.CFG,flush=True)
    return persistent, out
def sh_join(xs): return " ".join(shellquote(x) for x in xs)
def main():
    a=argparse.ArgumentParser()
    a.add_argument("--solo-accesos",action="store_true",help="Solo instala accesos del usuario, sin red ni sudo")
    a.add_argument("--comprobar",action="store_true",help="No cambia nada")
    o=a.parse_args()
    if o.comprobar:
        for app in kit.APPS: kit.check(app)
        return
    p,_=prepare()
    if o.solo_accesos: return
    print("Ya están los accesos. La fase siguiente instala dependencias y aplicaciones oficiales. No restaura contraseñas, modelos antiguos, discos ni perfiles.")
    if not sys.stdin.isatty() or input("Escribe CONFIGURAR para continuar con los instaladores: ").strip()!="CONFIGURAR":
        print("Solo se instalaron los accesos locales.");return
    stages=[("Dependencias",["bash",p/"Dependencias.sh","--instalar"])]
    stages += [(kit.APPS[k][0],[sys.executable,p/"kit.py","instalar",k]) for k in ("vpn","hermes-local","epic","android")]
    stages.append(("Motores de IA en tu PC",["bash",p/"Instalar motores IA.sh"]))
    bad=[]
    for title,cmd in stages:
        print("\nPaso:",title,flush=True)
        if sp.run([str(x) for x in cmd]).returncode: bad.append(title)
    print("\nPasos omitidos o pendientes:",", ".join(bad) if bad else "ningún instalador falló")
    print("Faltan las vinculaciones de tus cuentas y, en este equipo nuevo, las rutas de archivos propios. Mira Inventario.md.")
if __name__=="__main__": main()
