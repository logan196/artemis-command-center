# Artemis Command Center

Lab-in-the-loop platform v1: NIH RePORTER PI tracker (map + CRM), cores map, niche agent panel.

- Static site: `index.html` + `data.js` (no build step). Open via GitHub Pages or any static host.
- Data: NIH RePORTER v2 API (public), FY2024-2026, top awards per niche. Regenerate with `python3 cc_fetch.py` (writes `data.js`).
- CRM statuses persist in browser localStorage only.
- Cores pricing and live-agent wiring are v2 placeholders.
