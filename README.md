# OminousEyeCV

[![deploy](https://github.com/AlexDBdevops/OminousEyeCV/actions/workflows/deploy.yml/badge.svg)](https://github.com/AlexDBdevops/OminousEyeCV/actions/workflows/deploy.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

My CV as a website: **https://alejandro-diaz-benjumea.pages.dev**

A bilingual (EN/ES) static site generated with Go, deployed to Cloudflare Pages with Terraform and GitHub Actions. Hosting cost: €0.

![The home page: the name and an eye of flesh and steel](https://alejandro-diaz-benjumea.pages.dev/og.jpg)

<sub>This picture is the live preview image of the site: CI renders it from the real page on every deploy, so it never goes out of date.</sub>

## How it works

```mermaid
flowchart LR
    push[git push<br/>to a branch] --> ci[GitHub Actions<br/>zizmor · actionlint · go test · govulncheck<br/>go run . → dist/ · preview image<br/>terraform plan · Wrangler]
    ci --> prev[(preview<br/>branch.alejandro-diaz-benjumea.pages.dev)]
    prev --> review{review}
    review -->|changes| push
    review -->|approved| merge[merge to main]
    merge --> cd[GitHub Actions<br/>same checks<br/>terraform apply · Wrangler]
    cd --> prod[(production<br/>alejandro-diaz-benjumea.pages.dev)]
```

- **Any other branch:** tests, build, `terraform plan` and a preview deploy on its own `<branch>.alejandro-diaz-benjumea.pages.dev` URL, no pull request needed.
- **Merge to `main`:** fully automatic from there: `terraform apply`, production deploy, the version tag and release, and once production is live, the merged branch and its preview are deleted.
- **The pipeline is reusable**: audit, Go checks, deploy, cleanup and releases are reusable workflows (`.github/workflows/reusable-*.yml`), shared with my other repositories. The build job never sees a secret; the deploy job gets the site as an artifact and each token only in the step that uses it, inside a GitHub environment (`production` only accepts `main`).
- **The real page is tested in a browser**: CI serves `dist/` with its real security headers, opens it in headless Chrome and renders the preview image (`og.jpg`). If the page throws an error or the CSP blocks anything, nothing is published.
- **Docs/maintenance-only changes** (README, architecture, changelog, `VERSION`, `LICENSE`, `docs/`, `.gitignore`, Dependabot, the tag/cleanup workflows) are checked but not deployed.
- **Cleanup:** after each deploy (and when a branch is deleted) previews of deleted branches and all but the last 3 production deployments are deleted.
- **Review:** I check the preview before merging, so nothing reaches `main` unseen.
- **Releases:** bump `VERSION` on `main` and the `tag` workflow creates the git tag and a GitHub release with that version's changelog. Small changes (a skill, a level, a wording) bump the last digit (v3.2 → v3.2.1); bigger ones bump the middle one (v3.2 → v3.3). Only changes to the site get a version.

## Stack and why

| Piece | Why |
|---|---|
| **Go** static generator (`html/template`, `embed`) | One binary, no runtime dependencies, output is plain files. |
| **three.js** | The eye is generated from code, so there is no 3D model to download. Bundled with esbuild and self-hosted. |
| **Cloudflare Pages** | Free static hosting with global CDN and DDoS protection included; static traffic is never billed. Chosen over AWS (S3 + CloudFront) for guaranteed zero cost. |
| **Terraform** + **HCP Terraform** | The Pages project is infrastructure as code; remote state with locking and history. |
| **GitHub Actions** | CI/CD from reusable workflows (`.github/workflows/reusable-*.yml`) with actions pinned by SHA, read-only token, no persisted credentials and secrets scoped per step. |
| **Dependabot** | Monthly PRs for actions, the Terraform provider, Wrangler and three.js/esbuild, only for versions out for at least 7 days, validated by the same pipeline. |

Security: strict Content-Security-Policy with no `unsafe-inline` at all (inline scripts allowed only by SHA-256 hashes computed at build time, no inline styles), HSTS, `X-Frame-Options: DENY`, COOP/COEP/CORP, Permissions-Policy, self-hosted fonts and icons, so the page makes no third-party requests. A real 404, `robots.txt`, `sitemap.xml` and an RFC 9116 `security.txt`. Credentials live outside the repo with minimum permissions and production tokens only reach `main`. Every tool the pipeline runs is pinned to an exact, checksummed version: Go, Node.js, Terraform (with a provider lock file), Wrangler, zizmor, actionlint. The committed 3D bundle is rebuilt in CI and must match byte for byte.

## Run locally

```sh
go run .                 # builds dist/
go test ./...            # generator tests, including the built site (links, CSP, both languages)
node tools/serve.js      # serves dist/ on :8099 with the real _headers, like Cloudflare Pages
cd tools/machine && npm ci && npm run build   # only after editing machine.js: rebuilds static/machine.js
node tools/render-assets.js site     # og.jpg into dist/ (needs headless Chrome, see the file)
node tools/render-assets.js static   # eye.webp and favicons into static/, to commit
```

## Layout

```
content/content.json     all text (EN/ES), experience, Babylonia (the homelab), projects, skills and levels
templates/               HTML templates (the page and the 404)
static/                  CSS, JS, icons, fonts, security headers template
static/pcb.js            the circuit board in the background
static/machine.js        built file: the 3D eye plus three.js (source in tools/machine)
static/assets/projects/  self-hosted preview videos and posters for the Projects section
tools/previews/          builds those videos: python3 tools/previews/opencode.py (plugins, real TUI) and python3 tools/previews/render.py (AiRust)
main.go                  build orchestration → dist/
content.go  render.go  seam.go  headers.go   generator pieces
generator_test.go        tests
infra/                   Terraform (Cloudflare Pages project)
.github/workflows/       deploy (CI/CD), cleanup and tag (releases), built on the reusable-*.yml workflows
tools/                   3D eye source (machine/), local server and asset rendering, pinned Wrangler (deploy/)
```

More detail (in Spanish) in [ARCHITECTURE.md](ARCHITECTURE.md); release notes in [CHANGELOG.md](CHANGELOG.md).

## Credits

- Built with [OpenCode](https://opencode.ai), which wrote much of the code under my direction and review.
- Icons: [Simple Icons](https://simpleicons.org) (CC0) and [Devicon](https://devicon.dev) (MIT).
- Fonts: Rakkas and Atkinson Hyperlegible Next (SIL OFL 1.1).
- 3D: [three.js](https://threejs.org) (MIT).

Licensed under [MIT](LICENSE).
