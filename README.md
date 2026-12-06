# Artemis Command Center

Lab-in-the-loop platform v1: NIH RePORTER PI tracker (map + CRM), cores map, niche agent panel.

- Static site: `index.html` + `data.js` (no build step). Open via GitHub Pages or any static host.
- Data: NIH RePORTER v2 API (public), FY2024-2026, top awards per niche. Regenerate with `python3 cc_fetch.py` (writes `data.js`).
- CRM statuses persist in browser localStorage only.
- Cores pricing and live-agent wiring are v2 placeholders.

## PubMed (NCBI E-utilities)

- `pubmed.js` adds the PubMed tab: esearch + esummary + efetch, filters (date, sort, article type), niche presets, expandable abstracts, last-author affiliation, DOI/PMID links.
- All E-utilities calls in the app (News wire, target brief, PubMed tab) go through one shared queue (`eufetch`): 3 req/s keyless, 10 req/s with a key, retry on 429/5xx, `tool` and optional `email` sent.
- API key is optional and never committed: set it in the PubMed tab (stored in the browser's localStorage) or via `window.ARTEMIS_CONFIG.ncbiApiKey` in a private deployment. `config.js` holds only non-secret defaults.
