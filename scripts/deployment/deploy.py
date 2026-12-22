"""Publish a validated release and revert the selector if live checks fail."""
import hashlib
import json
import os
import secrets
import sys
import time
from http.client import HTTPSConnection
from pathlib import Path

DOMAIN = 'dcomforter.pythonanywhere.com'
ROOT = '/home/Dcomforter/.kitchen-deploy/'
WSGI = '/var/www/dcomforter_pythonanywhere_com_wsgi.py'
ORIGINAL = '5ce1bd6377efa7167409f4499a176cfc1f79ba32ae74fb550a328a014247c1db'
BACKUP = ROOT + 'original-wsgi.txt'
ACTIVE = ROOT + 'active.json'
LEGACY = '52548f7cb3d2e599c213bb22ad92da937ede6f69'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def api(method, path, data=None, expected=(200,)):
    headers = {'Authorization': 'Token ' + os.environ['PA_TOKEN'].strip()}
    if data is not None:
        boundary = secrets.token_hex(24)
        headers['Content-Type'] = 'multipart/form-data; boundary=' + boundary
        data = (f'--{boundary}\r\nContent-Disposition: form-data; name="content"; '
                'filename="file"\r\n\r\n').encode() + data + f'\r\n--{boundary}--\r\n'.encode()
    c = HTTPSConnection('www.pythonanywhere.com', timeout=90)
    try:
        c.request(method, '/api/v0/user/Dcomforter/' + path, data, headers)
        r = c.getresponse()
        if r.status not in expected:
            raise RuntimeError(f'{method} {path} HTTP {r.status}')
        return None if r.status == 404 else r.read()
    finally:
        c.close()


def read(path):
    return api('GET', 'files/path' + path, expected=(200, 404))


def write(path, data):
    api('POST', 'files/path' + path, data, (200, 201))
    if read(path) != data:
        raise RuntimeError('Readback mismatch: ' + path)


def remove(path):
    api('DELETE', 'files/path' + path, expected=(204, 404))
    if read(path) is not None:
        raise RuntimeError('Cleanup failed: ' + path)


def render(original):
    if digest(original) != ORIGINAL:
        raise RuntimeError('Unexpected original WSGI configuration')
    line = b"sys.path.insert(0, str(home / 'kitchen-release' / 'secondproject'))"
    if original.count(line) != 1:
        raise RuntimeError('Unexpected import path')
    loader = Path(__file__).with_name('bootstrap.py').read_bytes()
    result = original.replace(line, loader) + b'''

_django_app = application

def application(environ, start_response):
    def identify(status, headers, exc_info=None):
        headers.append(('X-Kitchen-Release', _kitchen_release.name))
        return start_response(status, headers, exc_info)
    return _django_app(environ, identify)
'''
    compile(result, WSGI, 'exec')
    return result


def health(revision):
    for path in ('/', '/kitchen/', '/reservation/', '/static/css/style.css'):
        c = HTTPSConnection(DOMAIN, timeout=10)
        try:
            c.request('GET', path + '?check=' + secrets.token_hex(8))
            r = c.getresponse()
            if r.status != 200 or r.getheader('X-Kitchen-Release') != revision or not r.read():
                raise RuntimeError(f'Health check failed on {path} (HTTP {r.status})')
        finally:
            c.close()
    print('Verified four HTTPS responses for', revision or 'original WSGI', flush=True)


def reload_and_verify(revision):
    api('POST', 'webapps/' + DOMAIN + '/reload/', expected=(200, 202))
    for attempt in range(10):
        time.sleep(4)
        try:
            health(revision)
            return
        except (OSError, RuntimeError) as error:
            if attempt == 9:
                raise
            print(error, flush=True)


def deploy(package, revision):
    current = read(WSGI)
    first = current is not None and digest(current) == ORIGINAL
    original = current if first else read(BACKUP)
    configured = render(original)
    old = read(ACTIVE)
    if first:
        if old is not None or read(BACKUP) not in (None, original):
            raise RuntimeError('Inspect existing deployment state before initialization')
        previous = None
    else:
        if current != configured:
            raise RuntimeError('WSGI drift detected. Review before changing the loader.')
        previous = json.loads(old)['revision']
    health(previous)
    if previous == revision:
        print('Already active')
        return
    if first:
        write(BACKUP, original)
    else:
        write(ROOT + 'previous.json', old)
    archive = ROOT + revision + '.zip'
    manifest = json.dumps(dict(revision=revision, sha256=digest(package),
                               previous=previous or LEGACY)).encode()
    if read(archive) is not None:
        raise RuntimeError('Inspect existing archive before retrying')
    try:
        write(archive, package)
        print('Verified uploaded archive', digest(package), flush=True)
        try:
            write(ACTIVE, manifest)
            if first:
                write(WSGI, configured)
            reload_and_verify(revision)
        except BaseException:
            print('Activation failed, restoring previous configuration', flush=True)
            if first:
                write(WSGI, original)
                remove(ACTIVE)
            else:
                write(ACTIVE, old)
            reload_and_verify(previous)
            print('Rollback verified')
            raise
    finally:
        remove(archive)


if __name__ == '__main__':
    deploy(Path(sys.argv[1]).read_bytes(), os.environ['GITHUB_SHA'])
