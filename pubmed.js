/* PubMed via NCBI E-utilities (esearch, esummary, efetch). No build step.
   Keyless: 3 requests/s. With an API key: 10 requests/s. The key is read from
   localStorage("artemis.ncbi_api_key") or window.ARTEMIS_CONFIG.ncbiApiKey, never hardcoded. */
(function () {
"use strict";
var BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/";
var cfg = function () { return window.ARTEMIS_CONFIG || {}; };
function apiKey() { var k = ""; try { k = localStorage.getItem("artemis.ncbi_api_key") || ""; } catch (e) {} return (k || cfg().ncbiApiKey || "").trim(); }
var stats = { sent: 0, retried: 0 };
var chain = Promise.resolve(), last = 0;
function gap() { return apiKey() ? 110 : 345; }          /* stay under 10/s keyed, 3/s keyless */
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

/* Every E-utilities call in the app goes through here: one shared queue, so parallel
   panels cannot burst past the limit. Adds tool, email and api_key; retries 429/5xx. */
function eufetch(url) {
  var u = new URL(url);
  if (u.hostname.indexOf("eutils.ncbi.nlm.nih.gov") < 0) return fetch(url);
  u.searchParams.set("tool", cfg().ncbiTool || "artemis-command-center");
  if (cfg().ncbiEmail) u.searchParams.set("email", cfg().ncbiEmail);
  if (apiKey()) u.searchParams.set("api_key", apiKey());
  var run = chain.then(function () { return attempt(u.toString(), 0); });
  chain = run.catch(function () {});
  return run;
}
function attempt(url, n) {
  var wait = Math.max(0, last + gap() - Date.now());
  return sleep(wait).then(function () {
    last = Date.now(); stats.sent++;
    return fetch(url).then(function (r) {
      if ((r.status === 429 || r.status >= 500) && n < 3) { stats.retried++; return sleep(900 * (n + 1)).then(function () { return attempt(url, n + 1); }); }
      return r;
    });
  });
}
window.eufetch = eufetch;

function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
function eq(o) { return Object.keys(o).filter(function (k) { return o[k] !== "" && o[k] != null; }).map(function (k) { return k + "=" + encodeURIComponent(o[k]); }).join("&"); }

function esearch(term, o) {
  return eufetch(BASE + "esearch.fcgi?" + eq({ db: "pubmed", retmode: "json", term: term, retmax: o.retmax, retstart: o.retstart, sort: o.sort, datetype: o.reldate ? "pdat" : "", reldate: o.reldate })).then(function (r) { return r.json(); }).then(function (j) {
    var x = j.esearchresult || {}; if (x.ERROR) throw new Error(x.ERROR);
    return { count: +x.count || 0, ids: x.idlist || [], translation: x.querytranslation || "" };
  });
}
function esummary(ids) {
  if (!ids.length) return Promise.resolve({});
  return eufetch(BASE + "esummary.fcgi?" + eq({ db: "pubmed", retmode: "json", id: ids.join(",") })).then(function (r) { return r.json(); }).then(function (j) { return j.result || {}; });
}
function efetch(ids) {
  if (!ids.length) return Promise.resolve({});
  return eufetch(BASE + "efetch.fcgi?" + eq({ db: "pubmed", retmode: "xml", rettype: "abstract", id: ids.join(",") })).then(function (r) { return r.text(); }).then(function (t) {
    var doc = new DOMParser().parseFromString(t, "text/xml"), out = {};
    doc.querySelectorAll("PubmedArticle").forEach(function (a) {
      var id = (a.querySelector("MedlineCitation > PMID") || {}).textContent; if (!id) return;
      var abs = [].map.call(a.querySelectorAll("Abstract > AbstractText"), function (n) { var l = n.getAttribute("Label"); return (l ? l + ": " : "") + n.textContent; }).join("\n");
      var au = [].map.call(a.querySelectorAll("AuthorList > Author"), function (n) {
        var ln = (n.querySelector("LastName") || {}).textContent || (n.querySelector("CollectiveName") || {}).textContent || "";
        var fn = (n.querySelector("Initials") || {}).textContent || "";
        var af = (n.querySelector("AffiliationInfo > Affiliation") || {}).textContent || "";
        return { name: (ln + " " + fn).trim(), aff: af };
      });
      var doi = ""; a.querySelectorAll("ArticleIdList > ArticleId").forEach(function (n) { if (n.getAttribute("IdType") === "doi") doi = n.textContent; });
      var types = [].map.call(a.querySelectorAll("PublicationType"), function (n) { return n.textContent; });
      out[id] = { abstract: abs, authors: au, doi: doi, types: types };
    });
    return out;
  });
}
window.PubMedClient = { esearch: esearch, esummary: esummary, efetch: efetch, stats: stats, usingKey: function () { return !!apiKey(); } };

/* ---------------- view ---------------- */
var NICHES = [
  ["Spatial transcriptomics", '"spatial transcriptomics"[Title/Abstract] OR "Visium"[Title/Abstract] OR "Xenium"[Title/Abstract]'],
  ["CUT&RUN / CUT&Tag", '"CUT&RUN"[Title/Abstract] OR "CUT&Tag"[Title/Abstract]'],
  ["Single-cell multiome", '"single-cell multiome"[Title/Abstract] OR "snATAC"[Title/Abstract] OR "10x Multiome"[Title/Abstract]'],
  ["Spatial proteomics", '"spatial proteomics"[Title/Abstract] OR "CODEX"[Title/Abstract] OR "imaging mass cytometry"[Title/Abstract]'],
  ["Single-nucleus RNA-seq", '"single-nucleus RNA"[Title/Abstract] OR "snRNA-seq"[Title/Abstract]']
];
var PAGE = 15, st = { term: "", start: 0, count: 0, busy: false, picked: {} };
var host;

function build() {
  host = document.getElementById("v-pubmed"); if (!host || host.dataset.built) return; host.dataset.built = "1";
  host.innerHTML =
    '<div class="note">PubMed search through the NCBI E-utilities API (esearch, esummary, efetch), queried from your browser. Works with no key at 3 requests per second; add an API key below for 10 per second. Newest-first by default. Papers are public record; nothing here is a contact or a qualified lead until checked.</div>' +
    '<div class="toolbar"><input id="pmq" placeholder="PubMed query, e.g. spatial transcriptomics AND fibrosis[Title]" size="46" style="flex:1;min-width:220px">' +
    '<select id="pmsort"><option value="pub_date">Newest first</option><option value="relevance">Best match</option></select>' +
    '<select id="pmdate"><option value="">Any date</option><option value="7">Last 7 days</option><option value="30" selected>Last 30 days</option><option value="90">Last 90 days</option><option value="365">Last year</option></select>' +
    '<select id="pmtype"><option value="">All article types</option><option value=" AND hasabstract">Has abstract</option><option value=" AND (Journal Article[pt] NOT Review[pt])">Research articles only</option><option value=" AND Review[pt]">Reviews only</option></select>' +
    '<button class="btn" id="pmgo">Search</button></div>' +
    '<div class="toolbar" id="pmniches"></div>' +
    '<div class="toolbar"><span class="count" id="pmstat" style="margin-left:0"></span></div>' +
    '<div id="pmres"></div><div class="toolbar"><button class="btn ghost" id="pmmore" style="display:none">Load more</button></div>' +
    '<div class="toolbar" style="margin-top:18px"><span class="badge b-real" id="pmrate"></span>' +
    '<input id="pmkey" type="password" placeholder="NCBI API key (optional, kept in this browser only)" size="40" autocomplete="off">' +
    '<button class="btn ghost" id="pmsave">Save key</button><button class="btn ghost" id="pmclear">Remove key</button></div>' +
    '<div class="org" style="color:var(--dim);font-size:11.5px">Get a free key in your NCBI account settings. It is stored in this browser\u2019s localStorage and sent only to NCBI. Do not put it in the repo; this site is public.</div>';
  var nb = host.querySelector("#pmniches");
  NICHES.forEach(function (n) { var b = document.createElement("button"); b.className = "btn ghost"; b.textContent = n[0]; b.onclick = function () { host.querySelector("#pmq").value = "(" + n[1] + ")"; run(true); }; nb.appendChild(b); });
  host.querySelector("#pmgo").onclick = function () { run(true); };
  host.querySelector("#pmq").onkeydown = function (e) { if (e.key === "Enter") run(true); };
  ["pmsort", "pmdate", "pmtype"].forEach(function (id) { host.querySelector("#" + id).onchange = function () { if (host.querySelector("#pmq").value.trim()) run(true); }; });
  host.querySelector("#pmmore").onclick = function () { run(false); };
  host.querySelector("#pmsave").onclick = function () { var v = host.querySelector("#pmkey").value.trim(); if (v) { try { localStorage.setItem("artemis.ncbi_api_key", v); } catch (e) {} host.querySelector("#pmkey").value = ""; rate(); } };
  host.querySelector("#pmclear").onclick = function () { try { localStorage.removeItem("artemis.ncbi_api_key"); } catch (e) {} rate(); };
  rate();
  host.querySelector("#pmq").value = "(" + NICHES[0][1] + ")"; run(true);
}
function rate() { host.querySelector("#pmrate").textContent = window.PubMedClient.usingKey() ? "API key active: 10 req/s" : "No key: 3 req/s"; }

function run(fresh) {
  if (st.busy) return; var q = host.querySelector("#pmq").value.trim(); if (!q) return;
  if (fresh) { st.start = 0; host.querySelector("#pmres").innerHTML = ""; }
  st.busy = true; var stat = host.querySelector("#pmstat"); stat.textContent = "Querying PubMed...";
  var term = q + host.querySelector("#pmtype").value;
  esearch(term, { retmax: PAGE, retstart: st.start, sort: host.querySelector("#pmsort").value, reldate: host.querySelector("#pmdate").value })
    .then(function (s) {
      st.count = s.count;
      return Promise.all([esummary(s.ids), efetch(s.ids)]).then(function (r) { return { s: s, sum: r[0], ful: r[1] }; });
    }).then(function (x) {
      var el = host.querySelector("#pmres");
      if (!x.s.ids.length && fresh) el.innerHTML = '<div class="org">No papers matched. Try a wider date range or fewer terms.</div>';
      x.s.ids.forEach(function (id, i) { el.insertAdjacentHTML("beforeend", card(id, x.sum[id] || {}, x.ful[id] || {}, i)); });
      st.start += x.s.ids.length;
      stat.textContent = st.count.toLocaleString() + " results \u00b7 showing " + Math.min(st.start, st.count) + " \u00b7 " + window.PubMedClient.stats.sent + " API calls this session";
      host.querySelector("#pmmore").style.display = st.start < st.count ? "" : "none";
    }).catch(function (e) { stat.textContent = "PubMed unavailable right now: " + e.message; })
    .then(function () { st.busy = false; });
}
function card(id, r, f, i) {
  var au = f.authors || [];
  var names = au.length ? au.slice(0, 3).map(function (a) { return a.name; }).join(", ") + (au.length > 3 ? ", \u2026, " + au[au.length - 1].name : "") : ((r.authors || []).slice(0, 3).map(function (a) { return a.name; }).join(", "));
  var lastAff = au.length ? (au[au.length - 1].aff || "") : "";
  var abs = f.abstract ? '<details class="pmabs"><summary>Abstract</summary><p>' + esc(f.abstract).replace(/\n/g, "<br>") + "</p></details>" : '<div class="nm">No abstract on record</div>';
  return '<div class="newsitem rise" style="animation-delay:' + (i * 0.04) + 's"><a class="nt" href="https://pubmed.ncbi.nlm.nih.gov/' + id + '/" target="_blank" rel="noopener" style="color:var(--cream);display:block">' + esc(r.title || id) + "</a>" +
    '<div class="nm">' + esc(names) + " \u00b7 " + esc(r.fulljournalname || r.source || "") + " \u00b7 " + esc(r.pubdate || "") + " \u00b7 PMID " + id + (f.doi ? ' \u00b7 <a href="https://doi.org/' + esc(f.doi) + '" target="_blank" rel="noopener">DOI</a>' : "") + "</div>" +
    (lastAff ? '<div class="nm" style="color:var(--mut)">Last author: ' + esc(au[au.length - 1].name) + " \u00b7 " + esc(lastAff.slice(0, 160)) + "</div>" : "") + abs + "</div>";
}
window.PubMedView = { init: build };
})();
