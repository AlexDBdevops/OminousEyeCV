# Changelog

## v3.5

- New Projects section between Babylonia and the skills: the two OpenCode plugins I use every day (opencode-work-indicator and opencode-mission-control) and AiRust, marked as in active development. One row per project, sewn to the next like the experience rows: name, tagline and status at the top of the text column, level with a wide preview video. The plugin previews are captured from a real OpenCode TUI session (isolated HOME, local simulated provider, demo task texts) and show the new Status section in the sidebar and the automatic model switch; the AiRust one alternates real screens of the app (version 0.19.7, with my Philips TV) with a simulated TV: the AirPlay pairing code and secure connection, then screen mirroring, and then the extra desktops laid out on the TV as the app distributes them — 2 side by side, 4 in a 2×2 grid and 8 in a 4×2 grid, each with simulated apps inside (`tools/previews/opencode.py`, `tools/previews/render.py`). Videos are muted, a few hundred KB each, played only while on screen and paused with reduced motion.
- Mobile: more scroll to go through the nine Babylonia layers and larger touch targets for the parts.
- Printing includes the Projects section without the videos.

## v3.4

- New dark design. The eye and its disc are now drawn in 3D in the browser, in flesh and steel, with an iridescent cornea crossed by translucent circuits. The disc still turns to choose a section (DevOps, Sysadmin or Babylonia). The eye follows the pointer and comes apart into nine anatomical parts as you scroll.
- Titles in Rakkas, sliced by a scalpel, and sections cut open and stapled back together instead of ending in a straight line. Every seam is drawn by the generator.
- A violet circuit board falls behind the whole page like the code in The Matrix, with rings and pads for zeros and ones. Its traces wander and braid together through glowing curved branches. It follows the scroll smoothly, and stays still relative to the page with reduced motion.
- New Babylonia section between experience and skills: what the homelab is for, how to support it, and the nine pieces of software inside, marking what already runs and what comes next. A link skips it, and it takes less scrolling.
- A short loader while the eye is built (at least one second, never more than a few: if the eye is slow, the text comes first). Without WebGL there is a still picture and a plain list.
- Contact in its own panel. Printing the page gives a clean CV, with Babylonia marked as a personal project.
- Spanish has its own address (`/es/`) so search engines can index it; without a saved choice, the page opens in the browser's language. Structured data (schema.org Person), the role in the title, a sitemap and a real 404.
- Security: no `unsafe-inline` left in the CSP, cross-origin isolation (COEP), `security.txt`, and long caching for assets with hashed names.
- CI/CD moved to reusable workflows (`.github/workflows/reusable-*.yml`): secrets per step, a build that never sees them, a `production` environment only for `main`, Terraform and Node.js pinned with a provider lock file, actionlint next to zizmor, a check that the 3D bundle matches its source, and the real page opened in headless Chrome on every build, which renders the preview image and fails if the CSP blocks anything. Releases now get GitHub release notes.
- Built with OpenCode, and the site says so.
- Dependencies: three.js 0.187.0, actions/setup-go 7.1.0, wrangler 4.172.1 (brings undici 7.30.2 and ws 8.23.1, closing the open Dependabot alerts) and zizmor 1.33.1.

## v3.3.1

- With Dark Reader on, the eye and the disc no longer turn grey: the page asks the extension to leave its own colours alone.

## v3.3

- New Education block under the certifications in DevOps and Sysadmin, with ASIR (IES Roque Amagro, 2019–2021).

## v3.2.2

- Sysadmin experience: AWS maintenance in both development and production.

## v3.2.1

- README: the flow diagram now shows the branch preview and the review before merging; small changes bump the last digit of the version.

## v3.2

- macOS (endpoints and servers) added to the skills (75 %), with the Apple icon.
- Windows Server renamed to Windows (endpoints and servers) in the skills.

## v3.1

- Jenkins added to the skills (60 %) and to the DevOps experience: deployed and maintained as a CI server.

## v3.0.1 · bugfix

- **Reload left the page scrolled down during the boot.** After scrolling and reloading without cache in a new session, the browser restored the old scroll position while the simulated `./AlexDBdevopsCV.sh` ran at the top, so the visitor saw an empty page that looked like it was still loading. The page now starts at the prompt, stays there while the boot runs, and scrolling with the wheel or by touch skips the boot. Before / after: [docs/bugfix-reload-scroll.mp4](docs/bugfix-reload-scroll.mp4).
- Skills: same spacing between every skill when the columns stack on narrow screens.
- Experience: the DevSecOps block lines up with the role header, with dividers between columns.
- `www.` redirects to the main address; old Cloudflare Pages deployments are cleaned up automatically.

## v3

Clean history. Bilingual (EN/ES) CV site generated with Go and deployed to Cloudflare Pages with Terraform (state in HCP Terraform) and GitHub Actions.
