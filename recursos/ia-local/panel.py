#!/usr/bin/env python3
"""Panel nativo en español para los tres modos de OpenCode."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess
import sys

from PyQt6.QtCore import QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon
from PyQt6.QtCore import QUrl
from PyQt6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPushButton, QSpinBox, QTextEdit, QVBoxLayout, QWidget)
import backend


class Job(QThread):
    result = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, function, parent=None):
        super().__init__(parent)
        self.function = function

    def run(self):
        try:
            self.result.emit(self.function())
        except Exception as error:
            self.failed.emit(str(error))


class ApiDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Conectar tu API externa')
        self.resize(680, 460)
        self.job = None
        s = backend.settings()
        outer = QVBoxLayout(self)
        note = QLabel('Añade tu proveedor y el modelo que quieras usar. La clave se guarda solo en tu cuenta de Linux, en un archivo privado. Los chats locales no la reciben.')
        note.setWordWrap(True)
        outer.addWidget(note)
        form = QFormLayout()
        self.provider = QComboBox()
        self.provider.addItems(['OpenRouter', 'OpenAI compatible (URL propia)', 'OpenAI', 'Anthropic'])
        self.url = QLineEdit(s['api_url'])
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setCurrentText(s['api_model'])
        self.model.setMinimumContentsLength(30)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText('Pega aquí tu clave; no se muestra en informes')
        keypath = backend.CONFIG / 'api.key'
        if keypath.exists():
            self.key.setText(keypath.read_text().strip())
        self.context = QSpinBox()
        self.context.setRange(8192, 2000000)
        self.context.setValue(s['api_context'])
        self.output = QSpinBox()
        self.output.setRange(512, 200000)
        self.output.setValue(s['api_output'])
        for title, widget in [('Proveedor', self.provider), ('URL base', self.url), ('Clave de API', self.key),
                              ('Modelo exacto', self.model), ('Contexto del modelo (tokens)', self.context),
                              ('Salida máxima (tokens)', self.output)]:
            form.addRow(title, widget)
        outer.addLayout(form)
        self.fetch = QPushButton('Consultar modelos disponibles')
        self.fetch.clicked.connect(self.fetch_models)
        outer.addWidget(self.fetch)
        self.message = QLabel('Consultar modelos usa GET /models; no genera una respuesta del modelo. El uso posterior de la API puede tener coste.')
        self.message.setWordWrap(True)
        outer.addWidget(self.message)
        pending = QLabel('Los cambios se aplicarán al reiniciar los modos API y Mixto. No interrumpen las tareas que ya estén ejecutándose.')
        pending.setWordWrap(True)
        outer.addWidget(pending)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText('Guardar conexión')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Cancelar')
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        self.buttons = buttons
        outer.addWidget(buttons)
        if s['api_type'] == 'anthropic': self.provider.setCurrentIndex(3)
        elif 'openrouter.ai' in s['api_url']: self.provider.setCurrentIndex(0)
        elif 'api.openai.com' in s['api_url']: self.provider.setCurrentIndex(2)
        else: self.provider.setCurrentIndex(1)
        self.provider.currentIndexChanged.connect(self.preset)

    def preset(self, index):
        urls = ['https://openrouter.ai/api/v1', '', 'https://api.openai.com/v1', 'https://api.anthropic.com/v1']
        self.url.setText(urls[index])
        self.model.clear()

    def api_type(self):
        return 'anthropic' if self.provider.currentIndex() == 3 else 'compatible'

    def fetch_models(self):
        if self.job is not None:
            return
        url, key, kind = self.url.text().strip(), self.key.text().strip(), self.api_type()
        self.fetch.setEnabled(False)
        self.buttons.setEnabled(False)
        self.message.setText('Consultando el catálogo de tu proveedor…')
        self.job = Job(lambda: backend.api_models(url, key, kind), self)
        self.job.result.connect(self.got_models)
        self.job.failed.connect(lambda _: self.message.setText('No se pudo consultar el catálogo. Revisa URL y clave. También puedes escribir el modelo manualmente.'))
        self.job.finished.connect(self.fetch_finished)
        self.job.start()

    def got_models(self, models):
        selected = self.model.currentText()
        self.model.clear()
        self.model.addItems(models)
        if selected: self.model.setCurrentText(selected)
        self.message.setText(str(len(models)) + ' modelos encontrados. Elige uno con soporte de herramientas y confirma sus límites de contexto.')

    def fetch_finished(self):
        self.fetch.setEnabled(True)
        self.buttons.setEnabled(True)
        self.job.deleteLater()
        self.job = None

    def save(self):
        try:
            backend.save_api(self.url.text().strip(), self.model.currentText().strip(), self.key.text().strip(),
                             self.api_type(), self.context.value(), self.output.value())
            self.accept()
        except Exception as error:
            QMessageBox.warning(self, 'Revisa la conexión', str(error))

    def reject(self):
        if self.job is not None:
            return
        super().reject()

    def closeEvent(self, event):
        if self.job is not None: event.ignore()
        else: event.accept()


class Panel(QMainWindow):
    def __init__(self, mode='local'):
        super().__init__()
        self.job = None
        self.status_job = None
        self.close_when_done = False
        self.closing = False
        self.setWindowTitle('IA en tu PC')
        self.setWindowIcon(QIcon(str(backend.APP / 'icon.svg')))
        self.resize(790, 650)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(15)
        title = QLabel('IA en tu PC')
        title.setObjectName('title')
        layout.addWidget(title)
        subtitle = QLabel('Tu equipo de agentes · OpenCode + Ollama')
        subtitle.setObjectName('subtitle')
        layout.addWidget(subtitle)
        self.mode = QComboBox()
        self.mode.addItem('Solo local · todo en este ordenador', 'local')
        self.mode.addItem('API externa · el proveedor que elijas', 'api')
        self.mode.addItem('Mixto · coordinador API, especialistas locales', 'mixto')
        self.mode.setCurrentIndex(list(backend.MODES).index(mode))
        self.mode.currentIndexChanged.connect(self.mode_changed)
        layout.addWidget(self.mode)
        self.description = QLabel()
        self.description.setWordWrap(True)
        self.description.setObjectName('description')
        layout.addWidget(self.description)
        row = QHBoxLayout()
        row.addWidget(QLabel('Modelo local'))
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItem(backend.settings()['local_model'])
        row.addWidget(self.model, 1)
        self.model_save = QPushButton('Usar modelo')
        self.model_save.clicked.connect(self.save_model)
        row.addWidget(self.model_save)
        layout.addLayout(row)
        self.project = QLineEdit(str(backend.DATA / 'projects'))
        project_row = QHBoxLayout()
        project_row.addWidget(QLabel('Carpeta para la terminal'))
        project_row.addWidget(self.project, 1)
        choose = QPushButton('Elegir…')
        choose.clicked.connect(self.choose_project)
        project_row.addWidget(choose)
        layout.addLayout(project_row)
        hint = QLabel('En el chat del navegador puedes abrir cualquier carpeta desde «Abrir proyecto».')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        buttons = QHBoxLayout()
        self.open_button = QPushButton('Abrir chat')
        self.open_button.setObjectName('primary')
        self.open_button.clicked.connect(self.open_mode)
        self.terminal_button = QPushButton('Abrir terminal')
        self.terminal_button.clicked.connect(self.terminal)
        self.api_button = QPushButton('Configurar API…')
        self.api_button.clicked.connect(self.configure_api)
        for b in [self.open_button, self.terminal_button, self.api_button]: buttons.addWidget(b)
        layout.addLayout(buttons)
        status_frame = QFrame()
        status_frame.setObjectName('statusCard')
        status_layout = QVBoxLayout(status_frame)
        self.state_label = QLabel('Comprobando servicios…')
        self.state_label.setWordWrap(True)
        status_layout.addWidget(self.state_label)
        self.api_label = QLabel()
        self.api_label.setWordWrap(True)
        status_layout.addWidget(self.api_label)
        layout.addWidget(status_frame)
        controls = QHBoxLayout()
        self.stop_button = QPushButton('Detener este modo')
        self.stop_button.clicked.connect(self.stop_mode)
        self.stop_all = QPushButton('Detener todo y liberar memoria')
        self.stop_all.clicked.connect(self.stop_everything)
        controls.addWidget(self.stop_button)
        controls.addWidget(self.stop_all)
        layout.addLayout(controls)
        self.feedback = QLabel('Listo para empezar. El primer arranque del modelo puede tardar.')
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        footer = QHBoxLayout()
        help_button = QPushButton('Guía de uso')
        help_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(backend.APP / 'LEEME.html'))))
        diagnostics_button = QPushButton('Diagnóstico')
        diagnostics_button.clicked.connect(self.diagnostics)
        footer.addWidget(help_button)
        footer.addWidget(diagnostics_button)
        footer.addStretch()
        layout.addLayout(footer)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(5000)
        self.mode_changed()
        self.refresh()

    def selected(self):
        return self.mode.currentData()

    def mode_changed(self):
        texts = {
            'local': 'Todos los agentes usan el modelo local. No hay cambio automático a una API. La búsqueda web está desactivada en este perfil.',
            'api': 'Coordinador y especialistas usan tu API externa. Las instrucciones y el contenido necesario para sus tareas se envían al proveedor elegido.',
            'mixto': 'El coordinador usa tu API. Investigador, programador y revisor trabajan localmente. Sus resultados vuelven al coordinador y pueden enviarse a la API.'}
        self.description.setText(texts[self.selected()])

    def busy(self, value):
        for widget in [self.open_button, self.terminal_button, self.api_button, self.stop_button,
                       self.stop_all, self.model_save, self.mode]: widget.setEnabled(not value)

    def launch_job(self, text, function, success=None):
        if self.job is not None: return
        self.feedback.setText(text)
        self.busy(True)
        self.job = Job(function, self)
        self.job.result.connect(success or (lambda _: self.feedback.setText('Operación completada.')))
        self.job.failed.connect(self.operation_error)
        self.job.finished.connect(self.job_finished)
        self.job.start()

    def operation_error(self, message):
        self.close_when_done = False
        self.feedback.setText(message)
        QMessageBox.warning(self, 'IA en tu PC', message)

    def job_finished(self):
        self.busy(False)
        self.job.deleteLater()
        self.job = None
        self.refresh()
        if self.close_when_done:
            self.closing = True
            self.close()

    def configure_api(self):
        dialog = ApiDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.feedback.setText('Conexión guardada. Si API o Mixto ya estaban activos, detenlos al terminar y vuelve a abrirlos para aplicar los cambios.')
            self.refresh()

    def ensure_api(self):
        if self.selected() != 'local' and not backend.api_ready():
            self.configure_api()
            return backend.api_ready()
        return True

    def open_mode(self):
        if not self.ensure_api(): return
        mode = self.selected()
        self.launch_job('Iniciando ' + mode + ' y abriendo OpenCode…', lambda: backend.start(mode, True),
                        lambda _: self.feedback.setText('Chat abierto. Mantén este panel para detener los servicios cuando termines.'))

    def terminal(self):
        if not self.ensure_api(): return
        project = Path(self.project.text()).expanduser()
        if not project.is_dir():
            QMessageBox.warning(self, 'Carpeta no encontrada', 'Elige una carpeta existente para tu proyecto.')
            return
        mode = self.selected()
        def open_terminal():
            backend.start(mode)
            subprocess.Popen(['konsole', '--separate', '-e', '/usr/bin/python', str(backend.APP / 'backend.py'),
                              'terminal', mode, '--project', str(project)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.launch_job('Preparando la terminal…', open_terminal,
                        lambda _: self.feedback.setText('Terminal abierta con el perfil seleccionado.'))

    def choose_project(self):
        path = QFileDialog.getExistingDirectory(self, 'Elige tu proyecto', self.project.text())
        if path: self.project.setText(path)

    def save_model(self):
        name = self.model.currentText().strip()
        try:
            tags = backend.http_json(backend.OLLAMA + '/api/tags', timeout=3)
            if name not in [m['name'] for m in tags['models']]: raise ValueError('Ese modelo no está instalado.')
            s = backend.settings()
            s['local_model'] = name
            backend.private_write(backend.CONFIG / 'settings.json', json.dumps(s, indent=2, ensure_ascii=False))
            self.feedback.setText('Modelo guardado. Detén Local y Mixto al terminar sus tareas y vuelve a abrirlos para aplicarlo.')
        except Exception:
            QMessageBox.warning(self, 'Modelo local', 'Inicia el modo local y elige un modelo que aparezca en la lista.')

    def stop_mode(self):
        mode = self.selected()
        self.launch_job('Deteniendo ' + mode + '…', lambda: backend.stop(mode))

    def stop_everything(self):
        self.launch_job('Deteniendo todos los servicios de esta instalación…', lambda: backend.stop('todo'),
                        lambda _: self.feedback.setText('Todo detenido. Los modelos, proyectos y conversaciones siguen guardados.'))

    def refresh(self):
        if self.job is not None or self.status_job is not None: return
        self.status_job = Job(backend.status, self)
        self.status_job.result.connect(self.show_status)
        self.status_job.failed.connect(lambda _: self.state_label.setText('No se pudo consultar el estado. Usa Diagnóstico.'))
        self.status_job.finished.connect(self.status_finished)
        self.status_job.start()

    def show_status(self, status):
        labels = []
        names = {'local': 'Local', 'api': 'API', 'mixto': 'Mixto', 'ollama': 'Motor local'}
        for mode, name in names.items():
            state = status['units'].get('ia-en-tu-pc-portable-' + mode + '.service', {}).get('ActiveState', 'inactive')
            labels.append(name + ': ' + ('activo' if state == 'active' else 'detenido' if state == 'inactive' else state))
        self.state_label.setText('  ·  '.join(labels))
        self.api_label.setText('API preparada: ' + status['api_model'] if status['api_ready'] else 'API pendiente de tu proveedor, modelo y clave. El modo local está disponible sin cuenta.')
        if status['units'].get('ia-en-tu-pc-portable-ollama.service', {}).get('ActiveState') == 'active':
            try:
                tags = backend.http_json(backend.OLLAMA + '/api/tags', timeout=.5)
                names = [m['name'] for m in tags['models']]
                selected = self.model.currentText()
                if set(names) != {self.model.itemText(i) for i in range(self.model.count())}:
                    self.model.clear()
                    self.model.addItems(names)
                    self.model.setCurrentText(selected)
            except Exception: pass

    def status_finished(self):
        self.status_job.deleteLater()
        self.status_job = None

    def diagnostics(self):
        def show(report):
            dialog = QDialog(self)
            dialog.setWindowTitle('Diagnóstico · sin claves de API')
            dialog.resize(780, 560)
            layout = QVBoxLayout(dialog)
            text = QTextEdit()
            text.setReadOnly(True)
            text.setPlainText(json.dumps(report, ensure_ascii=False, indent=2))
            layout.addWidget(text)
            close = QPushButton('Cerrar')
            close.clicked.connect(dialog.accept)
            layout.addWidget(close)
            self.feedback.setText('Diagnóstico completado.')
            dialog.exec()
        self.launch_job('Recopilando diagnóstico…', backend.diagnostics, show)

    def closeEvent(self, event):
        if self.closing:
            if self.status_job is not None: self.status_job.wait(9000)
            event.accept()
            return
        if self.job is not None:
            self.feedback.setText('Espera a que termine la operación para cerrar el panel.')
            event.ignore()
            return
        box = QMessageBox(self)
        box.setWindowTitle('Cerrar IA en tu PC')
        box.setText('¿Quieres dejar los chats funcionando o detenerlos y liberar memoria?')
        keep = box.addButton('Dejar funcionando', QMessageBox.ButtonRole.AcceptRole)
        stop = box.addButton('Detener todo y cerrar', QMessageBox.ButtonRole.DestructiveRole)
        box.addButton('Cancelar', QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() == keep:
            self.closing = True
            if self.status_job is not None: self.status_job.wait(9000)
            event.accept()
        elif box.clickedButton() == stop:
            event.ignore()
            self.close_when_done = True
            self.stop_everything()
        else:
            event.ignore()


STYLE = '''
QWidget { font-size: 14px; }
QMainWindow { background: #101827; color: #e5edf7; }
QMainWindow QLabel { color: #dce7f5; }
QLabel#title { font-size: 30px; font-weight: 700; color: #f8fafc; }
QLabel#subtitle { color: #94a8c0; }
QLabel#description { padding: 13px; background: #19273b; border-radius: 9px; }
QFrame#statusCard { background: #19273b; border-radius: 9px; padding: 8px; }
QComboBox, QLineEdit, QSpinBox { padding: 8px; min-height: 20px; }
QPushButton { padding: 10px 14px; min-height: 21px; }
QPushButton#primary { background: #38bdf8; color: #071724; font-weight: 700; border: none; border-radius: 6px; }
QPushButton#primary:disabled { background: #55717d; }
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=list(backend.MODES), default='local')
    parser.add_argument('--launch', action='store_true')
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName('IA en tu PC')
    app.setStyleSheet(STYLE)
    window = Panel(args.mode)
    window.show()
    if args.launch: QTimer.singleShot(350, window.open_mode)
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
