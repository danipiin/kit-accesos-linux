#!/usr/bin/env python3
"""Generate and validate the user's offline Android libvirt definition."""
from pathlib import Path
import stat
import sys
import xml.etree.ElementTree as ET

NOMBRE = "Android-PC-Portable"
CMD = "root=/dev/ram0 ROOT=/dev/vda SRC=android DATA=/dev/vdb quiet nomodeset HWACCEL=0"

def put(node, tag, body=None, **attrs):
    child = ET.SubElement(node, tag, attrs)
    child.text = body
    return child

def image(state, name):
    return str(state / name)

def render(state, uuid, executable):
    root = ET.Element("domain", type="kvm")
    put(root, "name", NOMBRE)
    put(root, "uuid", uuid)
    put(root, "memory", "3072", unit="MiB")
    put(root, "vcpu", "2", placement="static")
    os_node = put(root, "os")
    put(os_node, "type", "hvm", arch="x86_64", machine="q35")
    put(os_node, "kernel", image(state, "kernel"))
    put(os_node, "initrd", image(state, "initrd.img"))
    put(os_node, "cmdline", CMD)
    features = put(root, "features")
    put(features, "acpi")
    put(features, "apic")
    put(root, "cpu", mode="host-passthrough")
    put(root, "clock", offset="utc")
    put(root, "on_poweroff", "destroy")
    put(root, "on_crash", "destroy")
    dev = put(root, "devices")
    put(dev, "emulator", executable)
    for name, fmt, target, ro in (
        ("sistema.ext4", "raw", "vda", True),
        ("datos.qcow2", "qcow2", "vdb", False),
    ):
        disk = put(dev, "disk", type="file", device="disk")
        put(disk, "driver", name="qemu", type=fmt)
        put(disk, "source", file=image(state, name))
        put(disk, "target", dev=target, bus="virtio")
        if ro:
            put(disk, "readonly")
    put(dev, "controller", type="usb", model="qemu-xhci", ports="8")
    put(dev, "input", type="tablet", bus="usb")
    gfx = put(dev, "graphics", type="vnc", autoport="yes", listen="127.0.0.1")
    put(gfx, "listen", type="address", address="127.0.0.1")
    put(put(dev, "video"), "model", type="vga", heads="1", primary="yes")
    ET.indent(root)
    return ET.tostring(root, encoding="unicode")

def require(check, why):
    if not check:
        raise ValueError(why)

def inspect(xml, state, uuid):
    root = ET.fromstring(xml)
    require(root.get("type") == "kvm" and root.findtext("name") == NOMBRE and root.findtext("uuid") == uuid, "identidad de VM inesperada")
    require(root.findtext("os/kernel") == image(state, "kernel") and root.findtext("os/initrd") == image(state, "initrd.img") and root.findtext("os/cmdline") == CMD, "arranque de VM inesperado")
    require(not any(el.tag.endswith("}commandline") for el in root), "se encontraron argumentos QEMU adicionales")
    for tag in ("interface", "hostdev", "filesystem", "redirdev", "channel", "shmem", "vsock"):
        require(root.find("devices/"+tag) is None, "dispositivo no permitido: "+tag)
    disks = {}
    for d in root.findall("devices/disk"):
        require(d.get("type") == "file" and d.get("device") == "disk", "hay un disco que no es un archivo virtual")
        require(not list(d.findall("backingStore/*")), "hay un disco enlazado a otro almacenamiento")
        target = d.find("target")
        driver = d.find("driver")
        src = d.find("source")
        require(target is not None and driver is not None and src is not None, "disco incompleto")
        require(target.get("bus") == "virtio" and target.get("dev") not in disks, "destino de disco inesperado")
        disks[target.get("dev")] = (driver.get("type"), src.get("file"), d.find("readonly") is not None)
    require(disks == {"vda":("raw",image(state,"sistema.ext4"),True),"vdb":("qcow2",image(state,"datos.qcow2"),False)}, "los discos no coinciden con la definición segura")
    for name in ("sistema.ext4", "datos.qcow2", "kernel", "initrd.img"):
        p = state / name
        require(not p.is_symlink() and stat.S_ISREG(p.stat().st_mode), "archivo de arranque inválido: "+name)
    displays = root.findall("devices/graphics")
    require(len(displays) == 1, "número inesperado de salidas de vídeo")
    g = displays[0]
    require(g.get("type")=="vnc" and g.get("listen")=="127.0.0.1", "el visor no está limitado al PC")
    require(all(el.get("type") == "address" and el.get("address")=="127.0.0.1" for el in g.findall("listen")), "dirección adicional no permitida")

if __name__ == "__main__":
    try:
        action, data, uuid, *rest = sys.argv[1:]
        if action == "generar" and len(rest)==1:
            print(render(Path(data), uuid, rest[0]))
        elif action == "verificar" and not rest:
            inspect(sys.stdin.read(), Path(data), uuid)
        else:
            raise ValueError("uso interno de domain.py")
    except (ValueError, OSError, ET.ParseError) as e:
        print(f"Android PC: {e}; no se arrancó la VM.", file=sys.stderr)
        sys.exit(1)
