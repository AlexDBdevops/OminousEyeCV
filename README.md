# OminousEyeCV

[![deploy](https://github.com/AlexDBdevops/OminousEyeCV/actions/workflows/deploy.yml/badge.svg)](https://github.com/AlexDBdevops/OminousEyeCV/actions/workflows/deploy.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

My CV as a website: **https://alejandro-diaz-benjumea.pages.dev**

A bilingual (EN/ES) static site generated with Go, deployed to Cloudflare Pages with Terraform and GitHub Actions. Hosting cost: €0.

![The eye of flesh and steel on the home page](docs/screenshot.png)

## How it works

```mermaid
flowchart LR
    push[git push<br/>to a branch] --> ci[GitHub Actions<br/>gofmt · go vet · go test<br/>go run . → dist/<br/>terraform plan · Wrangler]
    ci --> prev[(preview<br/>branch.alejandro-diaz-benjumea.pages.dev)]
    prev --> review{review}
    review -->|changes| push
    review -->|approved| merge[merge to main]
    merge --> cd[GitHub Actions<br/>same checks<br/>terraform apply · Wrangler]
    cd --> prod[(production<br/>alejandro-diaz-benjumea.pages.dev)]
```

- **Any other branch:** tests, build, `terraform plan` and a preview deploy on its own `<branch>.alejandro-diaz-benjumea.pages.dev` URL, no pull request needed.
- **Merge to `main`:** `terraform apply` and production deploy.
- **Docs/maintenance-only changes** (README, architecture, changelog, `VERSION`, `LICENSE`, `docs/`, `.gitignore`, Dependabot, the tag/cleanup workflows, and selected helpers such as `tools/ci/`, `tools/render-assets.js` and `tools/cleanup-deployments.sh`) are tested but not deployed. Changes to `tools/machine/` or `tools/deploy/` do affect the site/build and do trigger deployment.
- **Cleanup:** after each deploy (and when a branch is deleted) previews of deleted branches and all but the last 3 production deployments are deleted (`tools/cleanup-deployments.sh`).
- **Review:** I check the preview before merging, so nothing reaches `main` unseen.
- **Releases:** bump `VERSION` on `main` and the `tag` workflow creates the git tag. Small changes (a skill, a level, a wording) bump the last digit (v3.2 → v3.2.1); bigger ones bump the middle one (v3.2 → v3.3). Only changes to the site get a version.

## Stack and why

| Piece | Why |
|---|---|
| **Go** static generator (`html/template`, `embed`) | One binary, no runtime dependencies, output is plain files. |
| **three.js** | The eye is generated from code, so there is no 3D model to download. Bundled with esbuild and self-hosted. |
| **Cloudflare Pages** | Free static hosting with global CDN and DDoS protection included; static traffic is never billed. Chosen over AWS (S3 + CloudFront) for guaranteed zero cost. |
| **Terraform** + **HCP Terraform** | The Pages project is infrastructure as code; remote state with locking and history. |
| **GitHub Actions** | CI/CD with actions pinned by SHA, read-only token and no persisted credentials. |
| **Dependabot** | Monthly PRs for actions, the Terraform provider, Wrangler and the CI security tools, only for versions out for at least 7 days, validated by the same pipeline. |

Security: strict Content-Security-Policy (inline scripts allowed only by SHA-256 hash computed at build time), HSTS, `X-Frame-Options: DENY`, COOP/CORP, Permissions-Policy, self-hosted fonts and inline icons, so the page makes no third-party requests. Credentials live outside the repo with minimum permissions. Every tool the pipeline runs is pinned to an exact, checksummed version (`tools/deploy`, `tools/ci`), and every push runs [zizmor](https://docs.zizmor.sh) on the workflows and `govulncheck` on the generator.

## Run locally

```sh
go run .            # builds dist/
go test ./...       # generator tests
cd tools/machine && npm ci && npm run build   # only after editing machine.js: rebuilds static/machine.js
node tools/render-assets.js   # regenerates og.png, eye.webp and favicons (see the header of the file)
```

## Layout

```
content/content.json     all text (EN/ES), experience, Babylonia (the homelab), skills and levels
templates/               HTML template
static/                  CSS, JS, icons, fonts, security headers template
static/pcb.js            the circuit board in the background
static/machine.js        built file: the 3D eye plus three.js (source in tools/machine)
main.go                  build orchestration → dist/
content.go  render.go  seam.go  headers.go   generator pieces
generator_test.go        tests
infra/                   Terraform (Cloudflare Pages project)
.github/workflows/       deploy (CI/CD) and tag (releases)
tools/                   3D eye source (machine/), asset rendering, pinned Wrangler (deploy/) and CI security tools (ci/)
```

More detail (in Spanish) in [ARCHITECTURE.md](ARCHITECTURE.md); release notes in [CHANGELOG.md](CHANGELOG.md).

## Credits

- Built with [OpenCode](https://opencode.ai), which wrote much of the code under my direction and review.
- Icons: [Simple Icons](https://simpleicons.org) (CC0) and [Devicon](https://devicon.dev) (MIT).
- Fonts: Rakkas and Atkinson Hyperlegible Next (SIL OFL 1.1).
- 3D: [three.js](https://threejs.org) (MIT).

Licensed under [MIT](LICENSE).
