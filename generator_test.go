package main

import (
	"bytes"
	"io/fs"
	"os"
	"path/filepath"
	"reflect"
	"regexp"
	"strconv"
	"strings"
	"testing"
)

func TestScriptHashes(t *testing.T) {
	// sha256("a") in base64; scripts with src need no hash, attributes do not hide an inline one,
	// and the same script on two pages is listed once.
	page := []byte(`<script>a</script><script src="x.js"></script><script type="module">a</script>`)
	got := scriptHashes(page, page)
	if got != "'sha256-ypeBEsobvcr6wjGzmiPcTaeG7/gUfE5yuYB3ha/uSLs='" {
		t.Errorf("scriptHashes = %s", got)
	}
	if got := scriptHashes([]byte(`<script type="module">b</script>`)); got == "" {
		t.Error("an inline module script must be hashed too")
	}
}

// Every bilingual text in content.json, wherever it is, must exist in both languages.
func TestContentIsComplete(t *testing.T) {
	c, err := loadContent("content.json")
	if err != nil {
		t.Fatal(err)
	}
	if c.Name == "" || c.Email == "" || len(c.Sectors) == 0 || len(c.Skills) == 0 {
		t.Fatal("content is missing basic fields")
	}
	var walk func(where string, v reflect.Value)
	walk = func(where string, v reflect.Value) {
		switch v.Kind() {
		case reflect.Pointer:
			if !v.IsNil() {
				walk(where, v.Elem())
			}
		case reflect.Struct:
			if x, ok := v.Interface().(L); ok {
				if strings.TrimSpace(x.ES) == "" || strings.TrimSpace(x.EN) == "" {
					t.Errorf("%s: missing translation %+v", where, x)
				}
				return
			}
			for i := 0; i < v.NumField(); i++ {
				walk(where+"."+v.Type().Field(i).Name, v.Field(i))
			}
		case reflect.Slice:
			for i := 0; i < v.Len(); i++ {
				walk(where+"["+strconv.Itoa(i)+"]", v.Index(i))
			}
		case reflect.Map:
			for _, k := range v.MapKeys() {
				walk(where+"["+k.String()+"]", v.MapIndex(k))
			}
		}
	}
	walk("content", reflect.ValueOf(c))

	// machine.js draws exactly these nine parts.
	if len(c.Lab.Layers) != 9 {
		t.Errorf("the homelab has %d layers, the eye has 9 parts", len(c.Lab.Layers))
	}
	for _, sk := range c.Skills {
		if sk.Level < 0 || sk.Level > 100 || sk.Level%5 != 0 || sk.Col < 0 || sk.Col >= len(c.SkillGroups) {
			t.Errorf("skill %s out of range: level %d, col %d", sk.Name.EN, sk.Level, sk.Col)
		}
	}
}

// The site (and anything printed from it) publishes the name, the email and the public profiles, and
// nothing else personal: no phone numbers or postal addresses may slip into the content.
func TestNoPrivateContactData(t *testing.T) {
	b, err := fsys.ReadFile("content/content.json")
	if err != nil {
		t.Fatal(err)
	}
	text := string(b)
	phone := regexp.MustCompile(`\+?\d[\d ().-]{7,}\d`)
	date := regexp.MustCompile(`^\d{4}\s*[-–]\s*\d{4}$`)
	for _, m := range phone.FindAllString(text, -1) {
		if digits := regexp.MustCompile(`\d`).FindAllString(m, -1); len(digits) >= 9 && !date.MatchString(m) {
			t.Errorf("content.json looks like it has a phone number: %q", m)
		}
	}
	address := regexp.MustCompile(`(?i)\b(calle|c/|avda\.?|avenida|plaza|street|postal|código postal|dni|nif|passport|pasaporte|tel[eé]fono|phone|m[oó]vil)\b`)
	for _, m := range address.FindAllString(text, -1) {
		t.Errorf("content.json mentions %q: personal data must not be published", m)
	}
	emails := regexp.MustCompile(`[\w.+-]+@[\w-]+\.[\w.]+`).FindAllString(text, -1)
	c, _ := loadContent("content.json")
	for _, e := range emails {
		if e != c.Email {
			t.Errorf("content.json has an email other than the public one: %q", e)
		}
	}
}

func TestUnknownFieldsAreRejected(t *testing.T) {
	var c Content
	dec := strictDecoder([]byte(`{"Nmae":"typo"}`))
	if err := dec.Decode(&c); err == nil {
		t.Error("a misspelt key in content.json must fail the build")
	}
}

func TestAllIconsParse(t *testing.T) {
	entries, err := fs.ReadDir(fsys, "static/icons")
	if err != nil {
		t.Fatal(err)
	}
	for _, e := range entries {
		if !strings.HasSuffix(e.Name(), ".svg") {
			continue
		}
		svg, err := iconSymbol(strings.TrimSuffix(e.Name(), ".svg"))
		if err != nil {
			t.Error(err)
		} else if strings.Contains(svg, `fill="#`) {
			t.Errorf("%s keeps a hard-coded colour", e.Name())
		}
	}
	for _, bad := range []string{"../main", "a/b", "A", ""} {
		if _, err := iconSymbol(bad); err == nil {
			t.Errorf("icon name %q should be rejected", bad)
		}
	}
}

func TestSeam(t *testing.T) {
	a, b := string(seam(1, 0.5, 1)), string(seam(2, 0.5, 1))
	if a == b {
		t.Error("every seam should be different")
	}
	if a != string(seam(1, 0.5, 1)) {
		t.Error("the same seed should always draw the same seam")
	}
	if strings.Contains(a, "NaN") || strings.Count(a, "s-staple") < 8 {
		t.Error("the seam is badly drawn")
	}
}

