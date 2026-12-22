"""Inserted into the existing WSGI file in place of its sys.path line."""
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path


def select_release(root):
    # Only the runner writes this private manifest. No HTTP handler accepts updates.
    manifest = json.loads((root / 'active.json').read_text())
    revision = manifest['revision']
    previous = manifest['previous']
    for value in (revision, previous):
        if not re.fullmatch('[0-9a-f]{40}', value):
            raise ValueError('Invalid release identifier')
    target = root / revision
    marker = target / '.verified'
    digest = manifest['sha256']
    if not target.exists():
        archive = root / (revision + '.zip')
        if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
            raise ValueError('Release checksum mismatch')
        # Keep the current and previous release until the next activation.
        for old in root.iterdir():
            if (re.fullmatch('[0-9a-f]{40}', old.name)
                    and old.name not in (revision, previous)
                    and not old.is_symlink() and (old / '.verified').is_file()):
                shutil.rmtree(old)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            with zipfile.ZipFile(archive) as package:
                if sum(entry.file_size for entry in package.infolist()) > 32 * 1024**2:
                    raise ValueError('Release too large')
                package.extractall(tmp)
            (Path(tmp) / '.verified').write_text(digest)
            Path(tmp).rename(target)
    if marker.read_text() != digest:
        raise ValueError('Existing release differs from requested package')
    return target


_kitchen_release = select_release(Path('/home/Dcomforter/.kitchen-deploy'))
sys.path.insert(0, str(_kitchen_release))
