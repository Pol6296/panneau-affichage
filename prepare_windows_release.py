"""Prépare un lot signé avec une clé locale dont la phrase est protégée par DPAPI Windows."""
import argparse
import ctypes
from ctypes import wintypes
import sys
import time
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from prepare_application_release import prepare

class Blob(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]

def unprotect(data):
    if sys.platform != 'win32':
        raise ValueError('Windows requis pour déchiffrer la phrase DPAPI')
    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source, result = Blob(len(data), buffer), Blob()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(result.data)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('key_directory', type=Path, help='répertoire privé contenant signature.pem et phrase.dpapi')
    parser.add_argument('version')
    parser.add_argument('sequence', type=int)
    parser.add_argument('minimum', type=int)
    parser.add_argument('notes', type=Path)
    args = parser.parse_args()
    source, destination, keydir = args.source.resolve(), args.destination.resolve(), args.key_directory.resolve()
    if keydir.is_relative_to(source) or keydir.is_relative_to(destination):
        raise ValueError('Conserver la clé hors du dépôt et du lot')
    password = unprotect((keydir / 'phrase.dpapi').read_bytes())
    private = serialization.load_pem_private_key((keydir / 'signature.pem').read_bytes(), password)
    prepare(source, destination, private, args.version, args.sequence, args.minimum,
            args.notes.read_text(encoding='utf8').strip(), int(time.time()))
    print('Lot signé et vérifié :', destination)

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        sys.exit('Lot refusé ou opération impossible (' + type(exc).__name__ + ')')
