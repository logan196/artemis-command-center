#!/usr/bin/env python3
"""Pull NIH RePORTER data for the Artemis command center and emit data.js."""
import json, urllib.request, sys, time, hashlib, math

REPORTER = "https://api.reporter.nih.gov/v2/projects/search"

NICHES = {
    "Spatial Transcriptomics": '"spatial transcriptomics"',
    "CUT&RUN": '"CUT&RUN"',
    "CUT&Tag": '"CUT&Tag"',
    "Single-Cell Multiome": '"single cell multiome"',
    "Spatial Proteomics": '"spatial proteomics"',
}
FYS = [2024, 2025, 2026]
PER_NICHE = 900

def search(text, limit):
    out = []
    offset = 0
    while len(out) < limit:
        n = min(250, limit - len(out))
        body = {
            "criteria": {
                "advanced_text_search": {"operator": "or", "search_field": "all", "search_text": text},
                "fiscal_years": FYS,
            },
            "include_fields": ["ProjectNum", "ProjectTitle", "ContactPiName", "Organization",
                               "AwardAmount", "FiscalYear", "ProjectStartDate", "ProjectEndDate"],
            "offset": offset, "limit": n,
        }
        req = urllib.request.Request(REPORTER, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read())
        res = d.get("results", [])
        total = d.get("meta", {}).get("total", 0)
        print(f"  {text}: offset {offset}, got {len(res)} of total {total}", flush=True)
        out.extend(res)
        if len(res) < n:
            break
        offset += n
        time.sleep(0.4)
    return out

# ---- fetch all niches ----
records = {}  # appl key -> record
for niche, q in NICHES.items():
    for r in search(q, PER_NICHE):
        org = r.get("organization") or {}
        pi = (r.get("contact_pi_name") or "").strip().title().rstrip(",")
        if not pi:
            continue
        proj = r.get("project_num", "")
        core = proj.lstrip("0123456789")  # strip leading digits
        appl = (pi, org.get("org_name", ""), proj)
        amt = r.get("award_amount") or 0
        fy = r.get("fiscal_year")
        key = (pi, org.get("org_name", ""))
        if key not in records:
            records[key] = {
                "pi": pi, "org": org.get("org_name", "").title(),
                "city": (org.get("org_city") or "").title(), "state": org.get("org_state") or "",
                "projects": {}, "niches": set(), "latest_fy": 0, "titles": [],
            }
        rec = records[key]
        rec["niches"].add(niche)
        if fy and fy > rec["latest_fy"]:
            rec["latest_fy"] = fy
        p = rec["projects"].get(proj)
        if not p or (fy or 0) > p["fy"]:
            rec["projects"][proj] = {"fy": fy or 0, "amt": amt,
                                     "title": r.get("project_title", ""),
                                     "end": (r.get("project_end_date") or "")[:10]}
        t = r.get("project_title", "")
        if t and t not in rec["titles"] and len(rec["titles"]) < 3:
            rec["titles"].append(t)

