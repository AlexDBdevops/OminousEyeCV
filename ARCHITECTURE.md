# OminousEyeCV · How it works

Alejandro Díaz Benjumea's web CV: **https://alejandro-diaz-benjumea.pages.dev**

Static site generator in Go, published on Cloudflare Pages, with infrastructure in Terraform (state in HCP Terraform) and CI/CD in GitHub Actions. Hosting cost: 0.

## 1. Repository structure

```
content/content.json         ← all text: experience, certifications, projects, skill levels, “how it’s built”
templates/index.html.tmpl    ← page HTML structure
templates/404.html.tmpl      ← the 404 page
static/style.css             ← design
static/app.js                ← language, tabs, skill bars and eye position on scroll
static/pcb.js                ← background: circuit board traces falling like Matrix code
static/machine.js            ← 3D eye with three.js (compiled; source in tools/machine)
static/headers.txt           ← security headers (_headers template)
static/icons/*.svg           ← technology icons (Simple Icons CC0, Devicon MIT and custom)
static/fonts/                ← self-hosted fonts (Rakkas, Atkinson Hyperlegible Next, OFL)
static/assets/projects/      ← preview videos (WebM/MP4) and WebP posters for the Projects section
tools/previews/opencode.py    ← captures the real OpenCode TUI (tmux + local simulated provider) and encodes the plugin videos
tools/previews/render.py      ← frames and encodes the AiRust video from real app screens (Pillow + ffmpeg)
main.go                      ← generator: coordinates the build and writes dist/
content.go                   ← content.json types and loading
render.go                    ← HTML template, helpers and inline icons
seam.go                      ← section breaks (stitched wounds in SVG) and cut titles
headers.go                   ← CSP script hashes and _headers
generator_test.go            ← generator tests (go test ./...)
tools/serve.js               ← serves dist/ with the real _headers and a real 404, like Pages
tools/render-assets.js       ← og.jpg (CI, into dist/); eye.webp and favicons (by hand, into static/)
tools/machine/               ← eye source; `npm run build` generates static/machine.js
tools/deploy/                ← Wrangler pinned to an exact version (package.json + package-lock.json)
docs/                        ← bug-fix video
VERSION                      ← release version (v3, v3.1, v3.1.1…)
LICENSE                      ← MIT (OFL fonts, CC0/MIT icons)
infra/main.tf                ← Terraform: Cloudflare Pages project
infra/.terraform.lock.hcl    ← exact provider versions and checksums
.github/workflows/deploy.yml ← CI/CD (calls the reusable workflows)
.github/workflows/cleanup.yml← removes old Pages deployments
.github/workflows/tag.yml    ← creates a version tag and release when VERSION changes on main
.github/dependabot.yml       ← automatic dependency updates
```

Content is separate from design: to change text or a percentage, edit only `content.json`; colours are the variables at the top of `style.css`.

## 2. The generator (`main.go` and related files)

`go run .` does the following:

1. Reads `content.json`, with each text in English and Spanish. Unknown keys are an error, so a typo cannot leave an empty text.
2. Copies `style.css`, `app.js`, `pcb.js`, `machine.js` and the project previews to `dist/assets/` with a hash of their content in the name (`app.3998e6de16.js`), rewriting the imports of `app.js` and the project paths in the page. They are cached for a year: a new version is a new name.
3. Fills the HTML template twice: `index.html` (opens in English) and `es/index.html` (opens in Spanish), each with its canonical URL, `hreflang` links and schema.org `Person` data. Each string is emitted in both languages (`data-lang="en"` and `data-lang="es"`). Icons are defined once in an SVG sprite and drawn with `<use>`.
4. Writes `404.html`, `robots.txt`, `sitemap.xml`, `.well-known/security.txt` (expires a year after each build), fonts, images and `_headers`.
5. Calculates the SHA-256 hash of every inline script and adds them to the Content-Security-Policy, so the browser runs only those scripts. There are no inline styles, so `style-src` is just `'self'`.

`go test ./...` runs the whole generator into a temporary folder and checks what would be published: every inline script is allowed by the CSP, there are no inline styles, every internal link and file exists, both languages are complete in every text, and the extra files are there.

The result is a static website: fixed files, no server or database.

## 3. In the browser (`app.js`)

