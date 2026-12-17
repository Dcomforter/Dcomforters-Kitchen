# PythonAnywhere release checklist

This is a separate Django/WSGI release. Leave the old checkout and its 37 local commits intact. A pull into that directory risks removing tracked SQLite files and uploads. Never publish its database history.

## Before cutover

1. Review the changes and approve publication separately. Check the dashboard quota before each staging step. The local clean source was about 19 MiB, collected assets 23 MiB, and test environment 74 MiB. Allow extra room for temporary files. Keep backups off the account.
2. Take a consistent SQLite backup with the SQLite backup API. Download that backup, the other SQLite file, uploaded media, both untracked migrations, the five local photos, the WSGI file and the unpublished Git history to private storage. Check that the backup opens and passes integrity_check. Never place a backup under a public URL. Keep the previous virtual environment available.
3. Compare the live 0018 and 0019 files with the release equivalents. Confirm the dependencies, field definitions and database schema agree. Do not fake, reverse or reapply migrations. Stop on disagreement.
4. Extract a clean source archive into a new private directory such as ~/kitchen-release. Avoid keeping the archive on the account. Create a separate environment using the same Python minor version as the Web tab. Install requirements with pip --no-cache-dir. Check the quota again.
5. Generate a new Django key in a private file outside the repository with mode 600. Set DJANGO_SECRET_KEY from that file in both the console and WSGI before importing Django. Leave DJANGO_DEBUG unset. The key change invalidates existing sessions. Review previously published credentials and database history separately.
6. Stage with KITCHEN_DB pointed at a private disposable database copy. Set KITCHEN_MEDIA to the private media directory. Run the following from the new secondproject directory with the new environment active.

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations newapp
python manage.py migrate --plan
python manage.py test
python manage.py collectstatic --noinput
```

Review any pending operations before applying them on the copy. Confirm the expected bookings, menu and order counts. The live database already records newapp migrations through 0019.

## Switch and rollback

Pause writes and take a fresh consistent backup before switching. Use the same data paths for the live console and WSGI. The following example assumes a private key file, the existing data location, a validated database with no pending schema changes, and an extracted release under ~/kitchen-release.

```python
import os
import sys
from pathlib import Path

home = Path('/home/Dcomforter')
live = home / 'Dcomforters-Kitchen' / 'secondproject'
if not (live / 'db.sqlite3').is_file():
    raise RuntimeError('Missing production database')
os.environ['KITCHEN_DB'] = str(live / 'db.sqlite3')
os.environ['KITCHEN_MEDIA'] = str(live / 'media')
os.environ['DJANGO_SECRET_KEY'] = (home / '.kitchen-secret').read_text().strip()
os.environ['DJANGO_SETTINGS_MODULE'] = 'secondproject.settings'
sys.path.insert(0, str(home / 'kitchen-release' / 'secondproject'))
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

Select the matching new virtual environment in the Web tab. WhiteNoise serves collected /static/ assets. Map /media/ only to the public uploads directory after checking its contents. Reload and check the homepage, photos, menu, cart, reservation form, admin and error log. Resume writes when verified.

To roll back, restore the saved WSGI configuration, paths, mappings and old environment, then reload. Keep the current database for a code-only rollback. Reconcile any newer orders before considering a database restore. Do not delete the old checkout while it holds live data.
