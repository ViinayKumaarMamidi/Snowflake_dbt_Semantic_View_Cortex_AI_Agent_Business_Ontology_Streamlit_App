"""Build the Airbnb business ontology (OWL/Turtle + HTML) from AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW."""
import html
from pathlib import Path
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD, SKOS, DCTERMS

OUT = Path(__file__).parent
NS = Namespace("https://example.org/airbnb/ontology#")
SV = "AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW"

XSD_MAP = {"string": XSD.string, "integer": XSD.integer, "decimal": XSD.decimal,
           "dateTime": XSD.dateTime, "date": XSD.date, "boolean": XSD.boolean}

# ---- Shared model -------------------------------------------------------------
ENTITIES = [
    {"id": "Review", "label": "Review", "table": "FCT_REVIEWS", "kind": "Fact / Event",
     "rows": "409,698", "key": "REVIEW_ID",
     "def": "A guest's written review of a listing, with an AI-derived sentiment.",
     "synonyms": ["guest review", "feedback", "rating comment"],
     "attrs": [("reviewId", "REVIEW_ID", "string", "Unique review identifier"),
               ("reviewDate", "REVIEW_DATE", "dateTime", "When the review was written (2009-06-20 to 2026-12-05)"),
               ("reviewerName", "REVIEWER_NAME", "string", "Guest first name"),
               ("reviewText", "REVIEW_TEXT", "string", "Free-text review comments"),
               ("hasSentiment", "REVIEW_SENTIMENT", "Sentiment", "positive / neutral / negative")]},
    {"id": "FullMoonReview", "label": "Full Moon Review", "table": "MART_FULLMOON_REVIEWS", "kind": "Fact / Event (enriched)",
     "rows": "409,698", "key": "REVIEW_ID", "parent": "Review",
     "def": "A Review enriched with whether it was written the day after a full moon.",
     "synonyms": ["moon-phase review"],
     "attrs": [("hasMoonPhase", "IS_FULL_MOON", "MoonPhase", "'full moon' / 'not full moon'")]},
    {"id": "Listing", "label": "Listing", "table": "DIM_LISTINGS_CLEANSED", "kind": "Master entity",
     "rows": "17,499", "key": "LISTING_ID",
     "def": "A property offered for rent on Airbnb (Berlin dataset), cleansed of invalid values.",
     "synonyms": ["property", "rental", "accommodation", "unit"],
     "attrs": [("listingId", "LISTING_ID", "integer", "Unique listing identifier"),
               ("listingName", "LISTING_NAME", "string", "Listing title"),
               ("hasRoomType", "ROOM_TYPE", "RoomType", "Entire home/apt, Private room, Shared room, Hotel room"),
               ("minimumNights", "MINIMUM_NIGHTS", "integer", "Minimum stay, 1 to 1,124 nights"),
               ("price", "PRICE", "decimal", "Nightly price in USD, 0 to 8,000"),
               ("createdAt", "CREATED_AT", "dateTime", "Record creation time"),
               ("updatedAt", "UPDATED_AT", "dateTime", "Last update time")]},
    {"id": "Host", "label": "Host", "table": "DIM_HOSTS_CLEANSED", "kind": "Master entity",
     "rows": "14,111", "key": "HOST_ID",
     "def": "A person or company that offers one or more listings.",
     "synonyms": ["owner", "landlord", "provider"],
     "attrs": [("hostId", "HOST_ID", "integer", "Unique host identifier"),
               ("hostName", "HOST_NAME", "string", "Host display name"),
               ("isSuperhost", "IS_SUPERHOST", "boolean", "'t' = Superhost, 'f' = regular host")]},
    {"id": "ListingWithHost", "label": "Listing with Host", "table": "DIM_LISTINGS_W_HOSTS", "kind": "Denormalised view",
     "rows": "17,499", "key": "LISTING_ID", "parent": "Listing",
     "def": "A Listing pre-joined with its Host's name and Superhost status, for fast reporting.",
     "synonyms": ["listing-host profile"],
     "attrs": [("hostIsSuperhost", "HOST_IS_SUPERHOST", "boolean", "Superhost flag of the owning host")]},
    {"id": "ListingVersion", "label": "Listing History", "table": "SCD_RAW_LISTINGS", "kind": "History (SCD Type 2)",
     "rows": "17,500 (17,499 current)", "key": "DBT_SCD_ID",
     "def": "One historical version of a listing, captured by a dbt snapshot.",
     "synonyms": ["listing snapshot", "listing version"],
     "attrs": [("listingUrl", "LISTING_URL", "string", "Public Airbnb URL"),
               ("validFrom", "DBT_VALID_FROM", "dateTime", "Version valid from"),
               ("validTo", "DBT_VALID_TO", "dateTime", "Version valid to (NULL = current)")]},
    {"id": "HostVersion", "label": "Host History", "table": "SCD_RAW_HOSTS", "kind": "History (SCD Type 2)",
     "rows": "14,112 (14,111 current)", "key": "DBT_SCD_ID",
     "def": "One historical version of a host, captured by a dbt snapshot.",
     "synonyms": ["host snapshot", "host version"],
     "attrs": [("validFrom", "DBT_VALID_FROM", "dateTime", "Version valid from"),
               ("validTo", "DBT_VALID_TO", "dateTime", "Version valid to (NULL = current)")]},
    {"id": "FullMoonDate", "label": "Full Moon Date", "table": "SEED_FULL_MOON_DATES", "kind": "Reference data",
     "rows": "272", "key": "FULL_MOON_DATE",
     "def": "A calendar date on which a full moon occurred.",
     "synonyms": ["lunar calendar"],
     "attrs": [("fullMoonDate", "FULL_MOON_DATE", "date", "Date of the full moon")]},
]

