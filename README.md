# [Dcomforters' Kitchen](https://dcomforter.pythonanywhere.com)

![Dcomforters' Kitchen Logo](secondproject/newapp/static/img/DK_logo.png)

Dcomforters' Kitchen is a dynamic web application built with Django, offering a platform for managing, exploring, and reserving a table at an African Restaurant serving a variety of delightful menus. Whether you are a Full Stack, BackEnd or FrontEnd Developer, this project provides an opportunity to see how all these are put together to design this dynamic application.

## Features

- **Menu Management:** Create, edit, and delete your menus with ease.
- **User Management:** Create, edit, delete and add users to groups.
- **Menu Exploration:** Discover a variety of menus served by the restaurant.
- **Table Reservation:** Reserve a table for you and your family, and enjoy special offers.

## Run locally

Use a separate virtual environment. The compatibility build was tested on Python 3.8.20 with Django 4.2.30. Plan a supported runtime upgrade before long-term public use.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
export DJANGO_DEBUG=1
cd secondproject
python manage.py migrate
python manage.py test
python manage.py runserver
```

A fresh database starts empty. Use `python manage.py createsuperuser` and sign in to /admin/ to add dishes, set featured items, and print selected orders. Users printing tickets need staff status and permission to view orders.

## Continuous integration

[Django CI](.github/workflows/ci.yml) runs on pull requests targeting `main` and pushes to `main`. It checks dependencies and Django settings, detects missing migrations, applies migrations to a fresh SQLite database, collects static files and runs the tests on Python 3.8.20.

Each run generates a temporary Django secret key. Pull requests run checks only. After a push to `main` passes CI, a separate job deploys the tested package to PythonAnywhere. Both jobs have read-only repository permissions. Only the deployment step receives the PythonAnywhere token. The deployment check reports the expected HSTS warnings W005 and W021 described in the release checklist.

## PythonAnywhere release

Read [the deployment and recovery guide](PYTHONANYWHERE.md) before changing dependencies, models, migrations, settings or the WSGI loader. Keep database files, uploaded media, generated static files and secrets outside version control.
