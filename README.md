# Querious Intel V2 — WOMP Paladin risk map

Original interactive map for 95 Querious systems. This version adds an unattended
collector and automatic hosting. No EVE login, zKillboard key, database, credit card
or always-on PC is needed for the recommended public GitHub Free setup.

**Important:** the repository and website will be public, including the public intel
and the derived risk scores. Do not put private alliance intel or credentials into
this repository. It is not an alliance-authenticated website.

## Deploy (Windows-friendly, no code to write)

1. Create or sign into a free account at https://github.com/.
2. Download GitHub Desktop from https://desktop.github.com/ and sign in.
3. In Desktop, choose **File → New repository**. Name it `querious-intel`;
   select a folder where the repository should live; create it.
4. Extract the ZIP into a temporary folder. Copy every extracted item into the
   newly created repository folder (including `.github`, `.gitignore`,
   `collector`, `public`, `state`, `tests` and this README).
   Do not nest them inside another folder. The root must contain
   `.github/workflows/update.yml`. In Windows Explorer, enable hidden items if
   needed. GitHub Desktop should show the changes.
5. Commit the files on the default branch (usually main). Click **Publish
   repository**, UNTICK **Keep this code private**, and publish.
6. On GitHub.com, open your new repository, then **Settings → Pages**.
   Under **Build and deployment → Source**, choose **GitHub Actions**.
7. Open **Actions → Collect intel and publish → Run workflow → Run workflow**.
   Use the default branch. If GitHub asks to enable Actions, do so. If the
   deployment is waiting for environment approval, open the run and approve it.
8. Check that both the collect and deploy jobs succeed. The site's address
   appears on the deployment and at Settings → Pages:
   https://YOUR-GITHUB-USERNAME.github.io/querious-intel/

The collector runs automatically at UTC minutes 07, 22, 37 and 52 of each hour.
GitHub's scheduler is best-effort: delays and skipped runs can happen. The first
24 fully collected hourly ESI windows normally take roughly a day of collection,
and gaps may extend this. Monthly data can appear on the first successful scan.
No need to keep Desktop or your PC running after the first deployment.

### Alternative using Git, if installed

Create an empty public repository on GitHub called querious-intel, then from
the extracted folder:

```bash
git init -b main
git add .
git commit -m "Querious Intel V2"
git remote add origin https://github.com/YOUR-GITHUB-USERNAME/querious-intel.git
git push -u origin main
```

Continue from step 6 above. Authenticate using GitHub's normal sign-in flow.
A separate Cloudflare Pages site is unnecessary; the collector uses public
GitHub standard hosted runners to avoid Worker CPU limits.

## What the app does

- ESI: polls jumps and system kills; keeps 96 recent hourly buckets per endpoint
  and deduplicates cache responses using the Last-Modified source hour. An
  absent system is zero only within an otherwise valid hourly payload. A missed
  hour is never zero-filled. Both source series must have 24 consecutive buckets
  in common for a new full regional snapshot.
- zKillboard: searches WOMP *victim* losses, alliance 99010468, Querious region
  10000050, across all calendar months intersecting a rolling 30 days. The
  window ends five minutes before scan start due to API withholding. Traverses
  pages (up to documented page cap), deduplicates killmail IDs and verifies exact
  victim alliance, system and timestamps. Refreshes at most hourly; honors
  Retry-After. Counts publicly reported killmails (including deployables etc.),
  not confirmed PvE kills or necessarily ship hulls. Late reports and changing
  pages can affect coverage; future scans correct them. Unreported kills cannot
  be counted. No private EVE tokens are required.
- Per-system: traffic, NPC kills, ship/pod kills, WOMP reports, Paladin and three
  other standard marauder counts, NPC-only reports, reported ISK and up to eight
  report links with Paladin/marauder priority. Other ship IDs link to killmails.
- Preserves V1's map, gate links, focus on RF-CN3 and VT-G2P, search, filters,
  selection, sortable risk register and CSV export.
- Risk combines 65% of original traffic/adjacent activity/exit heuristic and
  35% monthly report pressure when both datasets are current. Otherwise the
  map clearly labels traffic-only scoring. This is not an estimated probability
  of dying. Ratting time, hostile intel, wormholes, alliances and docking
  access are not included. NPC kills are an activity proxy, not site availability.
- Sovereignty and network geometry remain the 26 December 2026 snapshot.
  Refresh sovereignty manually if ownership changes.
- The map reloads its published JSON every five minutes and on manual Refresh.
  The button does not launch additional upstream API queries.

## First-run and failure handling

If no live source data exist, the map shows the original historical snapshot
(26 December 2026, 01:09 UTC), conspicuously marked historical. Coverage tiles
show collected hours and source timestamps. If an API fails, the previous
successful data are retained. A completed query returning no reported losses is
different from a failed query. A 24-hour ESI window older than 3 hours or monthly
window older than 6 hours will not qualify for combined risk scoring.

Open **Actions** to inspect runs and collector logs. If there is no successful
deployment, check that Pages source is GitHub Actions, GitHub Actions is
enabled, the repo is public, and that the repo allows workflow write access
(Settings → Actions → General → Workflow permissions, where policy permits).
The workflow already explicitly requests contents: write, pages: write and
id-token: write. Branch protection must permit its state commits.
On HTTP rate limiting or a blocked response, wait for the next scheduled run;
do not repeatedly force scans. If GitHub pauses scheduled workflows after
inactivity, re-enable them under Actions.

## Files and verification

- `public/index.html`: self-contained map UI.
- `public/live.json`: generated compact data served to visitors.
- `collector/update.py`: standards-library-only Python scheduled collector.
- `collector/topology.json`: original map topology and baseline.
- `state/collector.json`: persisted collector history and last good data.
- `.github/workflows/update.yml`: tests, collect, commit data, publish.
- `tests/`: offline Python and JavaScript logic checks.

Offline tests: run `python -m unittest discover -s tests -v` and
`node tests/ui-test.cjs` from the root. To inspect the map locally run
`python -m http.server 8000 --directory public` and visit
http://localhost:8000/ (not required for deployment).

The collector and JavaScript logic were tested against synthetic fixtures. The
actual remote API requests and GitHub Pages deployment could not be verified
from the authoring environment. The first deployment is the integration test;
check Actions logs and the freshness strip. Browser visual rendering was not
independently verified for this update.

Sources: https://zkillboard.com/api/docs/ • https://developers.eveonline.com/
• https://evemaps.dotlan.net/map/Querious •
https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site
