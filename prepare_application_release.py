"""Prépare un lot applicatif signé localement, sans publication réseau.

La clé privée chiffrée doit être fournie hors du dépôt et du lot. Le dossier
destination ne doit pas exister. Les trois fichiers obtenus peuvent ensuite
être publiés ensemble par l'éditeur après revue.
"""
import argparse
import datetime as dt
import getpass
import os
import shutil
import sys
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from build_application_bundle import build
from release import sign, verify


def prepare(source, destination, private, version, sequence, minimum, notes, now):
    source, destination = Path(source), Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError('La destination existe déjà')
    if not destination.parent.is_dir():
        raise ValueError('Le dossier parent est absent')
    staging = Path(tempfile.mkdtemp(prefix='.panneau-lot-', dir=destination.parent))
    try:
        build(source, staging / 'application.tar')
        sign(staging, private, version, sequence, minimum, notes, now)
        verify(staging, private.public_key(), minimum, now)
        # A concurrent creator must not be overwritten. Rename to an existing
        # directory fails on Windows; on POSIX reserve the target first instead.
        destination.mkdir()
        try:
            for name in ('application.tar', 'release.json', 'release.sig'):
                os.replace(staging / name, destination / name)
        except Exception:
            shutil.rmtree(destination)
            raise
    finally:
        shutil.rmtree(staging)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('key', type=Path, help='clé privée Ed25519 PEM chiffrée')
    parser.add_argument('version')
    parser.add_argument('sequence', type=int)
    parser.add_argument('minimum', type=int)
    parser.add_argument('notes', type=Path)
    args = parser.parse_args()
    source = args.source.resolve()
    key = args.key.resolve()
    destination = args.destination.resolve()
    if key.is_relative_to(source) or key.is_relative_to(destination):
        raise ValueError('La clé doit rester hors du dépôt et du lot')
    private = serialization.load_pem_private_key(
        key.read_bytes(), getpass.getpass('Phrase de déchiffrement > ').encode())
    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    prepare(source, args.destination, private, args.version, args.sequence,
            args.minimum, args.notes.read_text(encoding='utf8').strip(), now)
    print('Lot signé et vérifié :', args.destination)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        sys.exit('Lot refusé ou opération impossible (' + type(exc).__name__ + ')')
