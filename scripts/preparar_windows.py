"""Preparación local para Windows. No descarga ni publica secretos."""
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / 'backend/.venv/Scripts/python.exe'


def run(args):
    subprocess.run([str(a) for a in args], cwd=ROOT, check=True)


def prepare_env(path):
    # Preserve MongoDB, mail, and every other existing setting.
    text = path.read_text(encoding='utf-8-sig') if path.exists() else (ROOT / '.env.example').read_text(encoding='utf-8')
    lines = text.splitlines()
    values = {}
    for line in lines:
        if '=' in line and not line.lstrip().startswith('#'):
            key, value = line.split('=', 1)
            values[key.strip()] = value.strip().strip('\"\'')
    updates = {'CALENDAR_MODE': 'google'}
    key = values.get('JWT_SECRET_KEY', '')
    if len(key.encode()) < 32 or key.startswith('CAMBIAR_'):
        updates['JWT_SECRET_KEY'] = secrets.token_urlsafe(48)
    for name, value in updates.items():
        positions = [i for i, line in enumerate(lines) if line.split('=', 1)[0].strip() == name]
        if positions:
            lines[positions[0]] = name + '=' + value
            lines = [line for i, line in enumerate(lines) if i not in positions[1:]]
        else:
            lines.append(name + '=' + value)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return values.get('GOOGLE_TOKEN_FILE', '.secrets/google-token.json')


def main():
    if os.name != 'nt':
        raise RuntimeError('Este asistente se ejecuta en Windows.')
    if sys.version_info < (3, 10):
        raise RuntimeError('Instala Python 3.10 o superior y vuelve a ejecutar.')
    node, npm = shutil.which('node'), shutil.which('npm.cmd')
    if not node or not npm:
        raise RuntimeError('Instala Node.js 22.12 o superior (incluye npm).')
    version = subprocess.check_output([node, '--version'], text=True).strip().lstrip('v')
    major, minor = map(int, version.split('.')[:2])
    if major < 22 or (major == 22 and minor < 12):
        raise RuntimeError('Se necesita Node.js 22.12 o superior.')
    if not PYTHON.exists():
        run([sys.executable, '-m', 'venv', ROOT / 'backend/.venv'])
    run([PYTHON, '-m', 'pip', 'install', '-r', 'backend/requirements.txt'])
    run([npm, 'ci'])
    token_name = prepare_env(ROOT / '.env')
    token = Path(token_name)
    if not token.is_absolute():
        token = ROOT / token
    if not token.exists():
        client = ROOT / '.secrets/google-client.json'
        if not client.exists():
            print('\nFalta el JSON del cliente OAuth de escritorio de Google Cloud.')
            print('Solicita al responsable del proyecto ese archivo por un medio privado.')
            source = Path(input('Arrastra el archivo JSON aqui y pulsa Enter: ').strip().strip('"'))
            info = json.loads(source.read_text(encoding='utf-8-sig'))
            if not all(info.get('installed', {}).get(k) for k in ('client_id', 'client_secret', 'auth_uri', 'token_uri')):
                raise RuntimeError('El archivo no corresponde a un cliente OAuth de escritorio.')
            if info['installed']['auth_uri'] != 'https://accounts.google.com/o/oauth2/auth' or info['installed']['token_uri'] != 'https://oauth2.googleapis.com/token':
                raise RuntimeError('El cliente debe usar los servidores oficiales de Google.')
            client.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, client)
        print('Autoriza la cuenta del proyecto en Google. Debe estar agregada como usuario de prueba.')
        run([PYTHON, 'backend/scripts/authorize_google.py', '--client', client, '--output', token])
    print('\nConfiguracion preparada. No se han enviado invitaciones de prueba.')
    print('Ejecuta INICIAR_WINDOWS.cmd y entra con el usuario del equipo (PSICOLOGO).')
    print('Antes de exponer, agenda y reprograma una entrevista con un correo de prueba.')


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        print('\nNo se completo la preparacion:', error, file=sys.stderr)
        sys.exit(1)
