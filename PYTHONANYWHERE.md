# PythonAnywhere deployment and recovery

## Automatic code releases

Every push to `main`, including a merged pull request, can update production. Review workflow and deployment script changes as carefully as application code. Pull requests build and test the package without uploading to PythonAnywhere. Only trusted pushes to `main` should have access to `PYTHONANYWHERE_API_TOKEN`.

Django CI builds a ZIP of tracked Python and HTML files plus collected static assets. A separate serialized job checks that the commit is still the tip of `main`, verifies the existing site, uploads the archive and checks the downloaded bytes. It updates the private selector, requests a reload, then verifies the homepage, menu, reservation form and stylesheet over HTTPS. Each must return 200, a nonempty body and the expected `X-Kitchen-Release` commit. The single worker may briefly interrupt requests during reload.

The original WSGI file was backed up under `~/.kitchen-deploy/original-wsgi.txt` during initialization. The installed loader reads `~/.kitchen-deploy/active.json` at startup and verifies the archive before extracting it to a new directory named for the commit. It keeps the prior release when activating the next one. The workflow removes the uploaded ZIP after use. The old `~/kitchen-release` directory, live data, virtualenv and secrets remain separate.

Check disk usage on the dashboard regularly and before staging larger releases. The API does not report remaining quota. Allow for two extracted releases, a temporary ZIP and growth of live data. The build caps expanded size at 32 MiB and compressed size at 24 MiB. The free application still needs periodic renewal.

## Changes requiring manual coordination

The package check compares dependencies, models, migrations and Django settings with production baseline `52548f7`. It blocks changes until a maintainer validates and provisions the corresponding environment or schema and updates the baseline in `scripts/deployment/package_release.py` as part of the reviewed cutover. The workflow never runs migrations against production. Changing the loader also requires a coordinated WSGI update because the deployer checks the installed file byte for byte. Keep the WSGI backup private.

## Recovery

A failed activation attempts to restore the earlier selector and reload. Initial setup restores the original WSGI instead. Check the deployment job for confirmation. Interrupted runners, API outages and failed rollback requests may require manual recovery.

1. Pause new pushes. In the PythonAnywhere console, check `~/.kitchen-deploy/active.json` and `previous.json` against the last successful deployment log. Verify the chosen release directory exists and its `.verified` file matches the manifest checksum. Before the second successful deployment the original WSGI is also available as a fallback.
2. For a known good previous release, copy the verified previous manifest to a temporary file beside `active.json` and rename it over `active.json`. For the original release, restore the saved WSGI through the Web tab after checking that the legacy release and environment are intact. Reconcile the selector before attempting further automated deployments.
3. Reload in the Web tab. Check the four URLs above, the release header (absent on the original WSGI) and error log. Review any leftover ZIP against the failed run before removing it. Preserve the live database and media throughout.
4. Revert the faulty code through a reviewed PR before resuming releases. If rolling back after a schema change, use the separate database recovery plan below.

## Original migration and cutover checklist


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

## HTTPS rollout

Keep DJANGO_DEBUG unset on PythonAnywhere. Both session and CSRF cookies require HTTPS. Set environment variables before importing Django in WSGI and use the same values for console checks.

1. Enable Force HTTPS on the Web tab to cover platform-served media as well as Django pages. Verify HTTP redirects to the same HTTPS path and an HTTPS request succeeds without a loop.
2. For the first cutover set DJANGO_HSTS_SECONDS=0 until HTTPS works end to end. The default Django redirect is enabled. If the platform already enforces HTTPS and Django causes a redirect loop, set DJANGO_SSL_REDIRECT=0 only after verifying platform enforcement. Do not trust arbitrary forwarded headers.
3. After verification, remove the HSTS override and reload. Confirm Strict-Transport-Security has max-age=300 on HTTPS. Subdomains and preload stay disabled intentionally. Django may report W005 and W021. A zero duration omits the header, so previously cached policies remain until expiry.
4. Run python manage.py check --deploy. Expect W004 while HSTS is disabled and W008 when relying on platform redirects alone. Confirm administrator sign-in, cart updates and reservations over HTTPS.

For local HTTP only, set DJANGO_DEBUG=1. This disables secure-only cookies, redirects and HSTS in development.