RELATIONSHIPS = [
    ("isReviewOf", "Review", "Listing", "many-to-one", "LISTING_ID", "A review is written about exactly one listing", True),
    ("isHostedBy", "Listing", "Host", "many-to-one", "HOST_ID", "A listing is offered by exactly one host", True),
    ("isVersionOfListing", "ListingVersion", "Listing", "many-to-one", "ID = LISTING_ID", "A history row is a version of a listing", False),
    ("isVersionOfHost", "HostVersion", "Host", "many-to-one", "ID = HOST_ID", "A history row is a version of a host", False),
    ("occursAfterFullMoon", "FullMoonReview", "FullMoonDate", "many-to-one", "REVIEW_DATE = FULL_MOON_DATE + 1 day",
     "Derives the moon-phase flag (logical, not a join in the view)", False),
]

ENUMS = {
    "Sentiment": ("Review sentiment", ["positive", "neutral", "negative"]),
    "RoomType": ("Type of accommodation", ["Entire home/apt", "Private room", "Shared room", "Hotel room"]),
    "MoonPhase": ("Moon phase on the day before the review", ["full moon", "not full moon"]),
}

METRICS = [
    ("Total Reviews", "Review", "COUNT(REVIEW_ID)", "Number of reviews", "409,698"),
    ("Positive Reviews", "Review", "COUNT_IF(REVIEW_SENTIMENT = 'positive')", "Reviews with positive sentiment", "232,555"),
    ("Neutral Reviews", "Review", "COUNT_IF(REVIEW_SENTIMENT = 'neutral')", "Reviews with neutral sentiment", "147,255"),
    ("Negative Reviews", "Review", "COUNT_IF(REVIEW_SENTIMENT = 'negative')", "Reviews with negative sentiment", "29,888"),
    ("Full Moon Table Reviews", "FullMoonReview", "COUNT(REVIEW_ID)", "Reviews in the moon-phase mart", "409,698"),
    ("Full Moon Reviews", "FullMoonReview", "COUNT_IF(IS_FULL_MOON = 'full moon')", "Reviews written the day after a full moon", "13,850"),
    ("Listing Count", "Listing", "COUNT(DISTINCT LISTING_ID)", "Number of distinct listings", "17,499"),
    ("Average Price", "Listing", "AVG(PRICE)", "Average nightly price", "varies by room type ($45.53 to $188.18)"),
    ("Total Price", "Listing", "SUM(PRICE)", "Sum of nightly prices (supply value)", "-"),
    ("Host Count", "Host", "COUNT(DISTINCT HOST_ID)", "Number of distinct hosts", "14,111"),
    ("Superhost Count", "Host", "COUNT(DISTINCT CASE WHEN IS_SUPERHOST = 't' THEN HOST_ID END)", "Hosts with Superhost status", "1,920 (13.6%)"),
]

RULES = [
    "Price is a nightly rate in USD; listings with price 0 exist and should be reviewed before averaging.",
    "Superhost flag is stored as 't' / 'f' and should be presented as Yes / No.",
    "History tables (SCD Type 2): the current version of a record has DBT_VALID_TO IS NULL.",
    "History tables must not be joined to reviews for counting; they hold one row per version and would double-count.",
    "A 'full moon' review is one written on the day after a full-moon date.",
    "Every review references an existing listing and every listing references an existing host (0 orphans verified).",
    "Review sentiment is derived from review text; values are positive, neutral, negative.",
]


