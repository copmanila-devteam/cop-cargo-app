# Working on the Operations Intelligence frontend

React 18 + TypeScript (`.tsx` for components, `.ts` for logic), built with Vite.

## Run it

```bash
npm ci
npm run dev          # local dev server; /ops-reports/api/* needs the Django server running
npm run typecheck    # type-check (the build runs this too)
npm run build        # writes dist/ — then copy it into the portal (see ../README.md)
```

## Where things live

```
src/
  main.tsx            Loads the records from the API, shows the skeleton, then <App/>
  App.tsx             Page frame: header, filters, export, current page
  routes.ts           ★ Page registry — titles, sidebar, Admin-only flags
  components/         Reusable pieces (Sidebar, Filters, charts, tables, Skeleton…)
  pages/              One file per page; layout only
  lib/                Plain TypeScript, no React
    api.ts            Calls the Django API; VIEWER = the signed-in user
    dataset.ts        Turns API records into Trip rows and periods
    metrics.ts        Totals, comparisons, flags
    email.ts          Builds the management email
    xlsxio.ts         Excel export / upload
    format.ts         Dates and money
    types.ts          Shared types, including the View list
  data/
    releases.ts       ★ Release notes content
  state/ReportsContext.tsx   Filters, period, navigation (URL #hash)
```

Rule of thumb: calculations go in `lib/`, text content in `data/`, layout in `pages/` and `components/`.

## Common changes

**Add a release note** — edit `src/data/releases.ts`. Add a new object at the top with the next
version (minor for features, patch for fixes), the date the changes were applied, and one
plain-language line per change, written from the commit messages.

**Add a page**
1. Create `src/pages/MyPage.tsx` exporting `function MyPage()`.
2. Add `'mypage'` to `View` and `VIEWS` in `src/lib/types.ts`.
3. Add an entry to `ROUTES` in `src/routes.ts`. The build fails until every View has one.

**Make a page Admin-only** — set `adminOnly: true` in `routes.ts`. If it shows data the server must
protect, also check `viewer.can_settings` in the Django view (see `users_api` in `../views.py`).

**Change a number or rule** — find it in `lib/metrics.ts`; the cards and tables read from there.

**Change the email wording** — `lib/email.ts` (`buildManagementEmail`).

## Conventions

- Named exports, one component per concept, props typed with an `interface`.
- No `any`; `npm run typecheck` must pass with `strict` on.
- Keep `lib/` free of React so it can be unit-tested.
