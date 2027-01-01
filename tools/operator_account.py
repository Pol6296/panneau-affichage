#!/usr/bin/env python3
"""Set or remove the optional display account from a local admin console."""
import argparse
import getpass
import json
import os
import pwd
import re
import secrets
import tempfile
from pathlib import Path
from werkzeug.security import generate_password_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--account')
    group.add_argument('--remove', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error('Exécutez cet outil avec sudo sur le panneau.')
    root = Path('/var/lib/panneau')
    target = root / 'operator.json'
    if args.remove:
        target.unlink(missing_ok=True)
        return
    admin = json.loads((root / 'auth.json').read_text(encoding='utf-8'))
    if not re.fullmatch(r'[A-Za-z0-9_.-]{3,48}', args.account) or args.account == admin.get('account'):
        parser.error('Choisissez un identifiant distinct de celui de l’administration.')
    password = getpass.getpass('Mot de passe diffusion : ')
    if not 14 <= len(password) <= 256 or password != getpass.getpass('Confirmez : '):
        parser.error('Mot de passe non confirmé ou longueur invalide.')
    owner = pwd.getpwnam('panneau')
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=root, delete=False) as staged:
        name = Path(staged.name)
        try:
            json.dump({'account':args.account, 'password_hash':generate_password_hash(password),
                       'revision':secrets.token_hex(16)}, staged)
            staged.flush()
            os.fchmod(staged.fileno(), 0o600)
            os.fchown(staged.fileno(), owner.pw_uid, owner.pw_gid)
            os.fsync(staged.fileno())
            os.replace(name, target)
        finally:
            name.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