func TestCutEscapesText(t *testing.T) {
	if got := string(cut(L{ES: `a"<b`, EN: "c"})); strings.Contains(got, "<b") {
		t.Errorf("unescaped text in %s", got)
	}
}

var (
	attrRef   = regexp.MustCompile(`\s(?:href|src|poster)="([^"]+)"`)
	idAttr    = regexp.MustCompile(`\sid="([^"]+)"`)
	importRef = regexp.MustCompile(`import\('\./([^']+)'\)`)
)

// TestBuild runs the whole generator and checks what would be published: the files, the links
// between them, and that the CSP lets every inline script run and nothing else.
func TestBuild(t *testing.T) {
	old := out
	out = t.TempDir()
	defer func() { out = old }()
	if err := run(); err != nil {
		t.Fatal(err)
	}
	read := func(name string) string {
		b, err := os.ReadFile(filepath.Join(out, filepath.FromSlash(name)))
		if err != nil {
			t.Fatal(err)
		}
		return string(b)
	}
	exists := func(name string) bool {
		_, err := os.Stat(filepath.Join(out, filepath.FromSlash(strings.TrimPrefix(name, "/"))))
		return err == nil
	}

	headers := read("_headers")
	if strings.Contains(headers, "__SCRIPT_HASHES__") || strings.Contains(headers, "unsafe-inline") || strings.Contains(headers, "unsafe-eval") {
		t.Errorf("_headers has a loose CSP:\n%s", headers)
	}
	for _, want := range []string{"default-src 'none'", "frame-ancestors 'none'", "Strict-Transport-Security", "/assets/*", "immutable"} {
		if !strings.Contains(headers, want) {
			t.Errorf("_headers lacks %q", want)
		}
	}

	for _, page := range []string{"index.html", "es/index.html", "404.html"} {
		html := read(page)
		for _, m := range inlineScript.FindAllStringSubmatch(html, -1) {
			if hasSrc.MatchString(m[1]) {
				continue
			}
			if h := scriptHashes([]byte(m[0])); !strings.Contains(headers, h) {
				t.Errorf("%s: inline script %.40q… is not allowed by the CSP", page, m[2])
			}
		}
		if strings.Contains(html, ` style="`) || strings.Contains(html, "<style") {
			t.Errorf("%s: inline styles need style-src 'unsafe-inline'", page)
		}
		ids := map[string]bool{}
		for _, m := range idAttr.FindAllStringSubmatch(html, -1) {
			ids[m[1]] = true
		}
		for _, m := range attrRef.FindAllStringSubmatch(html, -1) {
			ref := m[1]
			switch {
			case strings.HasPrefix(ref, "#"):
				if !ids[ref[1:]] {
					t.Errorf("%s: link to missing #%s", page, ref[1:])
				}
			case strings.HasPrefix(ref, "/") && !strings.HasPrefix(ref, "//"):
				if !exists(strings.SplitN(ref, "#", 2)[0]) {
					t.Errorf("%s: %s does not exist in dist", page, ref)
				}
			}
		}
	}

	// app.js must import the hashed names of the other scripts
	entries, _ := os.ReadDir(filepath.Join(out, "assets"))
	for _, e := range entries {
		if strings.HasPrefix(e.Name(), "app.") {
			for _, m := range importRef.FindAllStringSubmatch(read("assets/"+e.Name()), -1) {
				if !exists("assets/" + m[1]) {
					t.Errorf("app.js imports missing %s", m[1])
				}
			}
		}
	}

	if es := read("es/index.html"); !strings.Contains(es, `<html lang="es">`) || !strings.Contains(es, `hreflang="en"`) {
		t.Error("/es/ must open in Spanish and point to the English page")
	}
	if !strings.Contains(read("index.html"), `"@type":"Person"`) {
		t.Error("the page lacks its JSON-LD Person")
	}
	c, err := loadContent("content.json")
	if err != nil {
		t.Fatal(err)
	}
	for _, p := range c.Projects.Items {
		if p.Video.Poster == "" || p.Video.WebM == "" || p.Video.MP4 == "" {
			t.Errorf("project %s is missing its preview files", p.Name)
			continue
		}
		for _, f := range []string{p.Video.Poster, p.Video.WebM, p.Video.MP4} {
			b, err := fsys.ReadFile("static" + f)
			if err != nil || len(b) == 0 {
				t.Errorf("project %s preview %s is missing or empty", p.Name, f)
			}
		}
	}
	// Every preview referenced by the page exists in dist under its hashed name and is not empty.
	for _, page := range []string{"index.html", "es/index.html"} {
		html := read(page)
		for _, m := range regexp.MustCompile(`(?:poster|src)="/assets/projects/([^"]+)"`).FindAllStringSubmatch(html, -1) {
			st, err := os.Stat(filepath.Join(out, "assets", "projects", m[1]))
			if err != nil || st.Size() == 0 {
				t.Errorf("%s: project preview %s is missing or empty", page, m[1])
			}
		}
	}
	if sec := read(".well-known/security.txt"); !strings.Contains(sec, "Contact: mailto:") || !strings.Contains(sec, "Expires: ") {
		t.Errorf("security.txt is incomplete:\n%s", sec)
	}
	if !strings.Contains(read("robots.txt"), "Sitemap: ") || !strings.Contains(read("sitemap.xml"), Site+"/es/") {
		t.Error("robots.txt or sitemap.xml are incomplete")
	}
	if !bytes.Contains([]byte(read("404.html")), []byte("404")) {
		t.Error("404.html is missing")
	}
}
