# OminousEyeCV · How it works

Alejandro Díaz Benjumea's web CV: **https://alejandro-diaz-benjumea.pages.dev**

Static site generator in Go, published on Cloudflare Pages, with infrastructure in Terraform (state in HCP Terraform) and CI/CD in GitHub Actions. Hosting cost: 0.

## 1. Repository structure

```
content/content.json         ← all text: experience, certifications, skill levels, “how it’s built”
templates/index.html.tmpl    ← page HTML structure
static/style.css             ← design
static/app.js                ← language, tabs, skill bars and eye position on scroll
static/pcb.js                ← background: circuit board traces falling like Matrix code
static/machine.js            ← 3D eye with three.js (compiled; source in tools/machine)
static/headers.txt           ← security headers (_headers template)
static/icons/*.svg           ← technology icons (Simple Icons CC0, Devicon MIT and custom)
static/fonts/                ← self-hosted fonts (Rakkas, Atkinson Hyperlegible Next, OFL)
main.go                      ← generator: coordinates the build and writes dist/
content.go                   ← content.json types and loading
render.go                    ← HTML template, helpers and inline icons
seam.go                      ← section breaks (stitched wounds in SVG) and cut titles
headers.go                   ← CSP script hashes and _headers
generator_test.go            ← generator tests (go test ./...)
tools/render-assets.js       ← og.png, eye.webp and favicons
tools/machine/               ← eye source; `npm run build` generates static/machine.js
tools/deploy/                ← Wrangler pinned to an exact version (package.json + package-lock.json)
tools/ci/                    ← zizmor (hashed requirements.txt) and govulncheck (go.mod) pinned versions
docs/                        ← GIF and README screenshot
VERSION                      ← release version (v3, v3.1, v3.1.1…)
LICENSE                      ← MIT (OFL fonts, CC0/MIT icons)
infra/main.tf                ← Terraform: Cloudflare Pages project
.github/workflows/deploy.yml ← CI/CD
.github/workflows/tag.yml    ← creates a version tag when VERSION changes on main
.github/dependabot.yml       ← automatic dependency updates
```

Content is separate from design: to change text or a percentage, edit only `content.json`; colours are the variables at the top of `style.css`.

## 2. The generator (`main.go` and related files)

`go run .` does the following:

1. Reads `content.json`, with each text in English and Spanish.
2. Fills the HTML template. Each string is emitted twice (`data-lang="en"` and `data-lang="es"`) and SVG icons are inlined.
3. Writes `index.html`, `style.css`, `app.js`, `machine.js` and `_headers` (security) to `dist/`.
4. Calculates the SHA-256 hash of the inline HTML script and adds it to the Content-Security-Policy, so the browser runs only that script and no injected scripts.

The result is a static website: fixed files, no server or database.

## 3. In the browser (`app.js`)

- **Language:** the HTML includes both languages and CSS hides one according to `<html lang>`. English is the default; the button switches languages and the browser remembers the choice.
- **Eye (`machine.js`):** one fixed canvas behind the text. Geometry and textures (vessels, fibres, iris) are generated in the browser; no model or image needs to be downloaded. The eye follows the pointer, the pupil opens as the pointer approaches, and the muscles are recalculated each frame to stay attached to the globe. It is rendered only while the hero or Babylonia is on screen, and resolution is reduced if the device struggles.
- **Dial:** a steel ring around the eye, with one section per page area. It can be dragged or touched; the top section is selected. It shares state with the hero buttons and experience tabs (`choose` in `app.js`), which are the keyboard-accessible alternative.
- **Babylonia:** scroll position is the only state. It first takes the eye apart, then moves through the nine `Lab.Layers` pieces in the same order as `machine.js` (eyelid to optic nerve). Selecting a card or eye part scrolls to its position.
- **Without WebGL, with data saving enabled, or if the graphics driver fails:** `eye.webp` is shown and the pieces become a list. The reason is stored in `<html data-no3d>`. With reduced motion enabled, nothing moves on its own, but the eye still responds to pointer and scroll.
- **Background (`pcb.js`):** two canvases. One contains the traces, drawn once, and moves more slowly than the text; the other holds pulses that advance with scrolling and, when motion is allowed, move on their own too. The random seed is fixed. Sections are transparent and the eye canvas is clipped to its own section.
- **Skill bars:** fill with animation when they enter the viewport.
- **Footer:** actual build commit and date.

## 4. Infrastructure (`infra/main.tf`)

