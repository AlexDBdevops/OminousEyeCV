// OminousEyeCV: static generator for a bilingual CV site.
// It reads content/content.json, renders templates/*.tmpl and writes dist/,
// ready to be published on Cloudflare Pages.
package main

import (
	"bytes"
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path"
	"path/filepath"
	"strings"
	"time"
)

//go:embed templates/*.tmpl static/* static/fonts/* static/icons/* static/assets/projects/* content/*.json
var fsys embed.FS

// out is where the site is written; tests point it at a temporary directory.
var out = "dist"

// Site is the production address: canonical URLs, sitemap and security.txt use it.
const Site = "https://alejandro-diaz-benjumea.pages.dev"

// Pages: the same CV in each language, each at its own URL so both can be indexed.
var pages = []struct{ Lang, Path string }{{"en", "/"}, {"es", "/es/"}}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "error:", err)
		os.Exit(1)
	}
	fmt.Println(out + "/ generated")
}

func run() error {
	c, err := loadContent(envOr("CONTENT", "content.json"))
	if err != nil {
		return err
	}
	b := buildInfo()
	if err := os.RemoveAll(out); err != nil {
		return err
	}
	for _, d := range []string{"fonts", "assets", "es", ".well-known"} {
		if err := os.MkdirAll(filepath.Join(out, d), 0o755); err != nil {
			return err
		}
	}

	assets, err := writeAssets()
	if err != nil {
		return err
	}
	previews, err := writePreviews()
	if err != nil {
		return err
	}
	for i := range c.Projects.Items {
		v := &c.Projects.Items[i].Video
		for _, ref := range []*string{&v.Poster, &v.WebM, &v.MP4} {
			u, ok := previews[*ref]
			if !ok {
				return fmt.Errorf("project %s: preview %s not found", c.Projects.Items[i].Name, *ref)
			}
			*ref = u
		}
	}

	var html [][]byte
	for _, p := range pages {
		var page bytes.Buffer
		if err := renderIndex(&page, View{C: c, B: b, Lang: p.Lang, Path: p.Path, Assets: assets}); err != nil {
			return err
		}
		if err := write(path.Join(p.Path, "index.html"), page.Bytes()); err != nil {
			return err
		}
		html = append(html, page.Bytes())
	}
	var notFound bytes.Buffer
	if err := renderPage(&notFound, "404.html.tmpl", View{C: c, B: b, Lang: "en", Path: "/404", Assets: assets}); err != nil {
		return err
	}
	if err := write("404.html", notFound.Bytes()); err != nil {
		return err
	}
	html = append(html, notFound.Bytes())

	tmpl, err := fsys.ReadFile("static/headers.txt")
	if err != nil {
		return err
	}
	if err := write("_headers", headersFile(tmpl, html...)); err != nil {
		return err
	}
	if err := write("robots.txt", []byte("User-agent: *\nAllow: /\n\nSitemap: "+Site+"/sitemap.xml\n")); err != nil {
		return err
	}
	if err := write("sitemap.xml", sitemap(b.Date)); err != nil {
		return err
	}
	if err := write(".well-known/security.txt", securityTxt(c.Email, b.Time)); err != nil {
		return err
	}

	// Self-hosted fonts and the remaining static files, which keep their names.
	err = fs.WalkDir(fsys, "static/fonts", func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		return copyStatic(p, filepath.Join("fonts", d.Name()))
	})
	if err != nil {
		return err
	}
	for _, n := range []string{"eye.webp", "favicon.svg", "favicon-32.png", "apple-touch-icon.png", "og.jpg"} {
		if err := copyStatic("static/"+n, n); err != nil {
			return err
		}
	}
	return nil
}