- **Language:** the HTML includes both languages and CSS hides one according to `<html lang>`. The page opens in the saved choice, otherwise in the page's language (`/es/` is Spanish) or the browser's. The switch changes the text in place, remembers the choice and keeps the address (`/` or `/es/`) in step. Without JavaScript it is a link to the other page.
- **Loader:** shown for at least one second while the eye is built. `app.js` removes it after 4.5 s at most, and the inline script after 6 s even if `app.js` never runs, so the page can never be stuck behind it. Meanwhile the content is `inert`.
- **Eye (`machine.js`):** one fixed canvas behind the text. Geometry and textures (vessels, fibres, iris) are generated in the browser; no model or image needs to be downloaded. The eye follows the pointer, the pupil opens as the pointer approaches, and the muscles are recalculated each frame to stay attached to the globe. It is rendered only while the hero or Babylonia is on screen, and resolution is reduced if the device struggles.
- **Dial:** a steel ring around the eye, with one section per page area. It can be dragged or touched; the top section is selected. It shares state with the hero buttons and experience tabs (`choose` in `app.js`), which are the keyboard-accessible alternative.
- **Babylonia:** scroll position is the only state. It first takes the eye apart, then moves through the nine `Lab.Layers` pieces in the same order as `machine.js` (eyelid to optic nerve). Selecting a card or eye part scrolls to its position. On narrow screens the scroll track is taller and the part buttons have larger touch targets.
- **Projects:** one row per project (heading, tagline and status beside a wide video; stacked on phones), each with a muted, self-hosted preview video and its poster. The plugin videos are captured from the real OpenCode TUI: `tools/previews/opencode.py` runs OpenCode in tmux with an isolated HOME, the two plugins and a local simulated provider (demo task texts, no quota spent) and turns the panes into frames. The AiRust one alternates real screens of the app (`tools/previews/airust/`, taken with its own `--captura` scene mode) with a simulated TV (pairing code and secure connection, screen mirroring, and 2, 4 and 8 extra desktops tiled as the app lays them out, each with simulated apps) by `tools/previews/render.py`. `app.js` plays a video only while at least 30% of it is on screen; with reduced motion the videos are paused, not looped, and keep their controls.
- **Without WebGL, with data saving enabled, or if the graphics driver fails:** `eye.webp` is shown and the pieces become a list. The reason is stored in `<html data-no3d>`. With reduced motion enabled, nothing moves on its own, but the eye still responds to pointer and scroll.
- **Background (`pcb.js`):** two canvases. One contains the traces, drawn once (at most 1.5× resolution), and moves more slowly than the text; the other holds pulses that advance with scrolling and, when motion is allowed, move on their own too. With reduced motion there is no parallax. It is redrawn only when the window stops resizing. The random seed is fixed. Sections are transparent and the eye canvas is clipped to its own section.
- **Printing:** a print stylesheet turns the page into a CV of a few pages, with Babylonia marked as a personal project and the Projects section shown as text without videos. No PDF is published.
- **Skill bars:** fill with animation when they enter the viewport.
- **Footer:** actual build commit and date.

## 4. Infrastructure (`infra/main.tf`)

Terraform manages the Cloudflare Pages project `alejandro-diaz-benjumea` (which provides the `.pages.dev` domain). State is stored in HCP Terraform, workspace `ominous-eye-cv`, in **Local** execution mode: Terraform runs in GitHub Actions and HCP only stores and locks state. Renaming the project in Terraform replaces it (deletes the old project and creates a new one).

**Terraform vs HCP Terraform:** Terraform compares the code with what exists in Cloudflare and applies changes. HCP Terraform is the service that stores the state file remotely, locks it during each run and keeps its history.

## 5. CI/CD (`.github/workflows/deploy.yml`)

The steps are reusable workflows (`.github/workflows/reusable-*.yml`), shared with my other repositories. Runs on every push (to `main` or another branch), or manually (Actions → deploy → Run workflow). Merging a pull request into `main` is all it takes: Terraform apply, the production deploy, the release tag and the removal of the merged branch follow on their own. Jobs:

