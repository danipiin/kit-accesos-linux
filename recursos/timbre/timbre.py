#!/usr/bin/env python3
"""Timbre por SSH: mantener ENTER/ESPACIO, soltar para detener."""
from __future__ import annotations

import ipaddress
import json
import os
from pathlib import Path
import sys
import time

from PyQt6.QtCore import QEvent, QLockFile, QObject, QProcess, QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QApplication, QHBoxLayout, QInputDialog, QLabel, QMainWindow,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

ASSETS = Path(__file__).resolve().parent
BASE = Path.home() / '.config/kit-linux/timbre'
KEYS = {Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space}


def load_config() -> dict:
    try:
        config = json.loads((BASE / 'config.json').read_text())
        ipaddress.ip_address(config['host'])
        return config
    except (OSError, ValueError, KeyError):
        raise SystemExit('Configura primero el host del teléfono en ~/.config/kit-linux/timbre/config.json.')


def ssh_arguments(config: dict, remote_command: str) -> list[str]:
    host = str(ipaddress.ip_address(config["host"]))
    import re
    user = config.get("user", "")
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", user) or user.startswith("-"):
        raise ValueError("Configura el usuario SSH del teléfono.")
    port = int(config.get("port", 22))
    if not 1 <= port <= 65535:
        raise ValueError("Puerto SSH no válido.")
    return ["-T", "-p", str(port), "-o", "BatchMode=yes", "-o",
            "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=10",
            "-o", "ServerAliveInterval=15", user+"@"+host, remote_command]


class RemoteController(QObject):
    state_changed = pyqtSignal(str, str)
    ready_changed = pyqtSignal(bool)
    acknowledgement = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self._read_output)
        self.process.readyReadStandardError.connect(self._read_error)
        self.process.finished.connect(self._finished)
        self.process.errorOccurred.connect(self._process_error)
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self._tick)
        self.ready = False
        self.held = False
        self.closing = False
        self.buffer = b''
        self.errors = ''
        self.last_ack = self.last_send = self.started_at = 0.0

    def connect_to(self, config: dict):
        self.shutdown()
        self.closing = False
        self.errors = ''
        self.buffer = b''
        self.held = False
        self.ready = False
        self.ready_changed.emit(False)
        self.state_changed.emit('connecting', 'Conectando con ' + config['host'] + '…')
        try:

            # Dropbear de este teléfono limita la longitud de las órdenes exec.
            command = '\n'.join(
                line.strip() for line in (ASSETS / 'remote-control.sh').read_text().splitlines()
                if line.strip() and not line.lstrip().startswith('#')
            )
        except OSError as error:
            self.state_changed.emit('error', str(error))
            return
        self.started_at = time.monotonic()
        self.process.start('ssh', ssh_arguments(config, command))
        self.timer.start()

    def _read_output(self):
        self.buffer += bytes(self.process.readAllStandardOutput())
        while b'\n' in self.buffer:
            raw, self.buffer = self.buffer.split(b'\n', 1)
            line = raw.decode('utf-8', 'replace').strip()
            if line.startswith('READY '):
                self.ready = True
                self.held = False
                self.last_ack = self.last_send = time.monotonic()
                self.ready_changed.emit(True)
                self.state_changed.emit('ready', 'Conectado · ' + line[6:])
                self._send('S')
            elif line.startswith('ACK '):
                self.last_ack = time.monotonic()
                self.acknowledgement.emit(line[4:])
            elif line.startswith('ERROR'):
                self.errors = line
                self._fail(line)

    def _read_error(self):
        self.errors = (self.errors + bytes(self.process.readAllStandardError()).decode('utf-8', 'replace'))[-4000:]

    def _send(self, command: str):
        if self.process.state() == QProcess.ProcessState.Running:
            self.process.write((command + '\n').encode())
            self.last_send = time.monotonic()

    def set_held(self, held: bool):
        held = bool(held and self.ready and not self.closing)
        changed = held != self.held
        self.held = held
        if self.ready and (changed or not held):
            self._send('H' if held else 'S')

    def _tick(self):
        now = time.monotonic()
        if not self.ready:
            if now - self.started_at > 16:
                self._fail('No responde el móvil. Comprueba su Wi-Fi y que esté despierto.')
            return
        if now - self.last_ack > 3:
            self._fail('Se ha perdido la conexión. La vibración se detiene automáticamente.')
            return
        if now - self.last_send >= (0.15 if self.held else 1.0):
            self._send('H' if self.held else 'P')

    def _fail(self, message: str):
        self.ready = self.held = False
        self.timer.stop()
        self.ready_changed.emit(False)
        self.state_changed.emit('error', message)
        self.process.kill()

    def _process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart and not self.closing:
            self._fail('No se ha podido iniciar SSH: ' + self.process.errorString())

    def _finished(self, *_):
        self.timer.stop()
        self.ready = self.held = False
        self.ready_changed.emit(False)
        if not self.closing:
            self._read_error()
            lines = self.errors.strip().splitlines()
            detail = lines[-1] if lines else 'La conexión con el móvil se ha cerrado.'
            self.state_changed.emit('error', detail)

    def shutdown(self):
        self.closing = True
        self.held = False
        self.timer.stop()
        if self.process.state() != QProcess.ProcessState.NotRunning:
            self._send('S')
            self._send('Q')
            self.process.closeWriteChannel()
            if not self.process.waitForFinished(1200):
                self.process.kill()
                self.process.waitForFinished(500)
        self.ready = False
        self.ready_changed.emit(False)