# ---- OWL / Turtle -------------------------------------------------------------
def build_owl() -> Graph:
    g = Graph()
    g.bind("abo", NS); g.bind("owl", OWL); g.bind("skos", SKOS); g.bind("dcterms", DCTERMS)
    onto = URIRef(str(NS).rstrip("#"))
    g.add((onto, RDF.type, OWL.Ontology))
    g.add((onto, RDFS.label, Literal("Airbnb Business Ontology")))
    g.add((onto, DCTERMS.source, Literal(SV)))
    g.add((onto, RDFS.comment, Literal("Business ontology derived from the Snowflake semantic view " + SV)))

    for name, (desc, values) in ENUMS.items():
        c = NS[name]
        g.add((c, RDF.type, OWL.Class)); g.add((c, RDFS.label, Literal(name))); g.add((c, SKOS.definition, Literal(desc)))
        members = []
        for v in values:
            ind = NS[name + "_" + "".join(ch for ch in v.title() if ch.isalnum())]
            g.add((ind, RDF.type, OWL.NamedIndividual)); g.add((ind, RDF.type, c))
            g.add((ind, RDFS.label, Literal(v))); members.append(ind)
        from rdflib.collection import Collection
        from rdflib import BNode
        lst = BNode(); Collection(g, lst, members); g.add((c, OWL.oneOf, lst))

    for e in ENTITIES:
        c = NS[e["id"]]
        g.add((c, RDF.type, OWL.Class)); g.add((c, RDFS.label, Literal(e["label"])))
        g.add((c, SKOS.definition, Literal(e["def"])))
        g.add((c, DCTERMS.source, Literal(f"AIRBNB.DEV.{e['table']}")))
        for s in e["synonyms"]:
            g.add((c, SKOS.altLabel, Literal(s)))
        if e.get("parent"):
            g.add((c, RDFS.subClassOf, NS[e["parent"]]))
        for prop, col, dtype, desc in e["attrs"]:
            p = NS[prop]
            if dtype in ENUMS:
                g.add((p, RDF.type, OWL.ObjectProperty)); g.add((p, RDFS.range, NS[dtype]))
            else:
                g.add((p, RDF.type, OWL.DatatypeProperty)); g.add((p, RDFS.range, XSD_MAP[dtype]))
            g.add((p, RDFS.domain, c)); g.add((p, RDFS.label, Literal(prop)))
            g.add((p, RDFS.comment, Literal(f"{desc} (column {col})")))

    for name, src, tgt, card, key, desc, in_sv in RELATIONSHIPS:
        p = NS[name]
        g.add((p, RDF.type, OWL.ObjectProperty)); g.add((p, RDF.type, OWL.FunctionalProperty))
        g.add((p, RDFS.domain, NS[src])); g.add((p, RDFS.range, NS[tgt]))
        g.add((p, RDFS.label, Literal(name)))
        g.add((p, RDFS.comment, Literal(f"{desc}. Cardinality {card}; key {key}; "
                                        + ("modelled as a join in the semantic view." if in_sv else "logical only."))))

    metric_cls = NS["Metric"]
    g.add((metric_cls, RDF.type, OWL.Class)); g.add((metric_cls, RDFS.label, Literal("Metric")))
    g.add((NS["measures"], RDF.type, OWL.ObjectProperty)); g.add((NS["measures"], RDFS.range, OWL.Class))
    g.add((NS["formula"], RDF.type, OWL.AnnotationProperty))
    for label, ent, expr, desc, _ in METRICS:
        m = NS["metric_" + "".join(ch for ch in label.title() if ch.isalnum())]
        g.add((m, RDF.type, OWL.NamedIndividual)); g.add((m, RDF.type, metric_cls))
        g.add((m, RDFS.label, Literal(label))); g.add((m, SKOS.definition, Literal(desc)))
        g.add((m, NS["formula"], Literal(expr))); g.add((m, NS["measures"], NS[ent]))

    rule_cls = NS["BusinessRule"]
    g.add((rule_cls, RDF.type, OWL.Class)); g.add((rule_cls, RDFS.label, Literal("Business Rule")))
    for i, r in enumerate(RULES, 1):
        ri = NS[f"rule_{i:02d}"]
        g.add((ri, RDF.type, OWL.NamedIndividual)); g.add((ri, RDF.type, rule_cls)); g.add((ri, SKOS.definition, Literal(r)))
    return g


