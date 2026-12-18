package main

import (
	"crypto/sha256"
	"encoding/base64"
	"regexp"
	"strings"
)

// Any inline <script>, with or without attributes (type="module", application/ld+json…); scripts
// with src are files served from 'self' and need no hash.
var inlineScript = regexp.MustCompile(`(?is)<script(\s[^>]*)?>(.*?)</script>`)
var hasSrc = regexp.MustCompile(`(?i)\ssrc\s*=`)

// scriptHashes returns the CSP sources ('sha256-…') for every inline <script> of the pages,
// so the policy can drop 'unsafe-inline' and still run our own scripts. Duplicates are merged.
func scriptHashes(pages ...[]byte) string {
	var hashes []string
	seen := map[string]bool{}
	for _, page := range pages {
		for _, m := range inlineScript.FindAllSubmatch(page, -1) {
			if hasSrc.Match(m[1]) {
				continue
			}
			sum := sha256.Sum256(m[2])
			h := "'sha256-" + base64.StdEncoding.EncodeToString(sum[:]) + "'"
			if !seen[h] {
				seen[h] = true
				hashes = append(hashes, h)
			}
		}
	}
	return strings.Join(hashes, " ")
}

// headersFile fills the Cloudflare Pages _headers template with the script hashes.
func headersFile(tmpl []byte, pages ...[]byte) []byte {
	return []byte(strings.ReplaceAll(string(tmpl), "__SCRIPT_HASHES__", scriptHashes(pages...)))
}