# ---- geocode ----
CITY = {
 "Boston":(42.3601,-71.0589),"Cambridge":(42.3736,-71.1097),"New York":(40.7128,-74.0060),
 "San Francisco":(37.7749,-122.4194),"Los Angeles":(34.0522,-118.2437),"San Diego":(32.7157,-117.1611),
 "Seattle":(47.6062,-122.3321),"Chicago":(41.8781,-87.6298),"Houston":(29.7604,-95.3698),
 "Philadelphia":(39.9526,-75.1652),"Baltimore":(39.2904,-76.6122),"Durham":(35.9940,-78.8986),
 "Atlanta":(33.7490,-84.3880),"Pittsburgh":(40.4406,-79.9959),"Ann Arbor":(42.2808,-83.7430),
 "St. Louis":(38.6270,-90.1994),"Saint Louis":(38.6270,-90.1994),"Nashville":(36.1627,-86.7816),
 "New Haven":(41.3083,-72.9279),"Palo Alto":(37.4419,-122.1430),"Stanford":(37.4241,-122.1661),
 "Pasadena":(34.1478,-118.1445),"Ithaca":(42.4440,-76.5019),"Omaha":(41.2565,-95.9345),
 "Cleveland":(41.4993,-81.6944),"Columbus":(39.9612,-82.9988),"Cincinnati":(39.1031,-84.5120),
 "Denver":(39.7392,-104.9903),"Aurora":(39.7294,-104.8319),"Minneapolis":(44.9778,-93.2650),
 "Rochester":(44.0121,-92.4802),"Madison":(43.0731,-89.4012),"Milwaukee":(43.0389,-87.9065),
 "Indianapolis":(39.7684,-86.1581),"Bloomington":(39.1653,-86.5264),"Dallas":(32.7767,-96.7970),
 "San Antonio":(29.4241,-98.4936),"Galveston":(29.3013,-94.7977),"Memphis":(35.1495,-90.0490),
 "Miami":(25.7617,-80.1918),"Gainesville":(29.6516,-82.3248),"Tampa":(27.9506,-82.4572),
 "Chapel Hill":(35.9132,-79.0558),"Charlottesville":(38.0293,-78.4767),"Richmond":(37.5407,-77.4360),
 "Bethesda":(38.9847,-77.0947),"Rockville":(39.0840,-77.1528),"Washington":(38.9072,-77.0369),
 "Princeton":(40.3573,-74.6672),"Piscataway":(40.5549,-74.4642),"New Brunswick":(40.4862,-74.4518),
 "Providence":(41.8240,-71.4128),"Worcester":(42.2626,-71.8023),"Bronx":(40.8448,-73.8648),
 "Buffalo":(42.8864,-78.8784),"Syracuse":(43.0481,-76.1474),"Albany":(42.6526,-73.7562),
 "Farmington":(41.7198,-72.8395),"Detroit":(42.3314,-83.0458),"East Lansing":(42.7370,-84.4839),
 "Iowa City":(41.6611,-91.5302),"Kansas City":(39.0997,-94.5786),"Oklahoma City":(35.4676,-97.5164),
 "Birmingham":(33.5186,-86.8104),"Jackson":(32.2988,-90.1848),"Little Rock":(34.7465,-92.2896),
 "New Orleans":(29.9511,-90.0715),"Charleston":(32.7765,-79.9311),"Columbia":(34.0007,-81.0348),
 "Lexington":(38.0406,-84.5037),"Louisville":(38.2527,-85.7585),"Morgantown":(39.6295,-79.9559),
 "Phoenix":(33.4484,-112.0740),"Tucson":(32.2226,-110.9747),"Albuquerque":(35.0844,-106.6504),
 "Salt Lake City":(40.7608,-111.8910),"Portland":(45.5152,-122.6784),"Sacramento":(38.5816,-121.4944),
 "Davis":(38.5449,-121.7405),"Irvine":(33.6846,-117.8265),"La Jolla":(32.8473,-117.2742),
 "Berkeley":(37.8715,-122.2730),"Fresno":(36.7378,-119.7871),"Loma Linda":(34.0483,-117.2612),
 "Duarte":(34.1395,-117.9773),"Hershey":(40.2859,-76.6502),"State College":(40.7934,-77.8600),
 "Burlington":(44.4759,-73.2121),"Lebanon":(43.6423,-72.2517),"Orono":(44.8831,-68.6719),
 "Honolulu":(21.3099,-157.8581),"Austin":(30.2672,-97.7431),"College Station":(30.6280,-96.3344),
 "Lubbock":(33.5779,-101.8552),"Winston-Salem":(36.0999,-80.2442),"Greenville":(34.8526,-82.3940),
 "Shreveport":(32.5252,-93.7502),"Mobile":(30.6954,-88.0399),"Tallahassee":(30.4383,-84.2807),
 "Athens":(33.9519,-83.3576),"Augusta":(33.4710,-81.9748),"Columbia, SC":(34.0007,-81.0348),
 "North Chicago":(42.3256,-87.8412),"Maywood":(41.8792,-87.8431),"Evanston":(42.0451,-87.6877),
 "Annandale":(38.8304,-77.1964),"Manhasset":(40.7984,-73.6996),"Valhalla":(41.0748,-73.7749),
 "Hackensack":(40.8859,-74.0435),"Morristown":(40.7968,-74.4815),"Camden":(39.9259,-75.1196),
 "Long Island":(40.7891,-73.1350),"Stony Brook":(40.9176,-73.1234),"Cold Spring Harbor":(40.8715,-73.4656),
}
STATE_C = {
 "AL":(32.8,-86.8),"AK":(64.2,-152.5),"AZ":(34.0,-111.7),"AR":(34.8,-92.2),"CA":(37.3,-119.6),
 "CO":(39.0,-105.5),"CT":(41.6,-72.7),"DE":(39.0,-75.5),"FL":(28.6,-82.4),"GA":(32.7,-83.4),
 "HI":(21.3,-157.8),"ID":(44.4,-114.6),"IL":(40.1,-89.2),"IN":(39.9,-86.3),"IA":(42.0,-93.5),
 "KS":(38.5,-98.4),"KY":(37.5,-85.3),"LA":(31.1,-91.9),"ME":(45.3,-69.0),"MD":(39.0,-76.8),
 "MA":(42.3,-71.8),"MI":(43.4,-84.5),"MN":(46.3,-94.3),"MS":(32.7,-89.7),"MO":(38.4,-92.5),
 "MT":(47.0,-109.6),"NE":(41.5,-99.8),"NV":(39.5,-116.9),"NH":(43.7,-71.6),"NJ":(40.2,-74.7),
 "NM":(34.4,-106.1),"NY":(42.9,-75.5),"NC":(35.5,-79.4),"ND":(47.5,-100.4),"OH":(40.4,-82.8),
 "OK":(35.5,-97.5),"OR":(43.9,-120.6),"PA":(40.9,-77.8),"RI":(41.7,-71.5),"SC":(33.9,-81.0),
 "SD":(44.4,-100.2),"TN":(35.8,-86.4),"TX":(31.4,-99.3),"UT":(39.3,-111.7),"VT":(44.1,-72.6),
 "VA":(37.5,-78.9),"WA":(47.4,-120.7),"WV":(38.6,-80.6),"WI":(44.6,-89.8),"WY":(43.0,-107.6),
 "DC":(38.9,-77.0),
}

