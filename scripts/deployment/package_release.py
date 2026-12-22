"""Build a deterministic archive from tracked application code and CI staticfiles."""
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = '52548f7cb3d2e599c213bb22ad92da937ede6f69'
PROJECT = Path('secondproject')


def git(*args):
    return subprocess.check_output(['git', *args]).decode().strip()


def build(output):
    changed = git('diff', '--name-only', '--no-renames', BASE, 'HEAD', '--', 'requirements.txt',
                  ':(glob)**/migrations/**', ':(glob)**/models.py',
                  'secondproject/secondproject/settings.py')
    if changed:
        raise SystemExit('Manual production review required for changes to:\n' + changed)
    files = []
    for name in git('ls-files', '-z', '--', str(PROJECT)).strip('\0').split('\0'):
        path = Path(name)
        if path.is_symlink() or not path.is_file():
            raise ValueError('Unexpected tracked path')
        if PROJECT / 'newapp/static' in path.parents:
            continue  # included below via collectstatic
        if path.suffix not in ('.py', '.html'):
            raise ValueError('Unexpected source file: ' + name)
        files.append(path)
    static = PROJECT / 'staticfiles'
    if not (static / 'css/style.css').is_file():
        raise ValueError('Run collectstatic first')
    files.extend(sorted(p for p in static.rglob('*') if p.is_file()))
    if sum(p.stat().st_size for p in files) > 32 * 1024**2:
        raise ValueError('Expanded release exceeds 32 MiB')
    with zipfile.ZipFile(output, 'w') as package:
        for path in files:
            if path.is_symlink():
                raise ValueError('Symlink in package')
            entry = zipfile.ZipInfo(path.relative_to(PROJECT).as_posix())
            package.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    if output.stat().st_size > 24 * 1024**2:
        raise ValueError('Archive exceeds 24 MiB')
    print('Packaged', len(files), 'files in', output.stat().st_size, 'bytes')


if __name__ == '__main__':
    build(Path(sys.argv[1]))
