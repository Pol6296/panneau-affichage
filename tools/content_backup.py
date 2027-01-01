#!/usr/bin/env python3
"""Back up display content and settings. Restore into a new directory."""
import argparse
import getpass
import hashlib
import os
import shutil
import tarfile
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGIC = b'PANNEAU-CONTENT-1\0'
FILES = {'state.json', 'planning.json', 'program.json', 'history.sqlite3', 'history.sqlite3-wal', 'auth.json', 'operator.json'}
BLOCK = 1024 * 1024


def key_for(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**16, r=8, p=1,
                          dklen=32, maxmem=128*1024**2)


class EncryptedWriter:
    def __init__(self, stream, cipher):
        self.stream, self.cipher = stream, cipher

    def write(self, data):
        self.stream.write(self.cipher.update(data))
        return len(data)


class EncryptedReader:
    def __init__(self, stream, cipher, remaining):
        self.stream, self.cipher, self.remaining = stream, cipher, remaining

    def read(self, n):
        data = self.stream.read(min(n, self.remaining))
        if not data and self.remaining:
            raise ValueError('Archive tronquée.')
        self.remaining -= len(data)
        return self.cipher.update(data)


def backup(source, output, password):
    if not (source / 'auth.json').is_file():
        raise ValueError('Répertoire de données du panneau requis.')
    salt, nonce = os.urandom(16), os.urandom(12)
    header = MAGIC + salt + nonce
    cipher = Cipher(algorithms.AES(key_for(password, salt)), modes.GCM(nonce)).encryptor()
    cipher.authenticate_additional_data(header)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / 'backup'
        with staged.open('xb') as stream:
            staged.chmod(0o600)
            stream.write(header)
            with tarfile.open(fileobj=EncryptedWriter(stream, cipher), mode='w|gz') as archive:
                paths = [source / name for name in sorted(FILES)]
                paths.extend(sorted((source / 'medias').glob('*')))
                for path in paths:
                    if path.is_symlink():
                        raise ValueError('Lien inattendu dans les données.')
                    if path.is_file():
                        archive.add(path, arcname=path.relative_to(source).as_posix(), recursive=False)
            stream.write(cipher.finalize() + cipher.tag)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(staged, output)


def restore(source, output, password):
    if output.exists() or output.is_symlink():
        raise ValueError('La destination de restauration doit être neuve.')
    with source.open('rb') as stream, tempfile.TemporaryDirectory(dir=output.parent) as temp:
        header = stream.read(len(MAGIC) + 28)
        if len(header) != len(MAGIC) + 28 or not header.startswith(MAGIC):
            raise ValueError('Format de sauvegarde inconnu.')
        stream.seek(-16, os.SEEK_END)
        length = stream.tell() - len(header)
        if length <= 0:
            raise ValueError('Archive tronquée.')
        tag = stream.read(16)
        stream.seek(len(header))
        cipher = Cipher(algorithms.AES(key_for(password, header[len(MAGIC):-12])),
                        modes.GCM(header[-12:], tag)).decryptor()
        cipher.authenticate_additional_data(header)
        reader = EncryptedReader(stream, cipher, length)
        staged = Path(temp) / 'data'
        staged.mkdir(mode=0o700)
        (staged / 'medias').mkdir(mode=0o700)
        seen = set()
        with tarfile.open(fileobj=reader, mode='r|gz') as archive:
            for entry in archive:
                parts = entry.name.split('/')
                if (not entry.isfile() or entry.name in seen or
                        not (entry.name in FILES or len(parts) == 2 and parts[0] == 'medias'
                             and parts[1] not in ('', '.', '..') and '\\' not in parts[1] and ':' not in parts[1])):
                    raise ValueError('Entrée de sauvegarde invalide.')
                seen.add(entry.name)
                target = staged.joinpath(*parts)
                with target.open('xb') as f:
                    target.chmod(0o600)
                    shutil.copyfileobj(archive.extractfile(entry), f, BLOCK)
        while reader.read(BLOCK):
            pass
        cipher.finalize()
        if 'auth.json' not in seen:
            raise ValueError('Sauvegarde incomplète.')
        staged.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('backup', 'restore'))
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    password = getpass.getpass('Phrase de sauvegarde : ')
    if args.action == 'backup' and (len(password) < 14 or password != getpass.getpass('Confirmez : ')):
        parser.error('Phrase non confirmée ou trop courte (14 caractères minimum).')
    (backup if args.action == 'backup' else restore)(args.source, args.output, password)