1. **audit** (`workflows-audit.yml`): `zizmor` (security: injection, permissions, unpinned actions) and `actionlint` (correctness and shellcheck) on the workflows.
2. **test** (`go.yml`): `gofmt`, `go vet`, `go test -race` with coverage, and `govulncheck`.
3. **build** (in this repository, **without secrets**): decides whether the push touches the site; rebuilds `static/machine.js` from `tools/machine` and fails if it differs from the committed one; `go run .`; serves `dist/` with its real headers (`tools/serve.js`), opens it in headless Chrome and renders `og.jpg` (`tools/render-assets.js`). If the page throws an error or the CSP blocks anything, the job fails. Uploads `dist/` as an artifact.
4. **deploy** (`cloudflare-pages.yml`), only if the three jobs above pass. It runs in the GitHub environment `production` on `main` and `preview` elsewhere. Each token is only in the step that uses it. Terraform (exact version, providers from `.terraform.lock.hcl` in read-only mode): `plan` on other branches, `apply` on `main`. Wrangler is installed from its lockfile with `--ignore-scripts` and uploads the artifact: to production on `main`, to `<branch>.alejandro-diaz-benjumea.pages.dev` elsewhere. On `main` it also deploys the `www` branch, which only redirects (Pages treats the `www.` prefix as a branch name).
5. **prune-branch**: on `main`, once production is deployed successfully, it deletes the branch of the merged pull request (it has been tested in production). If the deploy fails, the branch stays to fix it. This is the only job allowed to write to the repository.
6. **cleanup** (`cleanup.yml` → `cloudflare-pages-cleanup.yml`): after each deployment, branch deletion or manual run, removes surplus deployments through the Cloudflare API. It keeps the three latest production deployments (for rollback), the latest `www` deployment and one deployment for every branch that still exists.

Versioning: milestones are marked by changing `VERSION` on `main`; the `tag` workflow creates the tag and a GitHub release with that version's section of `CHANGELOG.md`. Small changes (a skill, a level, a sentence) increment the last digit (v3.2 → v3.2.1); larger changes increment the middle one (v3.2 → v3.3). Only changes to the site get a version. A push that only changes paths excluded by “Detect site changes” in `deploy.yml` (documentation, `VERSION`, `LICENSE`, `docs/`, `.gitignore`, Dependabot, the `tag`/`cleanup` workflows) is checked but not deployed.

**Rollback:** Cloudflare keeps the three latest production deployments. In the dashboard (Workers & Pages → alejandro-diaz-benjumea → Deployments) choose an earlier one → *Rollback to this deployment*; it is instant and needs no build. Then fix forward with `git revert <commit>` on `main`, so the code and the live site agree again.

GitHub configuration (Settings → Secrets and variables → Actions):

| Type | Name | Purpose |
|---|---|---|
| Secret | `CLOUDFLARE_API_TOKEN` | Token with Cloudflare Pages: Edit permission only |
| Secret | `TF_API_TOKEN` | HCP Terraform token for state |
| Environment | `production` | Deployment branch rule: only `main`. Holds its own copies of both secrets, which take precedence and never reach other branches |
| Environment | `preview` | Any branch |
| Variable | `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account ID |
| Variable | `TF_CLOUD_ORGANIZATION` | HCP Terraform organization |

## 6. Security

- Headers: CSP without any `unsafe-inline` (script hashes calculated at build time, no inline styles), HSTS, `X-Frame-Options: DENY`, COOP/COEP/CORP, `Permissions-Policy` (no camera, microphone, location or payments), `nosniff`, `no-referrer`. Tested on the real page in CI.
- `security.txt` (RFC 9116) with contact and expiry; a real 404 instead of the home page for unknown paths.
- Workflow: actions pinned by SHA, read-only `GITHUB_TOKEN`, checkout without persisted credentials, timeouts, secrets per step, a build job without secrets, `npm --ignore-scripts`, and a `production` environment limited to `main`. `main` is protected: no force pushes or deletion, and the checks must pass.
- Credentials are kept out of the code and have minimum permissions.
- Denial of service: Cloudflare filters DDoS attacks on all plans and static traffic is not billed, so an attack does not generate a cost.

## 7. Dependabot

GitHub's integrated service, configured in `.github/dependabot.yml`. Every month it checks for updates to the actions used by the workflows, the Terraform provider, Wrangler (`tools/deploy`) and three.js/esbuild (`tools/machine`, which end up in the site), with a 7-day `cooldown`: it waits a week after a release before proposing it, reducing the chance of picking up a newly compromised version before it is detected. If updates are available, it opens a pull request. Its branch runs the workflow (formatting, tests and build; GitHub does not provide Dependabot with secrets, so there is no deployment), allowing the changes to be checked before merging. It never merges anything automatically.
