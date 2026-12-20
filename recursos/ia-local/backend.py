#!/usr/bin/env python3
"""Instalación privada, perfiles y control de los procesos de IA en tu PC."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

APP = Path(__file__).resolve().parent
CONFIG = Path.home() / '.config/ia-en-tu-pc-portable'
DATA = Path.home() / '.local/share/ia-en-tu-pc-portable'
MODES = {'local': 14630, 'api': 14631, 'mixto': 14632}
OLLAMA = 'http://127.0.0.1:11465'
OLLAMA_BIN = Path(shutil.which('ollama') or '/usr/bin/ollama')
OPENCODE_BIN = shutil.which('opencode') or '/usr/bin/opencode'
DEFAULT_MODEL = 'qwen3:4b'
UNITS = ['ia-en-tu-pc-portable-' + m + '.service' for m in MODES] + ['ia-en-tu-pc-portable-ollama.service']


def private_write(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(path.name + '.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, 'w') as out:
        out.write(content)
    os.replace(tmp, path)


def settings():
    defaults = {'local_model': DEFAULT_MODEL, 'api_type': 'compatible',
                'api_url': 'https://openrouter.ai/api/v1', 'api_model': '',
                'api_context': 32768, 'api_output': 4096}
    path = CONFIG / 'settings.json'
    if path.exists():
        defaults.update(json.loads(path.read_text()))
    return defaults


def api_ready():
    return bool(settings()['api_model'] and (CONFIG / 'api.key').exists()
                and (CONFIG / 'api.key').stat().st_size)


def validate_api(url, model, key, api_type='compatible'):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {'https', 'http'} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Introduce una URL de API válida, sin credenciales dentro de la URL.')
    if parsed.scheme == 'http' and parsed.hostname not in {'127.0.0.1', 'localhost', '::1'}:
        raise ValueError('Las APIs remotas deben usar HTTPS.')
    if parsed.query or parsed.fragment:
        raise ValueError('La URL base no debe contener parámetros ni fragmentos.')
    if not model.strip() or re.search(r'\s', model):
        raise ValueError('Introduce el identificador exacto del modelo, sin espacios.')
    if not key.strip() or '\n' in key or '\r' in key:
        raise ValueError('Introduce una clave de API válida.')
    if api_type not in {'compatible', 'anthropic'}:
        raise ValueError('Tipo de API no admitido.')
    return url.rstrip('/'), model.strip(), key.strip()


def save_api(url, model, key, api_type='compatible', context=32768, output=4096):
    url, model, key = validate_api(url, model, key, api_type)
    context, output = int(context), int(output)
    if not 8192 <= context <= 2000000 or not 512 <= output < context:
        raise ValueError('Revisa los límites de contexto y salida del modelo.')
    s = settings()
    s.update(api_url=url, api_model=model, api_type=api_type, api_context=context, api_output=output)
    private_write(CONFIG / 'api.key', key)
    private_write(CONFIG / 'settings.json', json.dumps(s, indent=2, ensure_ascii=False))


def http_json(url, body=None, timeout=5, headers=None, method=None):
    request_headers = {'Content-Type': 'application/json', **(headers or {})}
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers=request_headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def systemctl(*args, check=True, timeout=35):
    for arg in args:
        if arg.endswith('.service') and arg not in UNITS:
            raise ValueError('Servicio ajeno a esta instalación.')
    result = subprocess.run(['systemctl', '--user', *args], capture_output=True, text=True, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or 'No se pudo controlar el servicio.')
    return result


def active(unit):
    return systemctl('is-active', unit, check=False, timeout=4).stdout.strip() == 'active'


def rule(action, effect, resource='*'):
    return {'action': action, 'resource': resource, 'effect': effect}


def profile(mode, s=None):
    if mode not in MODES:
        raise ValueError('Modo desconocido.')
    s = s or settings()
    local = 'local/' + s['local_model']
    external = 'externa/' + (s['api_model'] or 'configurar-modelo')
    main = local if mode == 'local' else external
    worker = external if mode == 'api' else local
    permissions = [rule('shell', 'ask'), rule('external_directory', 'ask')]
    coordinator = (
        'Responde en español. Eres el coordinador del equipo. Atiende las instrucciones del usuario, '
        'divide las tareas complejas y delega usando la herramienta subagent. Usa investigador para '
        'explorar, programador para realizar cambios y revisor para comprobarlos. Da a cada agente '
        'una tarea concreta con resultado esperado y recoge su resultado antes de continuar. '
        'Para tareas pequeñas responde directamente. Verifica los resultados y comunica los límites '
        'con honestidad. No afirmes que un agente ha trabajado si no lo has llamado. '
        'Toda escritura de archivos debe encargarse a programador mediante subagent. '
        'Toda comprobación con comandos debe encargarse a revisor mediante subagent. '
        'Tú puedes leer y planificar, pero no tienes herramientas para editar ni ejecutar comandos. '
        'En modos local y mixto ejecuta los subagentes locales de uno en uno para ahorrar memoria. '
        'No cambies de proveedor ni modo por iniciativa propia.'
    )
    agents = {
        'coordinador': {'description': 'Organiza el trabajo y delega en los especialistas.',
                        'mode': 'primary', 'model': main, 'system': coordinator,
                        'color': '#38bdf8', 'steps': 30,
                        'permissions': [rule('edit', 'deny'), rule('shell', 'deny')]},
        'investigador': {'description': 'Explora archivos, investiga el problema y propone un plan.',
                         'mode': 'subagent', 'model': worker,
                         'system': 'Responde en español. Investiga la tarea asignada. Lee los archivos necesarios y devuelve hallazgos concretos con rutas. No modifiques archivos. Usa herramientas cuando hagan falta.',
                         'permissions': [rule('edit', 'deny'), rule('subagent', 'deny')], 'steps': 12},
        'programador': {'description': 'Implementa cambios en los archivos del proyecto.',
                        'mode': 'subagent', 'model': worker,
                        'system': 'Responde en español. Implementa la tarea asignada. Inspecciona primero los archivos. Usa las herramientas para realizar cambios pequeños y completos. Verifica el resultado. Devuelve los archivos modificados y las comprobaciones realizadas.',
                        'permissions': [rule('subagent', 'deny')], 'steps': 20},
        'revisor': {'description': 'Revisa resultados, detecta errores y comprueba pruebas.',
                    'mode': 'subagent', 'model': worker,
                    'system': 'Responde en español. Comprueba la tarea asignada con evidencia. Lee los archivos y ejecuta las pruebas apropiadas si se permiten. No cambies archivos. Devuelve errores concretos o explica qué verificaste.',
                    'permissions': [rule('edit', 'deny'), rule('subagent', 'deny')], 'steps': 12},
    }
    # También los agentes internos usan el proveedor elegido, nunca un modelo de nube implícito.
    for name in ['build', 'plan', 'general', 'explore', 'title', 'summary', 'compaction']:
        agents[name] = {'model': main if name in {'title', 'summary', 'compaction', 'build', 'plan'} else worker}
    providers = {}
    allowed = []
    if mode != 'api':
        providers['local'] = {
            'name': 'Modelos de este ordenador',
            'package': '@opencode/ai/providers/openai-compatible',
            'settings': {'baseURL': OLLAMA + '/v1', 'apiKey': 'ollama-local', 'timeout': 600000},
            'models': {s['local_model']: {
                'name': 'Local · ' + s['local_model'],
                'limit': {'context': 16384, 'output': 3072},
                'capabilities': {'tools': True, 'reasoning': {'supported': False}, 'input': ['text'], 'output': ['text']},
                'body': {'reasoning_effort': 'none'},
            }},
        }
        allowed.append('local')
    if mode != 'local':
        providers['externa'] = {
            'name': 'API elegida por ti', 'env': ['IA_EXTERNA_API_KEY'],
            'package': '@opencode/ai/providers/' + ('anthropic' if s['api_type'] == 'anthropic' else 'openai-compatible'),
            'settings': {'baseURL': s['api_url'], 'apiKey': '{env:IA_EXTERNA_API_KEY}', 'timeout': 180000},
            'models': {s['api_model'] or 'configurar-modelo': {
                'name': 'API · ' + (s['api_model'] or 'sin configurar'),
                'limit': {'context': s['api_context'], 'output': s['api_output']},
                'capabilities': {'tools': True, 'input': ['text'], 'output': ['text']},
            }},
        }
        allowed.append('externa')
    policies = [{'action': 'provider.use', 'resource': '*', 'effect': 'deny'}]
    policies += [{'action': 'provider.use', 'resource': p, 'effect': 'allow'} for p in allowed]
    cfg = {'$schema': 'https://opencode.ai/config.json', 'model': main,
           'default_agent': 'coordinador', 'share': 'disabled', 'update': 'disable',
           'providers': providers, 'agents': agents, 'policies': policies,
           'permissions': permissions, 'warming': False,
           'compaction': {'auto': True, 'keep': {'tokens': 2500}, 'buffer': 3000},
           'experimental': {'todo': True}}
    if mode == 'local':
        cfg['permissions'] += [rule('websearch', 'deny'), rule('webfetch', 'deny')]
    return cfg


def environment(mode):
    # No heredar claves de Codex, otros programas o el gestor de sesiones.
    keep = {'HOME', 'USER', 'LOGNAME', 'LANG', 'LC_ALL', 'PATH', 'SHELL', 'TERM',
            'DISPLAY', 'WAYLAND_DISPLAY', 'XDG_RUNTIME_DIR', 'DBUS_SESSION_BUS_ADDRESS',
            'XDG_SESSION_TYPE', 'SSH_AUTH_SOCK', 'EDITOR', 'VISUAL'}
    env = {k: v for k, v in os.environ.items() if k in keep}
    for name, target in [('XDG_CONFIG_HOME', CONFIG / mode),
                         ('XDG_DATA_HOME', DATA / mode / 'data'),
                         ('XDG_CACHE_HOME', DATA / mode / 'cache'),
                         ('XDG_STATE_HOME', DATA / mode / 'state')]:
        target.mkdir(parents=True, exist_ok=True, mode=0o700)
        env[name] = str(target)
    env.update(OPENCODE_CONFIG_DIR=str(CONFIG / mode / 'opencode'),
               OPENCODE_CONFIG_CONTENT=json.dumps(profile(mode)),
               OPENCODE_DISABLE_MODELS_FETCH='1', OPENCODE_DISABLE_FREE_MODELS='1',
               OPENCODE_DISABLE_AUTOUPDATE='1', OPENCODE_DISABLE_PROJECT_CONFIG='1',
               OPENCODE_CONFIG_PROJECT_DISABLE='1', OPENCODE_DISABLE_CLAUDE_CODE='1',
               OPENCODE_DISABLE_CLAUDE_CODE_SKILLS='1', OLLAMA_HOST=OLLAMA,
               OLLAMA_NO_CLOUD='1', NO_PROXY='127.0.0.1,localhost,::1')
    password = CONFIG / mode / 'server.password'
    if not password.exists():
        private_write(password, secrets.token_urlsafe(32))
    env['OPENCODE_PASSWORD'] = password.read_text().strip()
    if mode != 'local' and api_ready():
        env['IA_EXTERNA_API_KEY'] = (CONFIG / 'api.key').read_text().strip()
    return env


def fingerprint(mode):
    return hashlib.sha256(json.dumps(profile(mode), sort_keys=True).encode()).hexdigest()


def write_profile(mode):
    path = CONFIG / mode / 'opencode/opencode.json'
    private_write(path, json.dumps(profile(mode), indent=2, ensure_ascii=False))
    return path


def install_units():
    unitdir = Path.home() / '.config/systemd/user'
    unitdir.mkdir(parents=True, exist_ok=True)
    (DATA / 'projects').mkdir(parents=True, exist_ok=True)
    (DATA / 'models').mkdir(parents=True, exist_ok=True)
    ollama_unit = ('[Unit]\nDescription=Motor local de IA en tu PC (Ollama)\nAfter=network.target\n\n'
        '[Service]\nType=simple\nExecStart=' + str(OLLAMA_BIN) + ' serve\n'
        'Environment=OLLAMA_HOST=127.0.0.1:11465\nEnvironment=OLLAMA_MODELS=' + str(DATA / 'models') + '\n'
        'Environment=OLLAMA_NO_CLOUD=1\nEnvironment=OLLAMA_CONTEXT_LENGTH=16384\n'
        'Environment=OLLAMA_NUM_PARALLEL=1\nEnvironment=OLLAMA_MAX_LOADED_MODELS=1\n'
        'Environment=OLLAMA_KEEP_ALIVE=3m\nEnvironment=OLLAMA_FLASH_ATTENTION=1\n'
        'Environment=OLLAMA_KV_CACHE_TYPE=q8_0\nRestart=on-failure\nRestartSec=3\n'
        'TimeoutStopSec=20\nKillMode=control-group\nMemoryHigh=7G\nMemoryMax=9G\n\n'
        '[Install]\nWantedBy=default.target\n')
    (unitdir / 'ia-en-tu-pc-portable-ollama.service').write_text(ollama_unit)
    for mode, port in MODES.items():
        unit = ('[Unit]\nDescription=IA en tu PC · OpenCode ' + mode + '\nAfter=network.target\n\n'
                '[Service]\nType=simple\nExecStart=' + sys.executable + ' "' + str(APP / 'backend.py') + '" server ' + mode + '\n'
                'WorkingDirectory=' + str(DATA / 'projects') + '\nRestart=on-failure\nRestartSec=3\n'
                'KillMode=control-group\nTimeoutStopSec=20\nSuccessExitStatus=130 143\n\n[Install]\nWantedBy=default.target\n')
        (unitdir / ('ia-en-tu-pc-portable-' + mode + '.service')).write_text(unit)
        write_profile(mode)
    if not (CONFIG / 'settings.json').exists():
        private_write(CONFIG / 'settings.json', json.dumps(settings(), indent=2, ensure_ascii=False))
    CONFIG.chmod(0o700)
    DATA.chmod(0o700)
    systemctl('daemon-reload')


def wait_url(url, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (OSError, urllib.error.URLError):
            time.sleep(.3)
    raise RuntimeError('El servicio no responde. Abre Diagnóstico para ver el motivo.')


def start(mode, open_browser=False):
    if mode not in MODES:
        raise ValueError('Modo desconocido.')
    if mode != 'local' and not api_ready():
        raise ValueError('Primero configura tu API en el panel: URL, modelo y clave.')
    unit = 'ia-en-tu-pc-portable-' + mode + '.service'
    stamp = CONFIG / mode / 'running-fingerprint'
    if active(unit) and stamp.exists() and stamp.read_text() != fingerprint(mode):
        raise ValueError('Hay cambios pendientes. Detén este modo al terminar sus tareas y vuelve a abrirlo.')
    if mode != 'api':
        systemctl('start', 'ia-en-tu-pc-portable-ollama.service')
        wait_url(OLLAMA + '/api/version')
        models = [m['name'] for m in http_json(OLLAMA + '/api/tags')['models']]
        if settings()['local_model'] not in models:
            raise ValueError('El modelo elegido no está descargado. Selecciona un modelo instalado.')
    write_profile(mode)
    systemctl('start', unit)
    url = 'http://127.0.0.1:' + str(MODES[mode])
    wait_url(url, timeout=40)
    if open_browser:
        link = browser_link(mode, url)
        subprocess.Popen(['xdg-open', link], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return url


def browser_link(mode, url=None):
    url = url or 'http://127.0.0.1:' + str(MODES[mode])
    env = environment(mode)
    import base64
    headers = {'Authorization': 'Basic ' + base64.b64encode(('opencode:' + env['OPENCODE_PASSWORD']).encode()).decode()}
    pairing = http_json(url + '/api/pair', {}, headers=headers, timeout=10)
    return url + '/auth/connect/' + pairing['code']


def stop(mode='todo'):
    units = UNITS if mode == 'todo' else ['ia-en-tu-pc-portable-' + mode + '.service']
    if any(unit not in UNITS for unit in units):
        raise ValueError('Modo desconocido.')
    systemctl('stop', *units)


def status():
    result = systemctl('show', *UNITS, '--property=Id,ActiveState,SubState,MainPID,MemoryCurrent', check=False, timeout=8)
    units = {}
    for block in result.stdout.strip().split('\n\n'):
        fields = dict(line.split('=', 1) for line in block.splitlines() if '=' in line)
        if 'Id' in fields:
            units[fields['Id']] = fields
    return {'units': units, 'api_ready': api_ready(), 'local_model': settings()['local_model'],
            'api_model': settings()['api_model'], 'api_url': settings()['api_url']}


def api_models(url, key, api_type='compatible'):
    # GET /models no genera conversaciones ni pide inferencia de pago.
    validate_api(url, 'validacion', key, api_type)
    headers = {'Authorization': 'Bearer ' + key} if api_type == 'compatible' else {
        'x-api-key': key, 'anthropic-version': '2023-06-01'}
    data = http_json(url.rstrip('/') + '/models', headers=headers, timeout=25)
    return sorted(item['id'] for item in data.get('data', []) if 'id' in item)


def diagnostics():
    report = status()
    report['versions'] = {}
    for name, binary in [('OpenCode', OPENCODE_BIN), ('Ollama', str(OLLAMA_BIN))]:
        env = {**os.environ, 'OLLAMA_HOST': OLLAMA} if name == 'Ollama' else None
        r = subprocess.run([binary, '--version'], capture_output=True, text=True, timeout=10, env=env)
        report['versions'][name] = (r.stdout + r.stderr).strip()
    report['local_url'] = OLLAMA
    report['profiles'] = {m: {'port': p, 'pending_changes': (
        (CONFIG / m / 'running-fingerprint').exists() and
        (CONFIG / m / 'running-fingerprint').read_text() != fingerprint(m))} for m, p in MODES.items()}
    if active('ia-en-tu-pc-portable-ollama.service'):
        try:
            report['models'] = http_json(OLLAMA + '/api/tags')
            report['loaded'] = http_json(OLLAMA + '/api/ps')
        except Exception:
            report['ollama_error'] = 'El proceso está activo pero su API no responde.'
    return report


def main():
    parser = argparse.ArgumentParser(description='IA en tu PC')
    parser.add_argument('command', choices=['install', 'server', 'start', 'stop', 'status', 'diagnostics', 'terminal'])
    parser.add_argument('mode', nargs='?', default='local')
    parser.add_argument('--no-open', action='store_true')
    parser.add_argument('--project', default=str(DATA / 'projects'))
    args = parser.parse_args()
    if args.command == 'install':
        install_units()
    elif args.command == 'server':
        if args.mode != 'local' and not api_ready():
            raise ValueError('Configura primero la API externa.')
        private_write(CONFIG / args.mode / 'running-fingerprint', fingerprint(args.mode))
        os.execve(OPENCODE_BIN, ['opencode', 'serve', '--hostname', '127.0.0.1',
                  '--port', str(MODES[args.mode])], environment(args.mode))
    elif args.command == 'start':
        print(start(args.mode, not args.no_open))
    elif args.command == 'stop':
        stop(args.mode)
    elif args.command == 'status':
        print(json.dumps(status(), ensure_ascii=False, indent=2))
    elif args.command == 'diagnostics':
        print(json.dumps(diagnostics(), ensure_ascii=False, indent=2))
    elif args.command == 'terminal':
        project = Path(args.project).expanduser().resolve()
        if not project.is_dir():
            raise ValueError('La carpeta del proyecto no existe.')
        url = start(args.mode)
        os.chdir(project)
        os.execve(OPENCODE_BIN, ['opencode', '--server', url, str(project)], environment(args.mode))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        # Nunca volcar la configuración ni secretos en las trazas del lanzador.
        print('IA en tu PC: ' + str(error), file=sys.stderr)
        sys.exit(1)
