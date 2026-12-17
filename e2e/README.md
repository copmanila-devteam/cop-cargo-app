# Browser end-to-end tests

Signs in as Leader, Pastor, Cashier, Accounting, Operations and Admin and opens every page each role is given.
They use a throwaway test database, never `db.sqlite3`.

One-time setup:

    pip install -r requirements-final.txt -r requirements-e2e.txt
    playwright install chromium

Build the reports app and put it where Django serves it (repeat after frontend changes):

    cd ops_reports/frontend && npm ci && npm run build && cd ../..
    mkdir -p templates/ops_reports static/ops_reports/assets
    cp ops_reports/frontend/dist/index.html templates/ops_reports/index.html
    cp ops_reports/frontend/dist/assets/* static/ops_reports/assets/

Run everything (React, build, Django and browser tests) with a log and report in `test-reports/`:

    python run_all_tests.py

Run only the browser tests:

    python manage.py test e2e
