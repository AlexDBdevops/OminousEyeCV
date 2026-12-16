package main

import (
	"bytes"
	"io/fs"
	"strings"
	"testing"
)

func TestScriptHashes(t *testing.T) {
	// sha256("a") in base64.
	got := scriptHashes([]byte(`<script>a</script><script src="x.js"></script>`))
	if got != "'sha256-ypeBEsobvcr6wjGzmiPcTaeG7/gUfE5yuYB3ha/uSLs='" {
		t.Errorf("scriptHashes = %s", got)
	}
}

func TestContentIsComplete(t *testing.T) {
	c, err := loadContent("content.json")
	if err != nil {
		t.Fatal(err)
	}
	if c.Name == "" || c.Email == "" || len(c.Sectors) == 0 || len(c.Skills) == 0 {
		t.Fatal("content is missing basic fields")
	}
	check := func(where string, x L) {
		if strings.TrimSpace(x.ES) == "" || strings.TrimSpace(x.EN) == "" {
			t.Errorf("%s: missing translation %+v", where, x)
		}
	}
	for _, s := range c.Sectors {
		check(s.ID+" name", s.Name)
		for _, r := range s.Roles {
			for _, it := range r.Items {
				check(s.ID+" item", it)
			}
		}
	}
	check("lab title", c.Lab.Title)
	check("lab lede", c.Lab.Lede)
	check("lab support", c.Lab.Support)
	for _, u := range c.Lab.Uses {
		check("use", u.Name)
		check("use text", u.Text)
	}
	// machine.js draws exactly these nine parts.
	if len(c.Lab.Layers) != 9 {
		t.Errorf("the homelab has %d layers, the eye has 9 parts", len(c.Lab.Layers))
	}
	for _, y := range c.Lab.Layers {
		check(y.ID+" job", y.Job)
		check(y.ID+" text", y.Text)
		check(y.ID+" part", y.Part)
	}
	for _, sk := range c.Skills {
		check("skill", sk.Name)
		if sk.Level < 0 || sk.Level > 100 || sk.Col < 0 || sk.Col >= len(c.SkillGroups) {
			t.Errorf("skill %s out of range: level %d, col %d", sk.Name.EN, sk.Level, sk.Col)
		}
		for _, ic := range sk.Icons {
			if _, err := iconSVG(ic); err != nil {
				t.Errorf("skill %s: %v", sk.Name.EN, err)
			}
		}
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
		svg, err := iconSVG(strings.TrimSuffix(e.Name(), ".svg"))
		if err != nil {
			t.Error(err)
		} else if strings.Contains(svg, `fill="#`) {
			t.Errorf("%s keeps a hard-coded colour", e.Name())
		}
	}
}

func TestRenderIndex(t *testing.T) {
	c, err := loadContent("content.json")
	if err != nil {
		t.Fatal(err)
	}
	var b bytes.Buffer
	if err := renderIndex(&b, View{C: c, B: BuildInfo{SHA: "test", Date: "2026-01-01"}}); err != nil {
		t.Fatal(err)
	}
	page := b.String()
	for _, want := range []string{c.Email, "Build test", `id="machine"`, c.Lab.Title.ES, `<meta name="darkreader-lock">`} {
		if !strings.Contains(page, want) {
			t.Errorf("rendered page lacks %q", want)
		}
	}
	if scriptHashes(b.Bytes()) == "" {
		t.Error("page should have an inline script whose hash goes into the CSP")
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