// writePreviews copies the project videos and posters to assets/projects/ under hashed names,
// so they can share the immutable cache rule with the other assets. It returns the map from the
// path written in content.json to the published URL.
func writePreviews() (map[string]string, error) {
	urls := map[string]string{}
	err := fs.WalkDir(fsys, "static/assets/projects", func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		b, err := fsys.ReadFile(p)
		if err != nil {
			return err
		}
		sum := sha256.Sum256(b)
		ext := path.Ext(d.Name())
		hashed := "/assets/projects/" + strings.TrimSuffix(d.Name(), ext) + "." + hex.EncodeToString(sum[:])[:10] + ext
		if err := write(hashed, b); err != nil {
			return err
		}
		urls["/assets/projects/"+d.Name()] = hashed
		return nil
	})
	return urls, err
}

// writeAssets copies the CSS and the scripts to assets/ under names that carry a hash of their
// content, so they can be cached for a year: a new version is a new name. app.js imports the other
// two scripts, so those go first and app.js is rewritten to point at their hashed names.
func writeAssets() (map[string]string, error) {
	names := map[string]string{}
	for _, n := range []string{"pcb.js", "machine.js", "style.css", "app.js"} {
		b, err := fsys.ReadFile("static/" + n)
		if err != nil {
			return nil, err
		}
		if n == "app.js" {
			for _, dep := range []string{"pcb.js", "machine.js"} {
				from, to := "'./"+dep+"'", "'./"+path.Base(names[dep])+"'"
				if !bytes.Contains(b, []byte(from)) {
					return nil, fmt.Errorf("app.js no longer imports %s", from)
				}
				b = bytes.ReplaceAll(b, []byte(from), []byte(to))
			}
		}
		sum := sha256.Sum256(b)
		ext := path.Ext(n)
		names[n] = "/assets/" + strings.TrimSuffix(n, ext) + "." + hex.EncodeToString(sum[:])[:10] + ext
		if err := write(names[n], b); err != nil {
			return nil, err
		}
	}
	return names, nil
}

func sitemap(date string) []byte {
	var sb strings.Builder
	sb.WriteString(`<?xml version="1.0" encoding="UTF-8"?>` + "\n")
	sb.WriteString(`<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">` + "\n")
	for _, p := range pages {
		fmt.Fprintf(&sb, "  <url><loc>%s%s</loc><lastmod>%s</lastmod>", Site, p.Path, date)
		for _, alt := range pages {
			fmt.Fprintf(&sb, `<xhtml:link rel="alternate" hreflang="%s" href="%s%s"/>`, alt.Lang, Site, alt.Path)
		}
		sb.WriteString("</url>\n")
	}
	sb.WriteString("</urlset>\n")
	return []byte(sb.String())
}

// securityTxt follows RFC 9116. It expires a year after each build, so it never goes stale while
// the site keeps being deployed.
func securityTxt(email string, now time.Time) []byte {
	return []byte("Contact: mailto:" + email + "\n" +
		"Expires: " + now.AddDate(1, 0, 0).Format(time.RFC3339) + "\n" +
		"Preferred-Languages: es, en\n" +
		"Canonical: " + Site + "/.well-known/security.txt\n")
}

// buildInfo returns the short commit (GITHUB_SHA in CI, git locally) and today's date.
func buildInfo() BuildInfo {
	sha := os.Getenv("GITHUB_SHA")
	if sha == "" {
		if b, err := exec.Command("git", "rev-parse", "HEAD").Output(); err == nil {
			sha = strings.TrimSpace(string(b))
		} else {
			sha = "local"
		}
	}
	if len(sha) > 7 {
		sha = sha[:7]
	}
	now := time.Now().UTC().Truncate(time.Second)
	return BuildInfo{SHA: sha, Date: now.Format("2006-01-02"), Time: now}
}

func envOr(k, def string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return def
}

func write(name string, b []byte) error {
	full := filepath.Join(out, filepath.FromSlash(strings.TrimPrefix(name, "/")))
	if err := os.MkdirAll(filepath.Dir(full), 0o755); err != nil {
		return err
	}
	return os.WriteFile(full, b, 0o644)
}

func copyStatic(src, dst string) error {
	b, err := fsys.ReadFile(src)
	if err != nil {
		return err
	}
	return write(dst, b)
}