class TimbreWindow(QMainWindow):
    def __init__(self, auto_connect=True):
        super().__init__()
        self.config = load_config()
        self.keys_down = set()
        self.mouse_down = False
        self.controller = RemoteController(self)
        self.controller.ready_changed.connect(self._ready_changed)
        self.controller.state_changed.connect(self._state_changed)
        self.setWindowTitle('Timbre Android')
        self.setWindowIcon(QIcon(str(ASSETS / 'icon.svg')))
        self.setMinimumSize(520, 480)
        self.resize(540, 500)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        body = QWidget(self)
        self.setCentralWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(28, 25, 28, 25)
        layout.setSpacing(15)
        title = QLabel('Timbre Android')
        title.setObjectName('title')
        layout.addWidget(title)
        subtitle = QLabel('Mantén ENTER o ESPACIO.\nSuelta la tecla para detener la vibración.')
        subtitle.setObjectName('subtitle')
        layout.addWidget(subtitle)
        self.hold_button = QPushButton('MANTÉN PULSADO\nENTER · ESPACIO')
        self.hold_button.setObjectName('hold')
        self.hold_button.setMinimumHeight(135)
        self.hold_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hold_button.pressed.connect(lambda: self._mouse(True))
        self.hold_button.released.connect(lambda: self._mouse(False))
        self.hold_button.setEnabled(False)
        layout.addWidget(self.hold_button)
        hint = QLabel('También puedes mantener pulsado el botón con el ratón.\nLa ventana debe estar activa; al salir de ella, el timbre se para.')
        hint.setObjectName('hint')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.status = QLabel('Preparando conexión…')
        self.status.setObjectName('status')
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.address = QLabel(self.config['host'])
        self.address.setObjectName('address')
        row.addWidget(self.address)
        row.addStretch()
        self.ip_button = QPushButton('Cambiar IP')
        self.ip_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.ip_button.clicked.connect(self._change_ip)
        row.addWidget(self.ip_button)
        self.connect_button = QPushButton('Conectar')
        self.connect_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.connect_button.clicked.connect(self.connect_remote)
        row.addWidget(self.connect_button)
        layout.addLayout(row)
        self.setStyleSheet('''
            QMainWindow, QWidget {background:#111827; color:#e5e7eb; font-family:"Noto Sans"; font-size:14px;}
            QLabel#title {font-size:27px; font-weight:700; color:#ffffff;}
            QLabel#subtitle {font-size:16px; color:#d1d5db;}
            QLabel#hint, QLabel#address {font-size:12px; color:#9ca3af;}
            QLabel#status {padding:10px; border-radius:8px; background:#1f2937;}
            QPushButton {background:#263449; border:1px solid #3b4b63; border-radius:8px; padding:9px 13px;}
            QPushButton:hover {background:#33455f;}
            QPushButton:disabled {color:#6b7280; border-color:#273243;}
            QPushButton#hold {background:#244db5; border:2px solid #5581f0; border-radius:16px; font-size:23px; font-weight:700;}
            QPushButton#hold:disabled {background:#1f2937; border-color:#344155;}
            QPushButton#hold[held="true"] {background:#07846d; border-color:#5eead4;}
        ''')
        QApplication.instance().installEventFilter(self)
        if auto_connect:
            QTimer.singleShot(0, self.connect_remote)

    def connect_remote(self):
        self.stop_all()
        self.controller.connect_to(self.config)

    def _ready_changed(self, ready):
        if not ready:
            self.keys_down.clear()
            self.mouse_down = False
        self.hold_button.setEnabled(ready)
        self._refresh_hold()

    def _state_changed(self, state, message):
        print('Timbre Android: ' + state + ': ' + message, file=sys.stderr, flush=True)
        colors = {'ready': '#6ee7b7', 'connecting': '#93c5fd', 'error': '#fca5a5'}
        self.status.setText(message)
        self.status.setStyleSheet('color:' + colors.get(state, '#e5e7eb'))
        self.connect_button.setEnabled(state != 'connecting')
        self.connect_button.setText('Reconectar' if state == 'ready' else 'Conectar')

    def _mouse(self, pressed):
        self.mouse_down = pressed and self.controller.ready
        self._refresh_hold()

    def _refresh_hold(self):
        held = bool((self.keys_down or self.mouse_down) and self.controller.ready)
        self.controller.set_held(held)
        self.hold_button.setProperty('held', held)
        self.hold_button.setText('VIBRANDO\nSuelta para parar' if held else 'MANTÉN PULSADO\nENTER · ESPACIO')
        self.hold_button.style().unpolish(self.hold_button)
        self.hold_button.style().polish(self.hold_button)

    def stop_all(self):
        self.keys_down.clear()
        self.mouse_down = False
        self._refresh_hold()

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind == QEvent.Type.WindowDeactivate and watched is self:
            self.stop_all()
        elif kind == QEvent.Type.ApplicationDeactivate:
            self.stop_all()
        elif kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease, QEvent.Type.ShortcutOverride):
            belongs = isinstance(watched, QWidget) and (watched is self or self.isAncestorOf(watched))
            if belongs and self.isActiveWindow() and QApplication.activeModalWidget() is None:
                if event.key() == Qt.Key.Key_Escape and kind == QEvent.Type.KeyPress:
                    self.stop_all()
                    event.accept()
                    return True
                if event.key() in KEYS:
                    if kind == QEvent.Type.ShortcutOverride:
                        event.accept()
                        return True
                    if not event.isAutoRepeat():
                        if kind == QEvent.Type.KeyPress and self.controller.ready:
                            self.keys_down.add(event.key())
                        elif kind == QEvent.Type.KeyRelease:
                            self.keys_down.discard(event.key())
                        self._refresh_hold()
                    event.accept()
                    return True
        return super().eventFilter(watched, event)

    def _change_ip(self):
        self.stop_all()
        value, accepted = QInputDialog.getText(self, 'Dirección del móvil', 'IP del Android:', text=self.config['host'])
        if accepted:
            try:
                ipaddress.ip_address(value.strip())
            except ValueError:
                QMessageBox.warning(self, 'IP incorrecta', 'Introduce una dirección IP válida.')
                return
            self.config['host'] = value.strip()
            (BASE / 'config.json').write_text(json.dumps(self.config, indent=2) + '\n')
            self.address.setText(self.config['host'])
            self.connect_remote()

    def closeEvent(self, event):
        self.stop_all()
        self.controller.shutdown()
        QApplication.instance().removeEventFilter(self)
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('Timbre Android')
    app.setDesktopFileName('Timbre Android')
    lock = QLockFile('/tmp/timbre-android-' + str(os.getuid()) + '.lock')
    if not lock.tryLock(100):
        QMessageBox.information(None, 'Timbre Android', 'El timbre ya está abierto. Busca su ventana.')
        return 0
    window = TimbreWindow()
    window.show()
    code = app.exec()
    lock.unlock()
    return code


if __name__ == '__main__':
    raise SystemExit(main())
