package main

import (
	"fmt"
	"html/template"
	"io"
	"regexp"
	"sort"
	"strings"
	"time"
)

var (
	iconViewBox = regexp.MustCompile(`viewBox="([^"]+)"`)
	iconInner   = regexp.MustCompile(`(?s)<svg[^>]*>(.*)</svg>`)
	iconTitle   = regexp.MustCompile(`(?s)<title>.*?</title>`)
	iconFill    = regexp.MustCompile(`\sfill="#[0-9A-Fa-f]{3,6}"`)
	// Icon names come from content.json and end up in a file path: only plain slugs are allowed.
	iconSlug = regexp.MustCompile(`^[a-z0-9][a-z0-9-]*$`)
)

const genericIcon = `<svg class="ico ico-generic" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 3l9 9-9 9-9-9z" fill="none" stroke="currentColor" stroke-width="2"/></svg>`

// BuildInfo is shown in the footer: the real commit and date of each deploy.
type BuildInfo struct {
	SHA, Date string
	Time      time.Time
}

// View is everything a template needs.
type View struct {
	B      BuildInfo
	C      Content
	Lang   string            // language the page opens in: "en" or "es"
	Path   string            // URL path of the page: "/" or "/es/"
	Assets map[string]string // source name → hashed URL (style.css → /assets/style.1a2b3c4d5e.css)
}

// T picks the text of the page's language, for the places CSS cannot switch (title, meta tags).
func (v View) T(x L) string {
	if v.Lang == "es" {
		return x.ES
	}
	return x.EN
}

// bilingual renders both languages; CSS shows the one matching <html lang>.
func bilingual(x L) template.HTML {
	return template.HTML(`<span data-lang="es">` + template.HTMLEscapeString(x.ES) + `</span><span data-lang="en">` + template.HTMLEscapeString(x.EN) + `</span>`)
}

// iconSymbol turns an icon from static/icons into a <symbol>, stripping its colours so it follows
// currentColor. Every icon is defined once in a sprite and drawn with <use> wherever it appears.
func iconSymbol(slug string) (string, error) {
	if !iconSlug.MatchString(slug) {
		return "", &iconError{slug}
	}
	b, err := fsys.ReadFile("static/icons/" + slug + ".svg")
	if err != nil {
		return "", err
	}
	vb := "0 0 24 24"
	if m := iconViewBox.FindSubmatch(b); m != nil {
		vb = string(m[1])
	}
	inner := iconInner.FindSubmatch(b)
	if inner == nil {
		return "", &iconError{slug}
	}
	body := iconFill.ReplaceAll(iconTitle.ReplaceAll(inner[1], nil), nil)
	return `<symbol id="i-` + slug + `" viewBox="` + vb + `">` + string(body) + `</symbol>`, nil
}

type iconError struct{ slug string }

func (e *iconError) Error() string { return "invalid icon: " + e.slug }

// sprite collects the icons a page uses, to write their symbols once at the end of the page.
type sprite map[string]string

func (s sprite) use(slugs []string) (template.HTML, error) {
	if len(slugs) == 0 {
		return template.HTML(genericIcon), nil
	}
	var sb strings.Builder
	for _, slug := range slugs {
		if _, ok := s[slug]; !ok {
			sym, err := iconSymbol(slug)
			if err != nil {
				return "", err
			}
			s[slug] = sym
		}
		sb.WriteString(`<svg class="ico" aria-hidden="true" focusable="false"><use href="#i-` + slug + `"/></svg>`)
	}
	return template.HTML(sb.String()), nil
}

func (s sprite) html() template.HTML {
	keys := make([]string, 0, len(s))
	for k := range s {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	var sb strings.Builder
	sb.WriteString(`<svg class="sprite" aria-hidden="true" focusable="false">`)
	for _, k := range keys {
		sb.WriteString(s[k])
	}
	sb.WriteString(`</svg>`)
	return template.HTML(sb.String())
}

func templateFuncs(ui map[string]L, icons sprite) template.FuncMap {
	return template.FuncMap{
		"l":      bilingual,
		"ui":     func(k string) template.HTML { return bilingual(ui[k]) },
		"en":     func(x L) string { return x.EN },
		"es":     func(x L) string { return x.ES },
		"words":  strings.Fields,
		"seam":   func(seed int, at, open float64) template.HTML { return seam(int64(seed), at, open) },
		"cut":    cut,
		"slice1": func(s string) []string { return []string{s} },
		"icons":  icons.use,
		"sprite": icons.html,
		"site":   func() string { return Site },
		// level is the class of a skill bar: levels go in steps of 5 so CSS needs no inline style.
		"level": func(n int) (string, error) {
			if n < 0 || n > 100 || n%5 != 0 {
				return "", fmt.Errorf("skill level %d is not a multiple of 5 between 0 and 100", n)
			}
			return fmt.Sprintf("lv%d", n), nil
		},
	}
}

func renderPage(w io.Writer, name string, v View) error {
	t, err := template.New(name).Funcs(templateFuncs(v.C.UI, sprite{})).ParseFS(fsys, "templates/"+name)
	if err != nil {
		return err
	}
	return t.Execute(w, v)
}

func renderIndex(w io.Writer, v View) error { return renderPage(w, "index.html.tmpl", v) }
