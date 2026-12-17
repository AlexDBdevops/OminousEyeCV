# Changelog

## v3.4

- New dark design. The eye and its disc are now drawn in 3D in the browser, in flesh and steel. The disc still turns to choose a section (DevOps, Sysadmin or Babylonia). The eye follows the pointer and comes apart into nine anatomical parts as you scroll.
- Titles in Rakkas, sliced by a scalpel, and sections cut open and stapled back together instead of ending in a straight line. Every seam is drawn by the generator.
- A circuit board falls behind the whole page like the code in The Matrix, with rings and pads for zeros and ones. It moves with the scroll.
- New Babylonia section between experience and skills: what the homelab is for (intranet, entertainment machine, free software for companies), how to support it, and the nine pieces of software inside, marking what already runs and what comes next.
- The console boot sequence is gone; the page shows its text straight away and the 3D loads afterwards. Without WebGL there is a still picture and a plain list.
- Built with OpenCode, and the site says so.
- Dependencies: three.js 0.187.0, actions/setup-go 7.1.0, wrangler 4.167.0 (brings undici 7.30.2) and zizmor 1.33.1.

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
