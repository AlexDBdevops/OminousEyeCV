package main

import (
	"bytes"
	"encoding/json"
	"fmt"
)

// L is a bilingual string: every visible text exists in Spanish and English.
type L struct{ ES, EN string }

// Content is the whole CV, loaded from content/content.json.
type Content struct {
	Name     string
	Email    string
	LinkedIn string
	GitHub   string
	Title    L
	Intro    L
	UI       map[string]L
	Sectors  []Sector
	Lab      Lab
	Projects Projects
	Skills   []Skill
	// Headings of the three skill columns, indexed by Skill.Col.
	SkillGroups []L
	Build       Build
}

// Sector is one tab of the experience section (DevOps, Sysadmin…).
type Sector struct {
	ID        string
	Name      L
	Summary   L
	Roles     []Role
	Certs     []L
	Education []L
	Sub       *Sub
	Index     int // position, filled in by loadContent
}

type Role struct {
	Company L
	Title   L
	Period  L
	Items   []L
}

// Sub is a nested block inside a sector (DevSecOps inside DevOps).
type Sub struct {
	Name  L
	Note  L
	Items []L
}

// Lab is Babylonia, the homelab: what it is for and the free software it is made of, one layer per
// anatomical part of the eye, from front to back (same order as in tools/machine/machine.js).
type Lab struct {
	Title, Lede  L
	Text         []L
	Uses         []Use
	Support      L
	Inside, Note L
	Layers       []Layer
}

// Use is one of the things Babylonia is for.
type Use struct{ Name, Text L }

type Layer struct {
	ID, Name         string
	Job, Text, Part  L
	Instead, Licence string
	Running          bool // already working at home, as opposed to planned
	Icons            []string
}

// Skill is one level bar. Col places it in one of the three skill columns.
type Skill struct {
	Name  L
	Level int
	Icons []string
	Col   int
}

// Build is the "how this site is built" section.
type Build struct {
	Text  []L
	Tools []Tool
}

type Tool struct {
	Name  string
	Icons []string
}

// Projects is the "what I've built so far" section.
type Projects struct {
	Title L
	Lede  L
	Items []Project
}

type Project struct {
	Name        string
	Tagline     L
	Description L
	Video       ProjectVideo
	Status      L
	Repo        string
	Icons       []string
	WIP         bool // still in development; the card and badge mark it
}

type ProjectVideo struct {
	Poster string
	WebM   string
	MP4    string
}

func loadContent(file string) (Content, error) {
	var c Content
	b, err := fsys.ReadFile("content/" + file)
	if err != nil {
		return c, err
	}
	// A misspelt key would otherwise vanish silently and leave an empty text on the page
	if err := strictDecoder(b).Decode(&c); err != nil {
		return c, fmt.Errorf("%s: %w", file, err)
	}
	for i := range c.Sectors {
		c.Sectors[i].Index = i
	}
	return c, nil
}

// strictDecoder rejects keys the Content type does not know, such as a misspelt "Titel".
func strictDecoder(b []byte) *json.Decoder {
	dec := json.NewDecoder(bytes.NewReader(b))
	dec.DisallowUnknownFields()
	return dec
}