def geocode(city, state):
    if city in CITY: return CITY[city]
    h = int(hashlib.md5((city+state).encode()).hexdigest(), 16)
    c = STATE_C.get(state, (39.5, -98.35))
    j = ((h % 100) / 100.0 - 0.5) * 1.2
    j2 = (((h >> 8) % 100) / 100.0 - 0.5) * 1.2
    return (c[0]+j, c[1]+j2)

# ---- assemble PI list ----
pis = []
for rec in records.values():
    projs = list(rec["projects"].values())
    total = sum(p["amt"] for p in projs)
    lat, lon = geocode(rec["city"], rec["state"])
    pis.append({
        "pi": rec["pi"], "org": rec["org"], "city": rec["city"], "state": rec["state"],
        "lat": round(lat, 4), "lon": round(lon, 4),
        "total": total, "n_projects": len(projs), "latest_fy": rec["latest_fy"],
        "niches": sorted(rec["niches"]), "titles": rec["titles"],
        "projects": sorted(projs, key=lambda p: -p["amt"])[:5],
    })
ICP_FLOOR = 860_000  # ~$860k documented awards over the FY window (Logan's Schuele floor)
for p in pis:
    fy_span = len({pr["fy"] for pr in p["projects"] if pr.get("fy")})
    p["senior"] = p["n_projects"] >= 2 or fy_span >= 2
    p["icp"] = bool(p["total"] >= ICP_FLOOR and p["senior"])
    p["staffing"] = "unverified"  # in-house comp-bio staffing cannot be verified from RePORTER
icp = [p for p in pis if p["icp"]]
icp.sort(key=lambda p: -p["total"])
rest = [p for p in pis if not p["icp"]]
rest.sort(key=lambda p: -p["total"])
pis = (icp + rest)[:1000]  # ~1000 PIs, every ICP match first

# ---- re-analysis potential score (v1 heuristic) ----
mx = max(p["total"] for p in pis) or 1
for p in pis:
    fund = math.log10(p["total"] + 1) / math.log10(mx + 1)
    recency = 1.0 if p["latest_fy"] >= 2026 else (0.6 if p["latest_fy"] == 2025 else 0.3)
    breadth = min(len(p["niches"]) / 3.0, 1.0)
    depth = min(p["n_projects"] / 4.0, 1.0)
    p["score"] = round(100 * (0.40 * fund + 0.25 * recency + 0.20 * breadth + 0.15 * depth))