# ---- HTML ---------------------------------------------------------------------
def esc(s):
    return html.escape(str(s))


def er_svg() -> str:
    pos = {"Review": (60, 60), "FullMoonReview": (60, 250), "Listing": (380, 60), "ListingWithHost": (380, 250),
           "Host": (700, 60), "ListingVersion": (380, 400), "HostVersion": (700, 250), "FullMoonDate": (60, 400)}
    w, h = 200, 64
    lab = {e["id"]: e["label"] for e in ENTITIES}
    kind = {e["id"]: e["kind"] for e in ENTITIES}
    parts = ['<svg viewBox="0 0 960 500" class="er" role="img" aria-label="Entity relationship diagram">',
             '<defs><marker id="arr" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
             '<path d="M0,0 L10,5 L0,10 z" fill="#475569"/></marker></defs>']

    def center(n):
        x, y = pos[n]; return x + w / 2, y + h / 2

    def edge(a, b, text, dashed):
        (x1, y1), (x2, y2) = center(a), center(b)
        # clip to box edges
        if abs(x2 - x1) > abs(y2 - y1):
            x1 += w / 2 if x2 > x1 else -w / 2; x2 -= w / 2 if x2 > x1 else -w / 2
        else:
            y1 += h / 2 if y2 > y1 else -h / 2; y2 -= h / 2 if y2 > y1 else -h / 2
        d = ' stroke-dasharray="6 4"' if dashed else ""
        parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#475569" stroke-width="1.6"{d} marker-end="url(#arr)"/>')
        parts.append(f'<text x="{(x1 + x2) / 2 + 6}" y="{(y1 + y2) / 2 - 6}" class="elab">{esc(text)}</text>')

    for name, src, tgt, card, key, desc, in_sv in RELATIONSHIPS:
        edge(src, tgt, name, not in_sv)
    edge("FullMoonReview", "Review", "is a", True)
    edge("ListingWithHost", "Listing", "is a", True)
    for n, (x, y) in pos.items():
        fill = {"Fact / Event": "#dbeafe", "Master entity": "#dcfce7", "Reference data": "#fef9c3"}.get(kind[n], "#f1f5f9")
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="#334155"/>')
        parts.append(f'<text x="{x + w / 2}" y="{y + 28}" class="nlab">{esc(lab[n])}</text>')
        parts.append(f'<text x="{x + w / 2}" y="{y + 48}" class="klab">{esc(kind[n])}</text>')
    parts.append("</svg>")
    return "".join(parts)


def build_html() -> str:
    cards = []
    for e in ENTITIES:
        rows = "".join(f"<tr><td><code>{esc(p)}</code></td><td><code>{esc(c)}</code></td><td>{esc(t)}</td><td>{esc(d)}</td></tr>"
                       for p, c, t, d in e["attrs"])
        parent = f'<p class="muted">Specialises <b>{esc(e["parent"])}</b></p>' if e.get("parent") else ""
        cards.append(f'''<section class="card" id="{e["id"]}"><h3>{esc(e["label"])} <span class="tag">{esc(e["kind"])}</span></h3>
<p>{esc(e["def"])}</p>{parent}
<p class="muted">Source <code>AIRBNB.DEV.{esc(e["table"])}</code> &middot; Key <code>{esc(e["key"])}</code> &middot; Rows {esc(e["rows"])}</p>
<p class="muted">Synonyms: {esc(", ".join(e["synonyms"]))}</p>
<table><thead><tr><th>Property</th><th>Column</th><th>Type</th><th>Meaning</th></tr></thead><tbody>{rows}</tbody></table></section>''')

    rels = "".join(f"<tr><td><code>{esc(n)}</code></td><td>{esc(s)}</td><td>{esc(t)}</td><td>{esc(c)}</td><td><code>{esc(k)}</code></td>"
                   f"<td>{'Join in semantic view' if sv else 'Logical only'}</td><td>{esc(d)}</td></tr>"
                   for n, s, t, c, k, d, sv in RELATIONSHIPS)
    enums = "".join(f"<tr><td><b>{esc(n)}</b></td><td>{esc(d)}</td><td>{esc(', '.join(v))}</td></tr>" for n, (d, v) in ENUMS.items())
    mets = "".join(f"<tr><td><b>{esc(l)}</b></td><td>{esc(e)}</td><td><code>{esc(x)}</code></td><td>{esc(d)}</td><td>{esc(v)}</td></tr>"
                   for l, e, x, d, v in METRICS)
    gloss = "".join(f"<tr><td><b>{esc(e['label'])}</b></td><td>{esc(e['def'])}</td><td>{esc(', '.join(e['synonyms']))}</td></tr>"
                    for e in sorted(ENTITIES, key=lambda x: x["label"]))
    rules = "".join(f"<li>{esc(r)}</li>" for r in RULES)

    return f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Airbnb Business Ontology</title><style>
