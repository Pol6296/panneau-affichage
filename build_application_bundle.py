"""Construit application.tar depuis les seuls fichiers applicatifs du dépôt.

Le lot est un artefact de préparation, pas un programme d'installation.
Les chemins de l'archive sont relatifs à /opt/panneau. L'interface HTML est
un modèle à personnaliser avant installation ; aucun déploiement n'est prévu.
"""
import argparse
import io
import tarfile
from pathlib import Path

FILES = (
    'app.py', 'app_update.py', 'history.py', 'metrics.py', 'panneau-kiosk.sh',
    'panneau_planning.py', 'pointer-corner.py', 'updates.py',
    'static/index.html', 'static/logo.svg',
)
MAX_BYTES = 128 * 1024 * 1024

def build(source, destination):
    source, destination = Path(source), Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError('La destination existe déjà')
    root = source / 'root' / 'opt' / 'panneau'
    data = []
    for name in FILES:
        path = root / name
        for component in (source, source / 'root', source / 'root/opt', root, *[root / '/'.join(name.split('/')[:i]) for i in range(1, len(name.split('/')) + 1)]):
            if component.is_symlink():
                raise ValueError('Lien symbolique interdit')
        if not path.is_file():
            raise ValueError('Fichier applicatif manquant : ' + name)
        content = path.read_bytes().replace(b'\r\n', b'\n')
        if len(content) > MAX_BYTES or sum(len(x[1]) for x in data) + len(content) > MAX_BYTES - 10240:
            raise ValueError('Lot trop volumineux')
        data.append((name, content))
    # Exclusive creation prevents overwriting an existing release or following a link.
    try:
        with destination.open('xb') as output:
            with tarfile.open(fileobj=output, mode='w', format=tarfile.USTAR_FORMAT) as tar:
                for name, content in data:
                    info = tarfile.TarInfo(name)
                    info.size = len(content)
                    info.mode = 0o755 if content.startswith(b'#!') else 0o644
                    info.uid = info.gid = info.mtime = 0
                    info.uname = info.gname = ''
                    tar.addfile(info, io.BytesIO(content))
            if output.tell() > MAX_BYTES:
                raise ValueError('Lot trop volumineux')
    except Exception:
        # Only remove files created by this invocation.
        if 'output' in locals():
            destination.unlink(missing_ok=True)
        raise

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='racine du dépôt')
    parser.add_argument('destination', type=Path, help='chemin application.tar à créer')
    args = parser.parse_args()
    if args.destination.name != 'application.tar':
        parser.error('la destination doit être nommée application.tar')
    build(args.source, args.destination)

if __name__ == '__main__':
    main()