# ---- cores seed (public knowledge; pricing placeholder) ----
CORES = [
 ("Mayo Clinic Spatial Biology Core","Mayo Clinic","Rochester","MN",["Visium","Xenium","CosMx"]),
 ("Mayo Spatial Multiomics Core","Mayo Clinic","Rochester","MN",["CosMx","GeoMx"]),
 ("Yale Spatial Profiling Core","Yale University","New Haven","CT",["GeoMx","Visium"]),
 ("UCLA Spatial Biology Core","UCLA","Los Angeles","CA",["Visium","Xenium"]),
 ("Duke Molecular Physiology Core","Duke University","Durham","NC",["Visium","CODEX"]),
 ("Columbia Genome Center","Columbia University","New York","NY",["Visium","Xenium","MERFISH"]),
 ("UCSD IGM Genomics Center","UC San Diego","La Jolla","CA",["Visium","Xenium"]),
 ("Northwestern NUSeq Core","Northwestern University","Chicago","IL",["Visium","Xenium","CosMx"]),
 ("UChicago Genomics Facility","University of Chicago","Chicago","IL",["Visium","Xenium"]),
 ("Dana-Farber Molecular Imaging Core","Dana-Farber","Boston","MA",["CODEX","CyCIF"]),
 ("UCSF Genomics CoLab","UCSF","San Francisco","CA",["Visium","Xenium","MERFISH"]),
 ("Emory Integrated Genomics Core","Emory University","Atlanta","GA",["Visium","GeoMx"]),
 ("UW-Madison Gene Expression Center","UW-Madison","Madison","WI",["Visium"]),
 ("Indiana University CGAT","Indiana University","Indianapolis","IN",["Visium","Xenium"]),
 ("USC Norris Molecular Genomics Core","USC","Los Angeles","CA",["Visium","GeoMx"]),
 ("Broad Genomics Platform","Broad Institute","Cambridge","MA",["Visium","Xenium","Slide-seq"]),
 ("Vanderbilt VANTAGE","Vanderbilt University","Nashville","TN",["Visium","Xenium","CosMx"]),
 ("Michigan Advanced Genomics Core","University of Michigan","Ann Arbor","MI",["Visium","Xenium"]),
 ("Penn Genomics Analysis Core","University of Pennsylvania","Philadelphia","PA",["Visium","GeoMx"]),
 ("St. Jude Center for Spatial Omics","St. Jude","Memphis","TN",["Xenium","CosMx","MERFISH"]),
 ("WashU Genome Technology Access Center","WashU","St. Louis","MO",["Visium","Xenium","GeoMx"]),
 ("MD Anderson Advanced Technology Genomics Core","MD Anderson","Houston","TX",["Visium","Xenium","CODEX"]),
 ("Stanford Genomics Service Center","Stanford University","Palo Alto","CA",["Visium","Xenium","MERFISH"]),
 ("Baylor College of Medicine GARP Core","Baylor College of Medicine","Houston","TX",["Visium","GeoMx"]),
 ("Weill Cornell Genomics Core","Weill Cornell","New York","NY",["Visium","Xenium"]),
]
cores = []
for name, inst, city, st, plats in CORES:
    lat, lon = geocode(city, st)
    cores.append({"name": name, "institution": inst, "city": city, "state": st,
                  "lat": round(lat,4), "lon": round(lon,4), "platforms": plats,
                  "pricing": None, "pricing_status": "placeholder"})

data = {
    "generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
    "fiscal_years": FYS,
    "pis": pis,
    "cores": cores,
    "niches": sorted(set(n for p in pis for n in p["niches"])),
}
data["icp_floor"] = ICP_FLOOR
data["icp_count"] = sum(1 for p in pis if p.get("icp"))
out = "window.ARTEMIS_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n"
with open("data.js", "w") as f:
    f.write(out)
print(f"PIs: {len(pis)}, cores: {len(cores)}, total FY$: {sum(p['total'] for p in pis):,}")