body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f8fafc;color:#0f172a}}
header{{background:#0f172a;color:#fff;padding:28px 40px}} header p{{color:#cbd5e1;margin:6px 0 0}}
main{{max-width:1100px;margin:0 auto;padding:24px 40px 60px}} h2{{margin-top:40px;border-bottom:2px solid #e2e8f0;padding-bottom:6px}}
nav a{{margin-right:16px;color:#2563eb;text-decoration:none}} .kpis{{display:flex;gap:16px;flex-wrap:wrap;margin-top:20px}}
.kpi{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 20px;min-width:150px}} .kpi b{{display:block;font-size:24px}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:16px 22px;margin:16px 0}}
.tag{{font-size:12px;background:#e0e7ff;color:#3730a3;border-radius:999px;padding:2px 10px;vertical-align:middle}}
.muted{{color:#64748b;font-size:14px;margin:4px 0}} table{{border-collapse:collapse;width:100%;margin-top:10px;font-size:14px;background:#fff}}
th,td{{border:1px solid #e2e8f0;padding:7px 10px;text-align:left;vertical-align:top}} th{{background:#f1f5f9}}
code{{background:#f1f5f9;padding:1px 5px;border-radius:4px;font-size:13px}} .er{{width:100%;background:#fff;border:1px solid #e2e8f0;border-radius:12px}}
.nlab{{font-weight:700;font-size:15px;text-anchor:middle}} .klab{{font-size:11px;fill:#475569;text-anchor:middle}} .elab{{font-size:11px;fill:#334155}}
</style></head><body>
<header><h1>Airbnb Business Ontology</h1><p>Derived from semantic view <code style="background:#1e293b;color:#e2e8f0">{SV}</code></p></header>
<main><nav><a href="#diagram">Diagram</a><a href="#entities">Entities</a><a href="#relationships">Relationships</a>
<a href="#values">Value sets</a><a href="#metrics">Metrics</a><a href="#glossary">Glossary</a><a href="#rules">Business rules</a></nav>
<div class="kpis"><div class="kpi"><b>409,698</b>Reviews</div><div class="kpi"><b>17,499</b>Listings</div>
<div class="kpi"><b>14,111</b>Hosts</div><div class="kpi"><b>1,920</b>Superhosts</div><div class="kpi"><b>272</b>Full moon dates</div></div>
<h2 id="diagram">Entity relationship diagram</h2>
<p class="muted">Solid arrows are joins in the semantic view. Dashed arrows are logical links or specialisations ("is a").</p>
{er_svg()}
<h2 id="entities">Entities</h2>{"".join(cards)}
<h2 id="relationships">Relationships</h2><table><thead><tr><th>Name</th><th>From</th><th>To</th><th>Cardinality</th><th>Key</th><th>Status</th><th>Meaning</th></tr></thead><tbody>{rels}</tbody></table>
<h2 id="values">Value sets</h2><table><thead><tr><th>Concept</th><th>Meaning</th><th>Allowed values</th></tr></thead><tbody>{enums}</tbody></table>
<h2 id="metrics">Metrics catalog</h2><table><thead><tr><th>Metric</th><th>Entity</th><th>Formula</th><th>Definition</th><th>Current value</th></tr></thead><tbody>{mets}</tbody></table>
<h2 id="glossary">Business glossary</h2><table><thead><tr><th>Term</th><th>Definition</th><th>Synonyms</th></tr></thead><tbody>{gloss}</tbody></table>
<h2 id="rules">Business rules</h2><ol>{rules}</ol>
<p class="muted">Machine-readable version: <code>airbnb_business_ontology.ttl</code> (OWL 2 / RDF Turtle).</p>
</main></body></html>'''


if __name__ == "__main__":
    g = build_owl()
    ttl = OUT / "airbnb_business_ontology.ttl"
    g.serialize(ttl, format="turtle")
    check = Graph().parse(ttl, format="turtle")
    classes = len(set(check.subjects(RDF.type, OWL.Class)))
    print(f"TTL ok: {len(check)} triples, {classes} classes")
    (OUT / "airbnb_business_ontology.html").write_text(build_html())
    print("HTML ok")
