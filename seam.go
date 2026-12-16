package main

import (
	"fmt"
	"html/template"
	"math"
	"math/rand"
	"strings"
)

// Sections do not end in a straight line: they are cut open and stapled back together.
// Every seam is drawn from its own seed, so no two are alike and the build stays reproducible.

const (
	seamW = 2400.0
	seamH = 170.0
)

// seam returns the wound between two sections. at (0 to 1) is where it gapes the most and open how
// much: 0 is stapled shut from end to end. The part below the cut takes the colour of the
// lower section (--below); above the cut it is transparent, so the upper one shows through.
func seam(seed int64, at, open float64) template.HTML {
	r := rand.New(rand.NewSource(seed))
	var phase [8]float64
	for i := range phase {
		phase[i] = r.Float64() * 2 * math.Pi
	}
	tilt := 70.0
	if seed%2 == 0 {
		tilt = -tilt
	}
	// A second, smaller opening sits half a width away.
	gapA := at * seamW
	gapB := math.Mod(gapA+seamW*(0.38+r.Float64()*0.2), seamW)
	width := 130 + 110*open
	gape := func(x float64) float64 {
		a, b := (x-gapA)/width, (x-gapB)/90
		return 2.5 + open*(30*math.Exp(-a*a)+11*math.Exp(-b*b))
	}
	line := func(x float64) float64 {
		return seamH*0.5 + tilt*(x/seamW-0.5) + 9*math.Sin(x/310+phase[0]) + 4*math.Sin(x/97+phase[1])
	}
	rough := func(x float64, p int) float64 {
		return 2.4*math.Sin(x/31+phase[p]) + 1.5*math.Sin(x/13+phase[p+1]) + 0.8*math.Sin(x/5+phase[p+2])
	}
	upper := func(x float64) float64 { return line(x) - gape(x) + rough(x, 2) }
	lower := func(x float64) float64 { return line(x) + gape(x)*0.8 + rough(x, 5) + 1.5 }

	trace := func(f func(float64) float64, dy float64) string {
		var sb strings.Builder
		for x := -20.0; x <= seamW+20; x += 8 {
			fmt.Fprintf(&sb, " %.0f,%.1f", x, f(x)+dy)
		}
		return sb.String()
	}
	back := func(f func(float64) float64) string {
		var sb strings.Builder
		for x := seamW + 20; x >= -20; x -= 8 {
			fmt.Fprintf(&sb, " %.0f,%.1f", x, f(x))
		}
		return sb.String()
	}

	var sb strings.Builder
	fmt.Fprintf(&sb, `<svg class="seam" viewBox="0 0 %.0f %.0f" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false">`, seamW, seamH)
	fmt.Fprintf(&sb, `<path class="s-below" d="M%s L%.0f,%.0f -20,%.0f Z"/>`, trace(lower, 0), seamW+20, seamH+2, seamH+2)
	fmt.Fprintf(&sb, `<path class="s-deep" d="M%s L%s Z"/>`, trace(upper, 0), back(lower))

	// Fibres still holding on where it gapes
	for _, class := range []string{"s-fibre", "s-fibre s-pale"} {
		if open == 0 {
			break
		}
		fmt.Fprintf(&sb, `<path class="%s" d="`, class)
		for _, g := range []float64{gapA, gapB} {
			for i := 0; i < 14+int(14*open); i++ {
				x := g + r.NormFloat64()*width*0.62
				x2 := x + r.NormFloat64()*16
				y, y2 := upper(x), lower(x2)
				fmt.Fprintf(&sb, "M%.0f,%.1f Q%.0f,%.1f %.0f,%.1f", x, y, (x+x2)/2+r.NormFloat64()*9, (y+y2)/2, x2, y2)
			}
		}
		sb.WriteString(`"/>`)
	}
	for _, f := range []func(float64) float64{upper, lower} {
		fmt.Fprintf(&sb, `<polyline class="s-skin" points="%s"/>`, trace(f, 0))
	}
	fmt.Fprintf(&sb, `<polyline class="s-wet" points="%s"/>`, trace(upper, -2.5))
	fmt.Fprintf(&sb, `<polyline class="s-wet" points="%s"/>`, trace(lower, -1.5))

	// Blood running down from the widest opening
	for i := 0; i < int(open*2.5); i++ {
		x, l := gapA-110+float64(i)*58+r.Float64()*40, 10+r.Float64()*r.Float64()*70
		y := lower(x) - 2
		fmt.Fprintf(&sb, `<path class="s-drip" d="M%.1f,%.1f q3,4 3.4,%.1f a4.6,4.6 0 1 0 4.2,0 q.4,-%.1f 4,-%.1f z"/>`, x, y, l, l-4, l)
	}

	// Staples, where the edges are close enough to bite both
	for x := 46 + r.Float64()*40; x < seamW; x += 78 + 30*open + r.Float64()*34 {
		if gape(x) > 19 {
			continue
		}
		top, bottom, lean := upper(x)-15, lower(x)+15, r.NormFloat64()*5
		fmt.Fprintf(&sb, `<g class="s-staple"><path d="M%.1f,%.1f L%.1f,%.1f"/><path d="M%.1f,%.1f L%.1f,%.1f"/></g>`,
			x-lean, top, x+lean, bottom, x-lean-1.2, top+1, x+lean-1.2, bottom-1)
	}
	sb.WriteString(`</svg>`)
	return template.HTML(sb.String())
}

// cut renders a big title sliced by a scalpel: the text itself plus a copy (data-t) for the other half.
func cut(x L) template.HTML {
	var sb strings.Builder
	for _, v := range []struct{ lang, text string }{{"es", x.ES}, {"en", x.EN}} {
		t := template.HTMLEscapeString(v.text)
		fmt.Fprintf(&sb, `<span class="cut" data-lang="%s" data-t="%s"><span>%s</span></span>`, v.lang, t, t)
	}
	return template.HTML(sb.String())
}