Terraform manages the Cloudflare Pages project `alejandro-diaz-benjumea` (which provides the `.pages.dev` domain). State is stored in HCP Terraform, workspace `ominous-eye-cv`, in **Local** execution mode: Terraform runs in GitHub Actions and HCP only stores and locks state. Renaming the project in Terraform replaces it (deletes the old project and creates a new one).

**Terraform vs HCP Terraform:** Terraform compares the code with what exists in Cloudflare and applies changes. HCP Terraform is the service that stores the state file remotely, locks it during each run and keeps its history.

## 5. CI/CD (`.github/workflows/deploy.yml`)

Runs on every push (to `main` or another branch), or manually (Actions → deploy → Run workflow):

1. **Checkout and Go.**
2. **Quality:** `gofmt` (formatting), `go vet` and `go test`. If anything fails, the workflow stops and the site is unchanged.
   **Security:** `zizmor` audits workflows (injection, permissions, unpinned actions) and `govulncheck` checks for known vulnerabilities affecting the generator. Both tools have pinned versions and hashes in `tools/ci`.
3. **Build:** `go run .` generates `dist/`.
4. **Check credentials:** if a secret is missing, it only builds.
5. **Terraform init + fmt + validate.**
6. **Other branches:** `terraform plan` (shows proposed changes without applying them). **main:** `terraform apply`.
7. **Wrangler** (Cloudflare CLI) uploads `dist/` to Pages: to production on `main`, and to a branch-specific preview URL (`<branch>.alejandro-diaz-benjumea.pages.dev`) on any other branch. No pull request is needed.
8. **`www` redirect:** on `main`, a `www` branch containing only a `_redirects` file with a 301 to the primary address is also deployed, because Pages interprets the `www.` prefix as a branch name.
9. **Cleanup (`cleanup.yml`, called as the final job of `deploy.yml`):** after each deployment, branch deletion or manual run, `tools/cleanup-deployments.sh` uses the Cloudflare API to remove surplus deployments. It keeps the three latest production deployments (for rollback), the latest `www` deployment and one deployment for every branch that still exists. Deleting a test branch removes its preview automatically.

Versioning: milestones are marked by changing `VERSION` on `main`; the `tag` workflow creates the tag. Small changes (a skill, a level, a sentence) increment the last digit (v3.2 → v3.2.1); larger changes increment the middle one (v3.2 → v3.3). Only changes to the site get a version. A push to `main` deploys if it changes site code or infrastructure. If it changes only paths excluded by “Detect site changes” in `deploy.yml` (documentation, `VERSION`, `LICENSE`, `docs/`, `.gitignore`, Dependabot, the `tag`/`cleanup` workflows and certain helpers such as `tools/ci/` or `tools/render-assets.js`), tests run but no deployment occurs. `tools/machine/` and `tools/deploy/` do trigger deployment.

GitHub configuration (Settings → Secrets and variables → Actions):

| Type | Name | Purpose |
|---|---|---|
| Secret | `CLOUDFLARE_API_TOKEN` | Token with Cloudflare Pages: Edit permission only |
| Secret | `TF_API_TOKEN` | HCP Terraform token for state |
| Variable | `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account ID |
| Variable | `TF_CLOUD_ORGANIZATION` | HCP Terraform organization |

## 6. Security

- Headers: CSP without `unsafe-inline` for scripts (hash calculated at build time), HSTS, `X-Frame-Options: DENY`, COOP/CORP, `Permissions-Policy` (no camera, microphone, location or payments), `nosniff`, `no-referrer`.
- Workflow: actions pinned by SHA, read-only `GITHUB_TOKEN`, checkout without persisted credentials and a timeout.
- Credentials are kept out of the code and have minimum permissions.
- Denial of service: Cloudflare filters DDoS attacks on all plans and static traffic is not billed, so an attack does not generate a cost.

## 7. Dependabot

GitHub's integrated service, configured in `.github/dependabot.yml`. Every month it checks for updates to workflow actions, the Terraform provider, Wrangler (`tools/deploy`), zizmor and govulncheck (`tools/ci`), with a 7-day `cooldown`: it waits a week after a release before proposing it, reducing the chance of picking up a newly compromised version before it is detected. If updates are available, it opens a pull request. Its branch runs the workflow (formatting, tests and build; GitHub does not provide Dependabot with secrets, so there is no deployment), allowing the changes to be checked before merging. It never merges anything automatically.
