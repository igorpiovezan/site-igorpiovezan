#!/usr/bin/env python3
"""Build the static site into a dist folder.

Usage:
  python3 scripts/build.py
  python3 scripts/build.py --env test --out /tmp/igor-preview
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"
SRC = ROOT / "src"
ASSETS = ROOT / "assets"
CVS = (
    {
        "file": ASSETS / "cv" / "igor-piovezan-linkedin-en.pdf",
        "download": "igor-piovezan-linkedin-en.pdf",
        "label": "Download CV (English)",
        "lang": "en",
    },
    {
        "file": ASSETS / "cv" / "igor-piovezan-linkedin-pt-br.pdf",
        "download": "igor-piovezan-linkedin-pt-br.pdf",
        "label": "Baixar CV (Português)",
        "lang": "pt-BR",
    },
)

MEASUREMENT_ID_RE = re.compile(r"^G-[A-Z0-9]+$")

BOTS = (
    "*",
    "Googlebot",
    "Googlebot-Image",
    "Bingbot",
    "DuckDuckBot",
    "Applebot",
    "YandexBot",
    "GPTBot",
    "ChatGPT-User",
    "OAI-SearchBot",
    "ClaudeBot",
    "Claude-User",
    "Claude-SearchBot",
    "anthropic-ai",
    "Google-Extended",
    "Applebot-Extended",
    "PerplexityBot",
    "Perplexity-User",
    "meta-externalagent",
    "Meta-ExternalFetcher",
    "Amazonbot",
    "CCBot",
    "cohere-ai",
    "MistralAI-User",
    "DeepSeekBot",
    "Bytespider",
    "YouBot",
    "GrokBot",
    "xAI-SearchBot",
    "GrokAgent",
)

MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "pt-BR": ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"],
}

PAGES = (
    {"id": "home", "lang": "en", "file": "index.html"},
    {"id": "home", "lang": "pt-BR", "file": "pt-br/index.html"},
    {"id": "notes", "lang": "en", "file": "notes/index.html"},
    {"id": "notes", "lang": "pt-BR", "file": "pt-br/notas/index.html"},
    {"id": "privacy", "lang": "en", "file": "privacy/index.html"},
    {"id": "privacy", "lang": "pt-BR", "file": "pt-br/privacidade/index.html"},
)


def load_json(name: str) -> dict:
    return json.loads((CONTENT / name).read_text(encoding="utf-8"))


def text(value, lang: str) -> str:
    if isinstance(value, dict):
        return value.get(lang) or value.get("en") or ""
    if value is None:
        return ""
    return str(value)


def e(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def fmt_month(ym: str | None, lang: str) -> str:
    if not ym:
        return ""
    year, month = ym.split("-")[:2]
    return f"{MONTHS[lang][int(month) - 1]} {year}"


def fmt_day(iso: str | None, lang: str) -> str:
    if not iso:
        return ""
    parts = iso.split("-")
    if len(parts) == 2:
        return fmt_month(iso, lang)
    year, month, day = parts
    return f"{int(day)} {MONTHS[lang][int(month) - 1]} {year}"


def fmt_range(start: str | None, end: str | None, lang: str, present: str) -> str:
    right = present if not end else fmt_month(end, lang)
    return f"{fmt_month(start, lang)} – {right}"


def sha_name(path: Path) -> str:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:10]
    return f"{path.stem}-{digest}{path.suffix}"


def write_hashed(src: Path, dest_dir: Path) -> str:
    name = sha_name(src)
    target = dest_dir / name
    target.write_bytes(src.read_bytes())
    return f"/assets/{name}"


def _hex_luma_sat(value: str) -> tuple[float, float] | None:
    raw = value.strip().lower()
    if raw.startswith("#"):
        hex_color = raw[1:]
        if len(hex_color) == 3:
            hex_color = "".join(ch * 2 for ch in hex_color)
        if len(hex_color) < 6:
            return None
        red = int(hex_color[0:2], 16)
        green = int(hex_color[2:4], 16)
        blue = int(hex_color[4:6], 16)
    else:
        return None
    peak = max(red, green, blue)
    floor = min(red, green, blue)
    sat = 0 if peak == 0 else (peak - floor) / peak
    luma = (red + green + blue) / 3 / 255
    return luma, sat


def logo_is_mono(path: Path) -> bool:
    """True when a mark is a dark monochrome drawing rather than a colored brand."""
    if path.suffix.lower() == ".svg":
        text = path.read_text(encoding="utf-8", errors="ignore")
        paints = re.findall(
            r"(?:fill|stroke)\s*[:=]\s*['\"]?(#[0-9a-fA-F]{3,8})",
            text,
        )
        dark = False
        for paint in paints:
            parsed = _hex_luma_sat(paint)
            if not parsed:
                continue
            luma, sat = parsed
            if luma > 0.92:
                continue
            if sat > 0.22 and luma > 0.12:
                return False
            if luma < 0.55:
                dark = True
        return True if not paints else dark
    try:
        from PIL import Image
    except ImportError:
        return False
    image = Image.open(path).convert("RGBA")
    image.thumbnail((40, 40))
    colored = 0
    dark = 0
    seen = 0
    for red, green, blue, alpha in image.get_flattened_data():
        if alpha < 32:
            continue
        if red > 235 and green > 235 and blue > 235:
            continue
        seen += 1
        peak = max(red, green, blue)
        floor = min(red, green, blue)
        sat = 0 if peak == 0 else (peak - floor) / peak
        luma = (red + green + blue) / 3 / 255
        if sat > 0.22 and luma > 0.12:
            colored += 1
        elif luma < 0.5:
            dark += 1
    if seen == 0 or colored > seen * 0.08:
        return False
    return dark > seen * 0.45


def sharp_asset(src: Path, dest_dir: Path, width: int, height: int) -> dict:
    """Point srcset at the original as a 2x source and cap layout at half size."""
    href = write_hashed(src, dest_dir)
    if src.suffix.lower() == ".svg" or width < 2 or height < 2:
        return {"src": href, "src2": "", "w": width, "h": height}
    return {
        "src": href,
        "src2": href,
        "w": max(1, width // 2),
        "h": max(1, height // 2),
    }


def frame_max(width: int, height: int, ratio_w: int, ratio_h: int) -> int:
    """Largest frame width whose 2x pixels still fit inside the source."""
    by_width = width
    by_height = height * ratio_w // ratio_h
    return max(1, min(by_width, by_height))


def img_tag(
    asset: dict,
    alt: str = "",
    class_name: str = "",
    lazy: bool = True,
    priority: bool = False,
    focus: str = "",
) -> str:
    source = asset["src2"] if priority and asset.get("src2") else asset["src"]
    parts = []
    if class_name:
        parts.append(f'class="{class_name}"')
    parts.append(f'src="{e(source)}"')
    style = []
    if asset.get("src2"):
        parts.append(f'srcset="{e(asset["src2"])} 2x"')
        style.append(f'--media-max-w: {asset["w"]}px')
        style.append(f'--media-max-h: {asset["h"]}px')
    if focus:
        style.append(f"object-position: {e(focus)}")
    if style:
        parts.append(f'style="{"; ".join(style)}"')
    parts.append(f'width="{asset["w"]}"')
    parts.append(f'height="{asset["h"]}"')
    parts.append(f'alt="{e(alt)}"')
    if priority:
        parts.append('fetchpriority="high"')
    elif lazy:
        parts.append('loading="lazy"')
    parts.append('decoding="async"')
    return f'<img {" ".join(parts)}>'


def load_cvs(dest_dir: Path) -> list[dict]:
    found = []
    missing = []
    for item in CVS:
        if not item["file"].is_file():
            missing.append(item["download"])
            continue
        found.append({
            "href": write_hashed(item["file"], dest_dir),
            "download": item["download"],
            "label": item["label"],
            "lang": item["lang"],
        })
    if missing:
        raise SystemExit("résumé PDF missing, so its download button cannot be shown: " + ", ".join(missing))
    return found


def cv_links(assets, lang: str = "en") -> str:
    """On the PT-BR page the Portuguese CV comes first."""
    cvs = list(assets.get("cvs") or [])
    if lang == "pt-BR":
        cvs.sort(key=lambda item: item["lang"] != "pt-BR")
    return "".join(
        f'<a href="{e(item["href"])}" download="{e(item["download"])}" '
        f'lang="{e(item["lang"])}" hreflang="{e(item["lang"])}">{e(item["label"])}</a>'
        for item in cvs
    )


VIDEO_UPLOAD_DATES = {
    "yrm7_OIMaY8": "2024-09-04T00:00:00-03:00",
    "wlxcWPRgmYg": "2026-05-08T00:00:00-03:00",
}


def talk_subjects(bundle, lang: str, assets=None) -> list:
    """YouTube talks moved off sameAs. Titles come from the public talk record."""
    wanted = {
        "https://www.youtube.com/watch?v=wlxcWPRgmYg",
        "https://www.youtube.com/watch?v=yrm7_OIMaY8",
    }
    by_url = {item.get("url"): item for item in (bundle.get("footprint") or {}).get("talks") or []}
    subjects = []
    for url in wanted:
        talk = by_url.get(url) or {}
        item = {"@type": "VideoObject", "url": url}
        vid = youtube_id(url)
        item["embedUrl"] = "https://www.youtube.com/embed/" + vid
        if vid in VIDEO_UPLOAD_DATES:
            item["uploadDate"] = VIDEO_UPLOAD_DATES[vid]
        still = still_by_url(assets or {}, url)
        if still:
            item["thumbnailUrl"] = absolute(bundle["site"]["canonicalHost"], still.get("src2") or still["src"])
        if talk.get("title"):
            item["name"] = text(talk["title"], lang)
        if talk.get("summary"):
            item["description"] = text(talk["summary"], lang)
        subjects.append(item)
    return subjects


def absolute(host: str, path: str) -> str:
    if path == "/":
        return host + "/"
    return host + path


def ui(bundle, lang: str, key: str) -> str:
    return text(bundle["ui"][key], lang)


def ga_script(measurement_id: str) -> str:
    if not MEASUREMENT_ID_RE.match(measurement_id):
        raise SystemExit(f"invalid GA4 measurement id: {measurement_id!r}")
    return f"""<script>
(function () {{
  var host = "";
  try {{
    host = String(location.hostname || "").toLowerCase().replace(/^www\\./, "");
  }} catch (err) {{
    return;
  }}
  if (host !== "igorpiovezan.com" && host !== "igorpiovezan.com.br") return;
  window.dataLayer = window.dataLayer || [];
  function gtag() {{ window.dataLayer.push(arguments); }}
  window.gtag = gtag;
  gtag("consent", "default", {{
    ad_storage: "denied",
    ad_user_data: "denied",
    ad_personalization: "denied",
    analytics_storage: "denied",
    wait_for_update: 500
  }});
  try {{
    if (localStorage.getItem("igor_consent") === "granted") {{
      gtag("consent", "update", {{
        ad_storage: "granted",
        ad_user_data: "granted",
        ad_personalization: "granted",
        analytics_storage: "granted"
      }});
    }}
  }} catch (err) {{ /* private mode */ }}
  gtag("js", new Date());
  gtag("config", "{measurement_id}", {{ anonymize_ip: true }});
  function load() {{
    var s = document.createElement("script");
    s.async = true;
    s.src = "https://www.googletagmanager.com/gtag/js?id={measurement_id}";
    document.head.appendChild(s);
  }}
  function idle() {{
    if (window.requestIdleCallback) window.requestIdleCallback(load, {{ timeout: 3000 }});
    else setTimeout(load, 1500);
  }}
  if (document.readyState === "complete") idle();
  else window.addEventListener("load", idle);
}})();
</script>"""


PORTRAIT_FILE = "igor-agenor-piovezan.jpg"
PORTRAIT_CAPTION = {
    "en": "Igor Agenor Piovezan, CTO at Segware",
    "pt-BR": "Igor Agenor Piovezan, CTO na Segware",
}


def jpeg_size(data: bytes) -> tuple[int, int]:
    """Width and height from a JPEG header, no image library needed."""
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + int.from_bytes(data[i + 2:i + 4], "big")
    raise SystemExit("could not read portrait JPEG size")


def write_stable_portrait(assets: dict, assets_dir: Path) -> None:
    """Unhashed JPEG copy of the hero portrait at a stable URL for search and AI."""
    src = ASSETS / "photos" / PORTRAIT_FILE
    if not src.is_file():
        return
    data = src.read_bytes()
    (assets_dir / PORTRAIT_FILE).write_bytes(data)
    w, h = jpeg_size(data)
    assets["portrait_jpg"] = {"href": "/assets/" + PORTRAIT_FILE, "w": w, "h": h}


def portrait_image_object(bundle, lang: str):
    jpg = (bundle.get("_assets") or {}).get("portrait_jpg")
    if not jpg:
        return None
    host = bundle["site"]["canonicalHost"]
    url = host + jpg["href"]
    return {
        "@type": "ImageObject",
        "@id": host + "/#portrait",
        "url": url,
        "contentUrl": url,
        "width": jpg["w"],
        "height": jpg["h"],
        "caption": PORTRAIT_CAPTION["pt-BR" if lang == "pt-BR" else "en"],
    }


def json_ld(bundle, lang: str, page_url: str, title: str, description: str, og_url: str, portrait_url: str, assets=None) -> str:
    host = bundle["site"]["canonicalHost"]
    profile = bundle["profile"]
    creds = bundle["credentials"]
    person_id = host + "/#person"
    website_id = host + "/#website"
    alumni = []
    for school in creds["education"]:
        alumni.append({
            "@type": "CollegeOrUniversity" if "MIT" in school["school"] or "IFSC" in school["school"] or "Universit" in school["school"] else "EducationalOrganization",
            "name": school["school"],
            "url": school["url"],
        })
    credentials = []
    for cert in creds["certifications"]:
        item = {
            "@type": "EducationalOccupationalCredential",
            "name": text(cert["name"], lang),
            "recognizedBy": {"@type": "Organization", "name": cert["issuer"]},
        }
        if cert.get("url"):
            item["url"] = cert["url"]
        credentials.append(item)
    person = {
        "@type": "Person",
        "@id": person_id,
        "name": profile["name"],
        "givenName": profile["givenName"],
        "additionalName": profile["additionalName"],
        "familyName": profile["familyName"],
        "jobTitle": job_titles(profile, lang),
        "description": text(profile["description"], lang),
        "url": host + "/",
        "email": "mailto:" + bundle["site"]["email"],
        "telephone": bundle["site"]["phoneHref"].replace("tel:", ""),
        "image": portrait_url,
        "sameAs": [url for url in bundle["site"]["sameAs"] if "youtube.com" not in url and "youtu.be" not in url],
        "subjectOf": talk_subjects(bundle, lang, assets),
        "worksFor": {
            "@type": "Organization",
            "name": profile["worksFor"]["name"],
            "url": profile["worksFor"]["url"],
            "sameAs": profile["worksFor"]["sameAs"],
            "description": text(
                next(company["summary"] for company in bundle["experience"]["companies"] if company["id"] == "segware"),
                lang,
            ),
        },
        "address": {
            "@type": "PostalAddress",
            "addressLocality": profile["location"]["locality"],
            "addressRegion": profile["location"]["region"],
            "addressCountry": profile["location"]["country"],
        },
        "alumniOf": alumni,
        "hasCredential": credentials,
        "knowsAbout": knows_about(profile, lang),
        "knowsLanguage": [text(item["name"], "en") for item in profile["languages"]],
    }
    awards = (bundle.get("footprint") or {}).get("awards") or {}
    award_list = awards.get(lang) or awards.get("en") or []
    if award_list:
        person["award"] = award_list
    profile_page = page_url.rstrip("/") in {host, f"{host}/pt-br"}
    portrait_obj = portrait_image_object(bundle, lang) if profile_page else None
    if portrait_obj:
        person["image"] = portrait_obj
    webpage = {
        "@type": ["WebPage", "ProfilePage"] if profile_page else "WebPage",
        "@id": page_url + "#webpage",
        "url": page_url,
        "name": title,
        "description": description,
        "isPartOf": {"@id": website_id},
        "about": {"@id": person_id},
        "inLanguage": "pt-BR" if lang == "pt-BR" else "en",
        "primaryImageOfPage": portrait_obj if portrait_obj else og_url,
    }
    if profile_page:
        webpage["mainEntity"] = {"@id": person_id}
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            person,
            {
                "@type": "WebSite",
                "@id": website_id,
                "url": host + "/",
                "name": profile["name"],
                "inLanguage": ["en", "pt-BR"],
                "publisher": {"@id": person_id},
            },
            webpage,
        ],
    }
    payload = json.dumps(graph, ensure_ascii=False).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{payload}</script>'


def language_script(path, alts, lang) -> str:
    js = """(function(){
document.addEventListener("click",function(e){
var a=e.target.closest&&e.target.closest(".lang a");
if(!a)return;
var l=(a.getAttribute("lang")||"").toLowerCase().indexOf("pt")===0?"pt-br":"en";
try{localStorage.setItem("lang",l);}catch(err){
if(l==="en"){var u=new URL(a.href);u.searchParams.set("lang","en");a.href=u.href;}
}
},true);"""
    if lang == "en" and path != "/404.html":
        js += """
var saved=null;
try{saved=localStorage.getItem("lang");}catch(e){}
var l=((navigator.languages&&navigator.languages[0])||navigator.language||"").toLowerCase();
if(saved===null&&l.indexOf("pt")===0&&location.hash!=="#nolang"&&!new URLSearchParams(location.search).has("lang")&&!/bot|crawl|spider|slurp|google-inspectiontool|googleother|mediapartners-google|lighthouse|facebookexternalhit|chatgpt-user|perplexity|claude-|anthropic|grokagent|embedly/i.test(navigator.userAgent||"")){
location.replace(TARGET+location.search+location.hash);
}""".replace("TARGET", json.dumps(alts["pt-BR"]))
    return "<script>" + js + ";})();</script>"


def head(bundle, *, lang, title, description, path, robots, css, ga, assets) -> str:
    site = bundle["site"]
    host = site["canonicalHost"]
    page_url = absolute(host, path)
    locale = site["locales"][lang]
    other = "pt-BR" if lang == "en" else "en"
    other_locale = site["locales"][other]
    # path is this page; alternates come from the caller via bundle["_alts"]
    alts = bundle["_alts"]
    links = [
        f'<link rel="canonical" href="{e(page_url)}">',
        f'<link rel="alternate" hreflang="en" href="{e(absolute(host, alts["en"]))}">',
        f'<link rel="alternate" hreflang="pt-BR" href="{e(absolute(host, alts["pt-BR"]))}">',
        f'<link rel="alternate" hreflang="x-default" href="{e(absolute(host, alts["en"]))}">',
    ]
    og_image = absolute(host, assets["og"])
    icons = [
        '<link rel="icon" href="/favicon.ico" sizes="any">',
        f'<link rel="icon" href="{e(assets["svg"])}" type="image/svg+xml">',
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
        '<link rel="manifest" href="/site.webmanifest">',
    ]
    metas = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{e(title)}</title>",
        f'<meta name="description" content="{e(description)}">',
        f'<meta name="author" content="{e(bundle["profile"]["name"])}">',
        f'<meta name="robots" content="{robots}">',
        '<meta name="theme-color" content="#10211e">',
        '<meta name="color-scheme" content="light dark">',
        '<meta name="referrer" content="strict-origin-when-cross-origin">',
        language_script(path, alts, lang),
        '<meta property="og:site_name" content="Igor Agenor Piovezan">',
        f'<meta property="og:type" content="{"profile" if path in ("/", "/pt-br/") else "website"}">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(description)}">',
        f'<meta property="og:url" content="{e(page_url)}">',
        f'<meta property="og:image" content="{e(og_image)}">',
        f'<meta property="og:image:width" content="{assets["og_w"]}">',
        f'<meta property="og:image:height" content="{assets["og_h"]}">',
        f'<meta property="og:image:alt" content="{e(title)}">',
        f'<meta property="og:locale" content="{e(locale["og"])}">',
        f'<meta property="og:locale:alternate" content="{e(other_locale["og"])}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{e(title)}">',
        f'<meta name="twitter:description" content="{e(description)}">',
        f'<meta name="twitter:image" content="{e(og_image)}">',
    ]
    if path in ("/", "/pt-br/"):
        metas.append('<meta property="profile:first_name" content="Igor">')
        metas.append('<meta property="profile:last_name" content="Piovezan">')
    portrait_url = absolute(host, assets["portrait"]) if assets.get("portrait") else og_image
    structured = json_ld(bundle, lang, page_url, title, description, og_image, portrait_url, assets)
    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{e(locale["html"])}"'
        f' data-show-tech="{e(ui(bundle, lang, "showAllTechnologies"))}"'
        f' data-show-logos="{e(ui(bundle, lang, "showAllLogos"))}"'
        f' data-show-less="{e(ui(bundle, lang, "showLess"))}">\n<head>\n'
        + "\n".join(metas)
        + "\n"
        + "\n".join(links)
        + "\n"
        + "\n".join(icons)
        + "\n"
        + structured
        + "\n"
        + ga
        + "\n<style>\n"
        + css
        + "\n</style>\n</head>\n"
    )


def header(bundle, lang, page_id) -> str:
    home = bundle["site"]["locales"][lang]["home"]
    other = "pt-BR" if lang == "en" else "en"
    other_path = bundle["_alts"][other]
    sections = (
        ("about", "navAbout"),
        ("pillars", "pillarsTitle"),
        ("igor", "igorTitle"),
        ("technologies", "navTechnologies"),
        ("world", "navWorld"),
        ("experience", "navExperience"),
        ("work", "navWork"),
        ("speaking", "navSpeaking"),
        ("footprint", "navFootprint"),
        ("background", "navBackground"),
    )
    nav = []
    for anchor, key in sections:
        href = f"#{anchor}" if page_id == "home" else f"{home}#{anchor}"
        nav.append(f'<a href="{e(href)}">{e(ui(bundle, lang, key))}</a>')
    notes_href = bundle["site"]["locales"][lang]["notes"]
    current = ' aria-current="page"' if page_id == "notes" else ""
    nav.append(f'<a href="{e(notes_href)}"{current}>{e(ui(bundle, lang, "navNotes"))}</a>')
    if page_id == "home":
        lang_current = f'<span aria-current="page" lang="{e(bundle["site"]["locales"][lang]["html"])}">{e(ui(bundle, lang, "langName"))}</span>'
    else:
        lang_current = f'<a href="{e(bundle["_alts"][lang])}" aria-current="page" lang="{e(bundle["site"]["locales"][lang]["html"])}">{e(ui(bundle, lang, "langName"))}</a>'
    other_html = bundle["site"]["locales"][other]["html"]
    switch = (
        f'<a href="{e(other_path)}" hreflang="{e(other_html)}" lang="{e(other_html)}">'
        f'{e(ui(bundle, lang, "switchTo"))}</a>'
    )
    return (
        f'<a class="skip" href="#content">{e(ui(bundle, lang, "skip"))}</a>'
        '<header class="site-header"><div class="wrap">'
        f'<a class="brand" href="{e(home)}">{e(bundle["profile"]["name"])}</a>'
        f'<nav class="nav" aria-label="{"Sections" if lang == "en" else "Seções"}">' + "".join(nav) + "</nav>"
        f'<div class="lang">{lang_current}{switch}</div>'
        "</div></header>"
    )


def footer(bundle, lang, assets) -> str:
    site = bundle["site"]
    privacy = site["locales"][lang]["privacy"]
    notes = site["locales"][lang]["notes"]
    return (
        '<footer class="site-footer"><div class="wrap">'
        f'<p>{e(ui(bundle, lang, "footerNote"))}</p>'
        f'<p>{e(ui(bundle, lang, "connect"))}</p>'
        '<p class="profile-links">'
        f'<a href="{e(privacy)}">{e(ui(bundle, lang, "privacy"))}</a>'
        f'<a href="{e(notes)}">{e(ui(bundle, lang, "navNotes"))}</a>'
        f'{marked_link(assets, site["linkedin"], "LinkedIn", "linkedin")}'
        f'{marked_link(assets, site["github"], "GitHub", "github")}'
        f'<a href="mailto:{e(site["email"])}">{e(site["email"])}</a>'
        f'<a href="{e(site["phoneHref"])}">{e(site["phone"])}</a>'
        f'{cv_links(assets)}'
        "</p></div></footer>"
    )


def consent(bundle, lang) -> str:
    privacy = bundle["site"]["locales"][lang]["privacy"]
    return (
        '<div id="igor-consent" class="consent" hidden>'
        f'<p id="igor-consent-title"><strong>{e(ui(bundle, lang, "consentTitle"))}</strong></p>'
        f'<p>{e(ui(bundle, lang, "consentBody"))} '
        f'<a href="{e(privacy)}">{e(ui(bundle, lang, "privacy"))}</a>.</p>'
        '<div class="consent-actions">'
        f'<button type="button" data-consent="granted">{e(ui(bundle, lang, "consentAccept"))}</button>'
        f'<button type="button" data-consent="denied">{e(ui(bundle, lang, "consentDecline"))}</button>'
        "</div></div>"
    )


def paras(items, lang) -> str:
    return "".join(f"<p>{e(text(item, lang))}</p>" for item in items)


def chips(items) -> str:
    if not items:
        return ""
    lis = "".join(f"<li>{e(item)}</li>" for item in items)
    return f'<ul class="chips">{lis}</ul>'


def job_titles(profile, lang: str):
    titles = [text(profile["jobTitle"], lang)]
    tagline_items = (profile.get("tagline") or {}).get(lang) or []
    if tagline_items and tagline_items[0] not in titles:
        titles.append(tagline_items[0])
    return titles


def knows_about(profile, lang: str) -> list:
    topics = profile.get("knowsAbout")
    if isinstance(topics, dict):
        localized = topics.get(lang) or topics.get("en") or []
        if localized:
            return localized
    return list(profile["featuredSkills"])


def tagline_list(bundle, lang: str) -> str:
    items = (bundle["profile"].get("tagline") or {}).get(lang) or []
    if not items:
        return ""
    label = ui(bundle, lang, "taglineLabel")
    lis = "".join(f"<li>{e(item)}</li>" for item in items)
    return f'<ul class="tagline" aria-label="{e(label)}">{lis}</ul>'


def plain_chip(name: str) -> str:
    return f'<span class="logo-chip"><span class="mark-name">{e(name)}</span></span>'


def stack_block(bundle, assets, lang, items) -> str:
    """One chip per résumé entry, in LinkedIn order. Nothing is dropped because another role already showed it."""
    if not items:
        return ""
    catalog = {}
    for group in bundle["stack"]:
        for item in group["items"]:
            catalog.setdefault(item["name"], item)
    chips = []
    for name in items:
        source = dict(catalog.get(name) or {"name": name})
        source["name"] = name
        chips.append(stack_chip(assets, source) or plain_chip(name))
    label = ui(bundle, lang, "technologies")
    return f'<p class="eyebrow">{e(label)}</p><div class="stack-logos">{"".join(chips)}</div>'


CHAPTER = {
    "about": "01",
    "pillars": "02",
    "igor": "03",
    "technologies": "04",
    "world": "05",
    "experience": "06",
    "work": "07",
    "speaking": "08",
    "footprint": "09",
    "background": "10",
    "notes": "11",
}

GLYPHS = {
    "aws": """<svg viewBox="0 0 400 280" fill="none" aria-hidden="true"><path d="M48 86h304M48 140h304M48 194h304" stroke="currentColor" stroke-width="1.25"/><rect x="168" y="58" width="64" height="164" stroke="currentColor" stroke-width="1.25"/><circle cx="200" cy="140" r="5" fill="currentColor"/></svg>""",
    "ai": """<svg viewBox="0 0 400 280" fill="none" aria-hidden="true"><path d="M250 64l78 42-18 86-96 22 8-74z" stroke="currentColor" stroke-width="1.25"/><path d="M250 64l48 96M328 106L232 214" stroke="currentColor" stroke-width="1.25"/><circle cx="250" cy="64" r="4" fill="currentColor"/><circle cx="328" cy="106" r="3.5" fill="currentColor"/><circle cx="310" cy="192" r="3.5" fill="currentColor"/><circle cx="232" cy="214" r="3" fill="currentColor"/><circle cx="286" cy="132" r="2.5" fill="currentColor"/></svg>""",
    "cloud": """<svg viewBox="0 0 400 280" fill="none" aria-hidden="true"><rect x="150" y="48" width="196" height="46" rx="8" stroke="currentColor" stroke-width="1.25"/><rect x="118" y="112" width="220" height="46" rx="8" stroke="currentColor" stroke-width="1.25"/><rect x="176" y="176" width="168" height="46" rx="8" stroke="currentColor" stroke-width="1.25"/></svg>""",
    "iot": """<svg viewBox="0 0 400 280" fill="none" aria-hidden="true"><circle cx="250" cy="140" r="78" stroke="currentColor" stroke-width="1.25"/><circle cx="250" cy="140" r="44" stroke="currentColor" stroke-width="1.25"/><circle cx="250" cy="140" r="4" fill="currentColor"/><circle cx="250" cy="62" r="3.5" fill="currentColor"/><circle cx="318" cy="176" r="3.5" fill="currentColor"/><circle cx="186" cy="186" r="3.5" fill="currentColor"/><circle cx="196" cy="86" r="3" fill="currentColor"/></svg>""",
    "data": """<svg viewBox="0 0 400 280" fill="none" aria-hidden="true"><path d="M70 214h270" stroke="currentColor" stroke-width="1.25"/><path d="M96 214V156M132 214V124M168 214V88M204 214V132M240 214V64M276 214V108M312 214V148" stroke="currentColor" stroke-width="1.5"/></svg>""",
    "security": """<svg viewBox="0 0 400 280" fill="none" aria-hidden="true"><path d="M200 48l92 36v62c0 58-40 96-92 112-52-16-92-54-92-112V84z" stroke="currentColor" stroke-width="1.25"/><path d="M200 108v64" stroke="currentColor" stroke-width="1.25"/></svg>""",
    "languages": """<svg viewBox="0 0 400 280" fill="none" aria-hidden="true"><path d="M150 84l-46 112M196 196L150 84M118 150h64M250 84h86M250 140h70M250 196h86" stroke="currentColor" stroke-width="1.25"/></svg>""",
    "web": """<svg viewBox="0 0 400 280" fill="none" aria-hidden="true"><rect x="78" y="64" width="168" height="120" stroke="currentColor" stroke-width="1.25"/><path d="M78 92h168" stroke="currentColor" stroke-width="1.25"/><rect x="262" y="88" width="64" height="112" rx="8" stroke="currentColor" stroke-width="1.25"/></svg>""",
    "practice": """<svg viewBox="0 0 400 280" fill="none" aria-hidden="true"><circle cx="200" cy="108" r="22" stroke="currentColor" stroke-width="1.25"/><path d="M156 196c8-32 80-32 88 0" stroke="currentColor" stroke-width="1.25"/><circle cx="128" cy="124" r="14" stroke="currentColor" stroke-width="1.25"/><circle cx="272" cy="124" r="14" stroke="currentColor" stroke-width="1.25"/></svg>""",
}


def h2(number: str, label: str) -> str:
    return f'<h2 class="reveal"><span class="chap-no" aria-hidden="true">{e(number)}</span>{e(label)}</h2>'


def youtube_id(url: str) -> str:
    if not url:
        return ""
    match = re.search(r"(?:v=|youtu\.be/)([\w-]{6,})", url)
    return match.group(1) if match else ""


def still_by_url(assets, url: str):
    return (assets.get("stills") or {}).get(youtube_id(url))


def still_img(still, lazy: bool = True) -> str:
    return img_tag(still, alt="", lazy=lazy)


def seal_label(title: str, issuer: str) -> str:
    blob = f"{title} {issuer}".lower()
    if "aws" in blob or "amazon" in blob:
        return "AWS"
    if "mongo" in blob:
        return "MDB"
    if "mit" in blob:
        return "MIT"
    letters = "".join(ch for ch in issuer if ch.isalnum())
    return (letters[:3] or "REC").upper()


def require_locale(value, where: str) -> None:
    if not isinstance(value, dict) or not value.get("en") or not value.get("pt-BR"):
        raise SystemExit(f"missing en/pt-BR copy in {where}")


def resolve_stage(bundle, stage, lang: str) -> dict:
    source = stage.get("source")
    if source == "company":
        company = next(item for item in bundle["experience"]["companies"] if item["id"] == stage["id"])
        line = text(stage["line"], lang) if stage.get("line") else text(company["summary"], lang)
        return {"name": company["name"], "url": company["url"], "line": line}
    if source == "education":
        school = next(item for item in bundle["credentials"]["education"] if item["school"] == stage["school"])
        line = text(stage["line"], lang) if stage.get("line") else text(school["degree"], lang)
        return {"name": school["school"], "url": school["url"], "line": line}
    if source == "custom":
        require_locale(stage.get("line"), stage.get("id") or "stage")
        return {"name": stage["name"], "url": stage["url"], "line": text(stage["line"], lang)}
    raise SystemExit(f"unknown stage source: {source}")


def validate_chapters(chapters: dict) -> None:
    techs = chapters.get("technologies") or []
    expected = ["practice", "aws", "cloud", "data", "languages", "ai", "web", "security", "iot"]
    if [item.get("id") for item in techs] != expected:
        raise SystemExit("technology chapters must stay in the nine theme boxes")
    for item in techs:
        if item["id"] not in GLYPHS:
            raise SystemExit(f"missing glyph for {item['id']}")
        require_locale(item.get("name"), item["id"])
        require_locale(item.get("line"), item["id"])
    for stage in chapters.get("stages") or []:
        if stage.get("tier") not in ("primary", "secondary"):
            raise SystemExit("stage tier must be primary or secondary")
        if stage.get("line"):
            require_locale(stage.get("line"), stage.get("id") or stage.get("school") or "stage")


def logo_chip(assets, logo_id: str, labeled: bool = False, label: str = "", alt: str | None = None, inline: bool = False) -> str:
    logo = (assets.get("logos") or {}).get(logo_id or "")
    if not logo:
        return ""
    tone = " on-dark" if logo.get("chip") == "dark" else ""
    visible = label or logo.get("name") or ""
    if alt is None:
        alt = "" if labeled or inline else visible
    name = f'<span class="mark-name">{e(visible)}</span>' if labeled and visible else ""
    kind = " is-inline" if inline else ""
    if str(logo_id).startswith("icon-"):
        kind += " is-icon"
    if logo.get("mono"):
        kind += " is-mono"
    return (
        f'<span class="logo-chip{tone}{kind}">'
        f'{img_tag(logo, alt=alt, class_name="logo")}'
        f"{name}</span>"
    )


def org_marks(assets, *logo_ids: str) -> str:
    chips = []
    seen = set()
    for logo_id in logo_ids:
        if not logo_id or logo_id in seen:
            continue
        seen.add(logo_id)
        chip = logo_chip(assets, logo_id, alt="")
        if not chip:
            raise SystemExit(f"missing logo file for {logo_id}")
        chips.append(chip)
    if not chips:
        return ""
    return f'<div class="org-marks">{"".join(chips)}</div>'


def marked_link(assets, href: str, label: str, logo_id: str, extra: str = "") -> str:
    icon = logo_chip(assets, logo_id, inline=True, alt="")
    if logo_id and not icon:
        raise SystemExit(f"missing logo file for {logo_id}")
    return f'<a href="{e(href)}"{extra}>{icon}{e(label)}</a>'


COMPANY_LOGOS = {
    "segware": "segware",
    "ace": "ace",
    "dva": "mercedes",
}

ISSUER_LOGOS = {
    "Amazon Web Services (AWS)": "aws",
    "AWS": "aws",
    "MIT Professional Education": "mit",
    "MongoDB": "mongodb",
    "Centro Universitário Municipal de São José": "usj",
    "IFSC, Instituto Federal de Santa Catarina": "ifsc",
    "ACE English Malta": "ace",
    "RealCloud": "realcloud",
    "NetSeg": "netseg",
    "IT Forum": "itforum",
    "Portal Security Brasil": "portalsecurity",
    "TI Inside": "tiinside",
    "Engenharia é:": "engenhariae",
    "IA Brasil Notícias": "iabrasil",
    "Credly": "credly",
    "Pensador": "pensador",
    "Dale Carnegie Training": "dale",
    "Segware": "segware",
    "DVA Mercedes-Benz": "mercedes",
    "LinkedIn": "linkedin",
}

STACK_LOGOS = {
    "WebAssembly": "webassembly",
    "Thymeleaf": "thymeleaf",
    "WildFly": "wildfly",
    "WebRTC": "webrtc",
    "AngularJS": "angular",
    "Polymer": "polymerproject",
    "Apigility": "apigility",
    "Apache Samza": "samza",
    "Microsoft SQL Server": "sqlserver",
    "QuickSight": "aws",
    "Power BI": "powerbi",
    "SQL Server": "sqlserver",
    "H2": "h2database",
    "Memcached": "memcached",
    "PrestoDB": "presto",
    "Datomic": "datomic",
    "OCI": "oci",
    "Squid": "squid",
    "HHVM": "hhvm",
    "Hyper-V": "microsoft",
    "IIS": "microsoft",
    "Cacti": "cacti",
    "Spiceworks": "spiceworks",
    "Elastix": "elastix",
    "BIND9": "isc",
    "Roundcube": "roundcube",
    "Windows Server": "windowsserver",
    "Active Directory": "microsoft",
    "iptables": "netfilter",
    "OWASP Top Ten": "owasp",
        "xAI (Grok, Grok Bot, Grok Build)": "xai",
        "Kiro": "kiro",
        "Kiro Crew": "kiro",
        "Kiro CLI": "kiro",
        "Kiro Bot": "kiro",
    "Opus": "anthropic",
    "Nova Micro": "aws-nova",
    "Grok": "xai",
    "Spark": "apachespark",
    "Hive": "apachehive",
    "Apache Hive": "apachehive",
    "SageMaker": "aws-sagemaker",
    "SageMaker Studio": "aws-sagemaker",
    "PyTorch on AWS": "pytorch",
    "Rekognition": "aws-rekognition",
    "DevOps Guru for RDS": "aws-devops-guru",
    "S3 Glacier Instant Retrieval": "aws-glacier",
    "EBS Snapshot Archive": "aws-ebs",
    "FSx": "aws",
    "Management Console": "aws",
    "Management Console Mobile": "aws",
    "Zend Framework": "zend",
    "jQuery Mobile": "jquery",
    "jQuery UI": "jquery",
    "PHP CLI": "php",
    "HipHop": "hhvm",
    "Windows Server DNS": "windowsserver",
    "Aurora MySQL": "aws-aurora",
    "Aurora Postgres": "aws-aurora",
    "Aurora Postgres Babelfish": "aws-aurora",
    "AWS Athena": "aws-athena",
    "HLS": "icon-play",
    "Apache Samza": "samza",
    "Drogon": "drogon",
    "Inferentia": "aws-neuron",
    "PHPUnit": "phpunit",
    "FinOps": "finops",
    "Backup": "aws-backup",
    "VPN": "aws-vpn",
    "AV1": "aomedia",
    "Columnar storage (Parquet, ORC)": ("apacheparquet", "orc"),
    "HTTP": "icon-globe",
    "WebSocket": "icon-radio",
    "Compass": "icon-compass",
    "REST": "icon-arrow-left-right",
    "RPC": "icon-cable",
    "SOAP": "icon-file-code",
    "WebSockets": "icon-radio",
    "M3": "icon-activity",
    "Big data": "icon-database",
    "Indexing": "icon-list-ordered",
    "Data warehouse": "icon-warehouse",
    "Data analytics": "icon-chart-column",
    "NoSQL": "icon-database",
    "PL/SQL": "icon-database",
    "SQL": "icon-database",
    "Data Lakes": "icon-waves",
    "CI/CD": "icon-git-branch",
    "Blue/green": "icon-split",
    "Canary releases": "icon-bird",
    "DevOps": "icon-infinity",
    "Samba": "icon-folder-tree",
    "SNMP": "icon-activity",
    "SMB": "icon-folder",
    "NFS": "icon-folder-open",
    "SNEP": "icon-phone",
    "Postfix": "icon-mail",
    "Containers": "icon-box",
    "Cloud Computing": "icon-cloud",
    "Multi-Cloud": "icon-cloudy",
    "PaaS": "icon-layers",
    "Networking": "icon-network",
    "LGPD": "icon-shield",
    "GDPR": "icon-shield",
    "Data mapping": "icon-map",
    "Personal data disposal": "icon-trash-2",
    "Privacy policy": "icon-file-lock",
    "Terms of use": "icon-scroll-text",
    "SAST": "icon-scan-search",
    "DAST": "icon-scan",
    "SIEM": "icon-radar",
    "IDS/IPS": "icon-shield-alert",
    "RBAC": "icon-key-round",
    "EDR": "icon-shield-check",
    "XDR": "icon-shield-plus",
    "MDR": "icon-headset",
    "DLP": "icon-lock",
    "Vulnerability assessment and penetration testing": "icon-bug",
    "SOAR": "icon-workflow",
    "Data privacy protocols": "icon-lock",
    "Information Security": "icon-shield",
    "Cybersecurity": "icon-shield",
    "Cloud Security": "icon-cloud",
    "Application Security": "icon-app-window",
    "Security Architecture": "icon-blocks",
    "Data Protection": "icon-lock",
    "Compliance": "icon-clipboard-check",
    "Identity and Access Management": "icon-fingerprint",
    "Electronic Security": "icon-cctv",
    "Access Control": "icon-door-open",
    "Firewalls": "icon-shield",
    "Spec-driven development": "icon-file-text",
    "Small language and video models": "icon-bot",
    "Multi-model code review": "icon-git-pull-request",
    "Agentic workflows": "icon-bot",
    "AI first": "icon-sparkles",
    "Context engineering": "icon-braces",
    "Prompt engineering": "icon-message-square",
    "Guardrails": "icon-fence",
    "AI ethics": "icon-scale",
    "Bias mitigation": "icon-scale",
    "Knowledge engineering": "icon-book-open",
    "Predictive analysis": "icon-trending-up",
    "Supervised learning": "icon-graduation-cap",
    "Artificial Intelligence (AI)": "icon-brain",
    "Machine Learning": "icon-brain",
    "Deep Learning": "icon-brain",
    "Large Language Models": "icon-message-square-text",
    "MLOps": "icon-infinity",
    "Computer Vision": "icon-eye",
    "Natural Language Processing": "icon-languages",
    "Agentic AI": "icon-bot",
    "Multi-Agent Systems": "icon-users",
    "Kanban": "icon-kanban",
    "OKR": "icon-target",
    "KPI": "icon-gauge",
    "Solution architecture": "icon-boxes",
    "IT governance": "icon-landmark",
    "Change management": "icon-refresh-cw",
    "Multithreading": "icon-cpu",
    "Parallel computing": "icon-cpu",
    "Memory management": "icon-memory-stick",
    "Distributed state": "icon-share-2",
    "Non-blocking asynchronous architectures": "icon-zap",
    "Reactive programming": "icon-zap",
    "Functional programming": "icon-square-function",
    "Horizontal scalability": "icon-move-horizontal",
    "Services and microservices": "icon-boxes",
    "Monoliths": "icon-box",
    "TDD": "icon-test-tube",
    "Unit, integration, and end-to-end tests": "icon-test-tube",
    "Load tests": "icon-gauge",
    "Multi-region architecture": "icon-globe",
    "SaaS": "icon-cloud",
    "TCP": "icon-arrow-right-left",
    "UDP": "icon-arrow-right",
    "H.264": "icon-clapperboard",
    "H.265": "icon-clapperboard",
    "VP9": "icon-film",
    "HLS": "icon-play",
    "Design patterns": "icon-shapes",
    "Microservices": "icon-boxes",
    "OpenCart": "icon-shopping-cart",
    "Responsive design": "icon-smartphone",
    "Technology Management": "icon-settings",
    "Engineering Management": "icon-wrench",
    "Technical Leadership": "icon-users",
    "Engineering Leadership": "icon-users",
    "Strategic Planning": "icon-map",
    "Product Management": "icon-package",
    "Project Management": "icon-kanban",
    "People Management": "icon-users",
    "Team Building": "icon-users-round",
    "Mentoring": "icon-graduation-cap",
    "Talent Development": "icon-sprout",
    "Stakeholder Management": "icon-handshake",
    "Executive Communication": "icon-megaphone",
    "Decision Making": "icon-scale",
    "Critical Thinking": "icon-lightbulb",
    "Problem Solving": "icon-puzzle",
    "Negotiation": "icon-handshake",
    "Roadmapping": "icon-map",
    "Financial Operations": "icon-coins",
    "Cost Optimization": "icon-trending-down",
    "Cloud Financial Management": "icon-cloud",
    "Budget Management": "icon-wallet",
    "Vendor Management": "icon-store",
    "Contract Negotiation": "icon-file-pen",
    "Leadership": "icon-users",
    "Technical Vision": "icon-telescope",
    "Financial Analysis": "icon-chart-line",
    "High Throughput": "icon-gauge",
    "SDLC": "icon-repeat",
    "Software Architecture": "icon-blocks",
    "System Architecture": "icon-blocks",
    "Enterprise Architecture": "icon-building-2",
    "Cloud Architecture": "icon-cloud",
    "System Design": "icon-pen-tool",
    "Distributed Systems": "icon-network",
    "Event-Driven Architecture": "icon-zap",
    "Platform Engineering": "icon-layers",
    "Site Reliability Engineering": "icon-heart-pulse",
    "SRE": "icon-heart-pulse",
    "Infrastructure as Code": "icon-file-code",
    "Observability": "icon-eye",
    "Monitoring": "icon-activity",
    "Incident Response": "icon-siren",
    "High Availability": "icon-badge-check",
    "Software Development": "icon-code",
    "Full-Stack Development": "icon-layers",
    "Backend Development": "icon-server",
    "API Design": "icon-braces",
    "Automation": "icon-bot",
    "Video Streaming": "icon-play",
    "VoIP": "icon-phone",
    "PropTech": "icon-building",
    "Smart Buildings": "icon-building",
    "Telecommunications": "icon-radio-tower",
    "Computer Networks": "icon-network",
}


def stack_logo_ids(item: dict) -> list[str]:
    explicit = item.get("logo") or ""
    if explicit:
        return [explicit]
    mapped = STACK_LOGOS.get(item["name"])
    if not mapped:
        return []
    if isinstance(mapped, str):
        return [mapped]
    return list(mapped)


def stack_chip(assets, item: dict) -> str:
    ids = stack_logo_ids(item)
    if not ids:
        return ""
    if len(ids) == 1:
        chip = logo_chip(assets, ids[0], labeled=True, label=item["name"])
        if not chip:
            raise SystemExit(f"missing logo file for {ids[0]}")
        return chip
    images = []
    for logo_id in ids:
        logo = (assets.get("logos") or {}).get(logo_id)
        if not logo:
            raise SystemExit(f"missing logo file for {logo_id}")
        images.append(img_tag(logo, alt="", class_name="logo"))
    return (
        '<span class="logo-chip">'
        f'<span class="logo-pair">{"".join(images)}</span>'
        f'<span class="mark-name">{e(item["name"])}</span>'
        "</span>"
    )


def talk_logo_ids(item: dict) -> list[str]:
    url = item.get("url") or ""
    title = (item.get("title") or {}).get("en") or ""
    blob = f"{url} {title}".lower()
    ids = []
    if "realcloud" in blob or "real cloud" in blob:
        ids.append("realcloud")
    if "netseg" in blob or "yrm7_oimay8" in blob:
        ids.append("netseg")
    if "typ" in url.lower() or "25 years" in blob or "eletrônica" in ((item.get("title") or {}).get("pt-BR") or "").lower():
        ids.append("segware")
    if "isc brasil" in blob and "iscbrasil" not in ids:
        ids.append("iscbrasil")
    return ids


def extra_logo_ids(blob: str) -> list[str]:
    low = blob.lower()
    ids = []
    if "isc brasil" in low:
        ids.append("iscbrasil")
    if "exposec" in low:
        ids.append("exposec")
    return ids


def validate_stack(bundle) -> None:
    """The same technology may appear in every group it belongs to. Role lists are separate."""
    expected = ["practice", "aws", "cloud", "data", "languages", "ai", "web", "security", "iot"]
    if [group["id"] for group in bundle["stack"]] != expected:
        raise SystemExit("stack groups must follow the nine theme boxes")
    for group in bundle["stack"]:
        if not group["items"]:
            raise SystemExit(f"empty technology group: {group['id']}")


# Every theme box is a chapter card. Nothing is repeated as a second heading.
MERGED_STACK_GROUPS = {
    "ai": "ai",
    "aws": "aws",
    "cloud": "cloud",
    "data": "data",
    "iot": "iot",
    "security": "security",
    "languages": "languages",
    "web": "web",
    "practice": "practice",
}


def canon_name(name: str) -> str:
    key = " ".join((name or "").casefold().split())
    if key.startswith("anthropic"):
        return "anthropic"
    if key in {"google cloud", "gcp"}:
        return "gcp"
    return key


def mark_visible_name(assets, item) -> str:
    if isinstance(item, dict):
        return item.get("name") or ""
    logo = (assets.get("logos") or {}).get(item or "")
    return (logo or {}).get("name") or str(item or "")


def stack_group_body(assets, group: dict, leading: list | None = None) -> str:
    """Dedupe only inside this group. The same name may also appear in another group."""
    chips = list(leading or [])
    seen = set()
    for item in group["items"]:
        key = canon_name(item["name"])
        if key in seen:
            continue
        seen.add(key)
        chip = stack_chip(assets, item)
        if group["id"] == "practice" and chip:
            logo_id = (stack_logo_ids(item) or [""])[0]
            if logo_id and not str(logo_id).startswith("icon-") and logo_id != "finops":
                chip = ""
        chips.append(chip or plain_chip(item["name"]))
    if not chips:
        return ""
    return f'<div class="stack-logos">{"".join(chips)}</div>'


def render_stack_catalog(bundle, lang, assets) -> str:
    groups = []
    for group in bundle["stack"]:
        if group["id"] in MERGED_STACK_GROUPS:
            continue
        body = stack_group_body(assets, group)
        if not body:
            continue
        groups.append(
            f'<div class="stack-group"><h3>{e(text(group["title"], lang))}</h3>{body}</div>'
        )
    return "".join(groups)


def mark_row(assets, ids, class_name: str) -> str:
    chips = []
    seen = set()
    for item in ids or []:
        key = canon_name(mark_visible_name(assets, item))
        if not key or key in seen:
            continue
        if isinstance(item, dict):
            chip = logo_chip(assets, item.get("logo") or "", labeled=True, label=item.get("name") or "")
        else:
            chip = logo_chip(assets, item, labeled=True)
        if not chip:
            continue
        seen.add(key)
        chips.append(chip)
    if not chips:
        return ""
    return f'<div class="{class_name}">{"".join(chips)}</div>'


def badge_for(assets, url: str):
    for badge in assets.get("badges") or []:
        if badge.get("match") and badge["match"] in (url or ""):
            return badge
    return None


def hero_headline(profile, lang) -> str:
    """The exact LinkedIn headline. Each pipe stays at the end of its line, never at the start of the next."""
    parts = [part.strip() for part in text(profile["headline"], lang).split("|") if part.strip()]
    sep = '<span class="sep" aria-hidden="true"> |</span>'
    spans = [f"<span>{e(part)}{sep if i < len(parts) - 1 else ''}</span>" for i, part in enumerate(parts)]
    return '<p class="hero-headline">' + " ".join(spans) + "</p>"


def render_hero(bundle, lang, assets) -> str:
    profile = bundle["profile"]
    ready = bool(assets.get("portrait"))
    if ready:
        picture = assets["portrait_img"]
        alt = text(assets.get("portrait_alt") or profile["name"], lang)
        caption = ui(bundle, lang, "portraitReadyCaption")
        frame = "portrait is-photo"
        kicker = ""
        frame_style = f' style="--frame-max: {frame_max(picture["w"], picture["h"], 3, 4)}px"'
    else:
        picture = assets["hero_img"]
        alt = (
            "Nameplate reading Igor Agenor Piovezan, CTO at Segware"
            if lang == "en"
            else "Cartão com o nome Igor Agenor Piovezan, CTO na Segware"
        )
        caption = ui(bundle, lang, "portraitCaption")
        frame = "portrait is-slot"
        kicker = f'<span class="slot-kicker">{e(ui(bundle, lang, "portraitReserved"))}</span>'
        frame_style = ""
    stats = "".join(
        f'<li><strong>{e(item["value"])}</strong><span>{e(text(item["label"], lang))}</span></li>'
        for item in profile["impact"]
    )
    employer = org_marks(assets, "segware")
    return (
        '<section class="hero"><div class="wrap hero-layout">'
        f'<figure class="{frame}">'
        f'<div class="portrait-frame"{frame_style}>'
        f'{img_tag(picture, alt=alt, class_name="portrait-img", lazy=False, priority=True)}'
        "</div>"
        f"<figcaption>{kicker}{e(caption)}</figcaption>"
        "</figure>"
        '<div class="hero-copy">'
        f'<p class="kicker">{e(text(profile["jobTitle"], lang))}, {e(profile["worksFor"]["name"])}</p>'
        f'<div class="hero-employer">{employer}</div>'
        '<h1><span class="name-line">Igor Agenor</span> <span class="name-line">Piovezan</span></h1>'
        f'{hero_headline(profile, lang)}'
        f'<p class="who-q">{e(ui(bundle, lang, "whoQuestion"))}</p>'
        f'<p class="who">{e(text(profile.get("heroLead") or profile["description"], lang))}</p>'
        f'<p class="lede">{e(text(profile["location"]["label"], lang))}</p>'
        '<p class="hero-actions">'
        f'{marked_link(assets, bundle["site"]["linkedin"], "LinkedIn", "linkedin")}'
        f'<a href="mailto:{e(bundle["site"]["email"])}">{e(bundle["site"]["email"])}</a>'
        f'<a href="{e(bundle["site"]["phoneHref"])}">{e(bundle["site"]["phone"])}</a>'
        f'<a href="{e(bundle["site"]["whatsapp"])}" rel="noopener noreferrer">{e(ui(bundle, lang, "whatsapp"))}</a>'
        f'{cv_links(assets, lang)}'
        f'<a href="#igor">{e(ui(bundle, lang, "publicStills"))}</a>'
        "</p></div>"
        f'<ul class="proof" aria-label="{e(ui(bundle, lang, "impactTitle"))}">{stats}</ul>'
        "</div>"
        '<div class="wrap hero-context">'
        '<button type="button" class="replay">'
        f'{e(ui(bundle, lang, "replayEntrance"))}</button>'
        "</div></section>"
    )


def render_igor(bundle, lang, assets) -> str:
    cards = []
    for item in bundle["footprint"]["talks"]:
        still = still_by_url(assets, item["url"])
        if not still:
            continue
        when = footprint_when(item.get("date") or "", lang)
        brand = org_marks(assets, *talk_logo_ids(item))
        watch = logo_chip(assets, "youtube", inline=True, alt="") + e(ui(bundle, lang, "watchYouTube"))
        cards.append(
            f'<a class="still reveal" href="{e(item["url"])}" rel="noopener noreferrer">'
            f'<span class="still-media" style="--frame-max: {frame_max(still["w"], still["h"], 16, 9)}px">'
            f'{still_img(still)}'
            '<span class="play" aria-hidden="true"></span>'
            "</span><span class=\"still-copy\">"
            f"{brand}"
            f"<strong>{e(text(item['title'], lang))}</strong>"
            f'<span class="muted">{watch}'
            f'{(" · " + e(when)) if when else ""}</span>'
            "</span></a>"
        )
    return (
        f'<section id="igor"><div class="wrap">{h2(CHAPTER["igor"], ui(bundle, lang, "igorTitle"))}'
        f'<p class="lede reveal">{e(ui(bundle, lang, "igorLead"))}</p>'
        f'<div class="film">{"".join(cards)}</div>'
        f'<h3>{e(ui(bundle, lang, "photoTitle"))}</h3>'
        f'<p class="lede reveal">{e(ui(bundle, lang, "photoLead"))}</p>'
        f'<div class="photo-grid">{"".join(render_photo(photo, lang) for photo in assets.get("photos") or [])}</div>'
        "</div></section>"
    )


def render_photo(photo, lang: str) -> str:
    source = photo.get("source") or ""
    linked = source.startswith("http://") or source.startswith("https://")
    alt = "" if linked else text(photo.get("alt") or {}, lang)
    shown = photo
    if photo.get("fallback"):
        shown = dict(photo)
        shown["src"] = photo["fallback"]
        shown["src2"] = ""
    image = img_tag(shown, alt=alt, focus=photo.get("focus") or "")
    sources = ""
    if photo.get("avif"):
        sources += f'<source srcset="{e(photo["avif"])}" type="image/avif">'
    webp = photo.get("src2") or photo.get("src")
    if webp and photo.get("fallback"):
        sources += f'<source srcset="{e(webp)}" type="image/webp">'
    if sources:
        image = f"<picture>{sources}{image}</picture>"
    frame = (
        f'<span class="photo-frame" style="--frame-max: {frame_max(photo["w"], photo["h"], 4, 5)}px">'
        f"{image}</span>"
    )
    caption = e(text(photo["caption"], lang))
    if linked:
        return (
            f'<a class="photo reveal" href="{e(source)}" rel="noopener noreferrer">'
            f"{frame}<span class=\"photo-caption\">{caption}</span></a>"
        )
    return (
        f'<figure class="photo reveal">{frame}'
        f'<figcaption class="photo-caption">{caption}</figcaption></figure>'
    )


def render_technologies(bundle, lang, assets) -> str:
    groups = {group["id"]: group for group in bundle["stack"]}
    cards = []
    for index, item in enumerate(bundle["chapters"]["technologies"], start=1):
        wide = " tech-card-wide" if index == 1 else ""
        marks = item.get("marks") or []
        catalog = groups.get(item["id"]) if item["id"] in MERGED_STACK_GROUPS else None
        catalog_names = {canon_name(entry["name"]) for entry in (catalog or {}).get("items") or []}
        visible_marks = []
        seen_here = set()
        for mark in marks:
            key = canon_name(mark_visible_name(assets, mark))
            if not key or key in seen_here or key in catalog_names:
                continue
            seen_here.add(key)
            visible_marks.append(mark)
        row = mark_row(assets, visible_marks, "tech-marks") if visible_marks else ""
        if row:
            art = ""
            extra = row
            wide += " has-marks"
        elif item.get("logo"):
            art = f'<div class="tech-art tech-mark">{logo_chip(assets, item["logo"])}</div>'
            extra = ""
        else:
            art = f'<div class="tech-art">{GLYPHS[item["id"]]}</div>'
            extra = ""
        if catalog:
            extra += stack_group_body(assets, catalog)
            wide += " has-catalog"
        cards.append(
            f'<article class="tech-card reveal{wide}">'
            f"{art}"
            f'<p class="index">{index:02d}</p>'
            f'<h3>{e(text(item["name"], lang))}</h3>'
            f'<p>{e(text(item["line"], lang))}</p>'
            f"{extra}"
            "</article>"
        )
    return (
        f'<section class="band" id="technologies"><div class="wrap">'
        f'{h2(CHAPTER["technologies"], ui(bundle, lang, "technologiesTitle"))}'
        f'<p class="lede reveal">{e(ui(bundle, lang, "technologiesLead"))}</p>'
        f'<div class="tech-grid">{"".join(cards)}</div>'
        f"{render_stack_catalog(bundle, lang, assets)}"
        "</div></section>"
    )


def render_world(bundle, lang, assets) -> str:
    primary = []
    secondary = []
    number = 0
    for stage in bundle["chapters"]["stages"]:
        number += 1
        item = resolve_stage(bundle, stage, lang)
        plate = (
            '<article class="plate reveal">'
            f'{org_marks(assets, stage.get("logo") or "")}'
            f'<p class="plate-index" aria-hidden="true">{number:02d}</p>'
            f'<h3><a href="{e(item["url"])}" rel="noopener noreferrer">{e(item["name"])}</a></h3>'
            f'<p>{e(item["line"])}</p>'
            "</article>"
        )
        if stage["tier"] == "primary":
            primary.append(plate)
        else:
            secondary.append(plate)
    return (
        f'<section id="world"><div class="wrap">{h2(CHAPTER["world"], ui(bundle, lang, "worldTitle"))}'
        f'<p class="lede reveal">{e(ui(bundle, lang, "worldLead"))}</p>'
        f'<div class="plate-grid">{"".join(primary)}</div>'
        f'<h3>{e(ui(bundle, lang, "alsoOnRecord"))}</h3>'
        f'<div class="plate-grid plate-grid-secondary">{"".join(secondary)}</div>'
        "</div></section>"
    )


def role_summary_html(role, lang: str) -> str:
    """Summary paragraph plus role links. Skipped when both are empty."""
    summary = text(role["summary"], lang)
    links = "".join(
        f' <a href="{e(link["url"])}" rel="noopener noreferrer">{e(text(link["label"], lang))}</a>'
        for link in (role.get("links") or [])
    )
    if not summary:
        return f"<p>{links.strip()}</p>" if links else ""
    return f"<p>{e(summary)}{links}</p>"


def render_home(bundle, lang, assets) -> str:
    profile = bundle["profile"]
    experience = bundle["experience"]
    creds = bundle["credentials"]
    posts = [p for p in bundle["posts"]["posts"] if p["kind"] == "own" and not p.get("imageOnly")]
    featured = [p for p in posts if p.get("featured")][:3] or posts[:3]
    grouped = []
    for company in experience["companies"]:
        company_roles = [r for r in experience["roles"] if r["companyId"] == company["id"]]
        role_bits = []
        for role in company_roles:
            highlight_items = role["highlights"].get(lang) or []
            highlight_html = ""
            if highlight_items:
                highlight_html = "<ul>" + "".join(f"<li>{e(item)}</li>" for item in highlight_items) + "</ul>"
            role_bits.append(
                '<article class="role">'
                f'<p class="when">{e(fmt_range(role["start"], role["end"], lang, ui(bundle, lang, "present")))}'
                f'<br>{e(text(role["location"], lang))} · {e(text(role["arrangement"], lang))}</p>'
                "<div>"
                f'<h4>{e(text(role["title"], lang))}</h4>'
                + role_summary_html(role, lang)
                + f"{highlight_html}"
                f'{stack_block(bundle, assets, lang, role.get("technologies") or [])}'
                "</div></article>"
            )
        grouped.append(
            '<article class="company"><div class="company-head">'
            f'{org_marks(assets, COMPANY_LOGOS[company["id"]])}'
            f'<h3><a href="{e(company["url"])}">{e(company["name"])}</a></h3>'
            f'<p>{e(text(company["span"], lang))}</p>'
            f'<p class="muted">{e(text(company["summary"], lang))}</p>'
            "</div>"
            + "".join(role_bits)
            + "</article>"
        )
    hero = render_hero(bundle, lang, assets)
    about = (
        f'<section id="about"><div class="wrap">{h2(CHAPTER["about"], ui(bundle, lang, "aboutTitle"))}'
        + paras(profile["about"][lang], lang)
        + tagline_list(bundle, lang)
        + "</div></section>"
    )
    project = creds["projects"][0]
    project_items = project["items"][lang]
    work_cards = []
    for item in project_items:
        head, _, tail = item.partition(": ")
        body = f"<p>{e(tail)}</p>" if tail else ""
        work_cards.append(
            '<article class="work-card reveal">'
            f"<h3>{e(head)}</h3>{body}"
            "</article>"
        )
    work = (
        f'<section class="band" id="work"><div class="wrap">{h2(CHAPTER["work"], ui(bundle, lang, "workTitle"))}'
        f'<h3>{e(text(project["name"], lang))}</h3>'
        f'<p class="muted">{e(fmt_range(project["start"], project["end"], lang, ui(bundle, lang, "present")))} · {logo_chip(assets, ISSUER_LOGOS[project["associated"]], inline=True, alt="")}{e(project["associated"])}</p>'
        f'<p class="lede reveal">{e(text(project["summary"], lang))}</p>'
        f'<div class="work-grid">{"".join(work_cards)}</div>'
        "</div></section>"
    )
    honors = []
    for honor in creds["honors"]:
        when = fmt_month(honor.get("date"), lang)
        link = ""
        if honor.get("url"):
            label = ui(bundle, lang, "watch") if "youtube.com" in honor["url"] or "youtu.be" in honor["url"] else ui(bundle, lang, "read")
            link = f' <a href="{e(honor["url"])}">{e(label)}</a>'
        for extra in honor.get("links") or []:
            link += f' · <a href="{e(extra["url"])}">{e(text(extra["label"], lang))}</a>'
        still = still_by_url(assets, honor.get("url") or "")
        thumb = f'{still_img(still, lazy=True)}'.replace("<img ", '<img class="thumb" ', 1) if still else ""
        brand = org_marks(
            assets,
            ISSUER_LOGOS[honor["issuer"]],
            *extra_logo_ids(text(honor["title"], "en")),
        )
        row = " media-row" if still else ""
        honors.append(
            f'<article class="honor{row}">'
            f"{thumb}<div>"
            f"{brand}"
            f'<h4>{e(text(honor["title"], lang))}</h4>'
            f'<p class="muted">{e(honor["issuer"])}{(" · " + e(when)) if when else ""}</p>'
            f'<p>{e(text(honor["summary"], lang))}{link}</p>'
            "</div></article>"
        )
    pubs = []
    for pub in creds["publications"]:
        when = fmt_day(pub.get("date"), lang)
        quote = f'<blockquote><p>{e(pub["quote"])}</p></blockquote>' if pub.get("quote") else ""
        summary = f'<p>{e(text(pub.get("summary"), lang))}</p>' if pub.get("summary") else ""
        pubs.append(
            '<article class="cover reveal">'
            f'{org_marks(assets, ISSUER_LOGOS[pub["publisher"]])}'
            f'<p class="mast">{e(pub["publisher"])}</p>'
            f'<h4><a href="{e(pub["url"])}">{e(text(pub["title"], lang))}</a></h4>'
            f'{f"<p class=\"muted\">{e(when)}</p>" if when else ""}'
            f"{quote}{summary}"
            "</article>"
        )
    speaking = (
        f'<section id="speaking"><div class="wrap">{h2(CHAPTER["speaking"], ui(bundle, lang, "speakingTitle"))}'
        f'<h3>{e(ui(bundle, lang, "honorsTitle"))}</h3>'
        + "".join(honors)
        + f'<h3>{e(ui(bundle, lang, "publicationsTitle"))}</h3>'
        + f'<div class="card-grid">{"".join(pubs)}</div>'
        + "</div></section>"
    )
    school_logos = {
        "MIT Professional Education": "mit",
        "Dale Carnegie Training": "dale",
        "Centro Universitário Municipal de São José": "usj",
        "IFSC, Instituto Federal de Santa Catarina": "ifsc",
        "ACE English Malta": "ace",
    }
    schools = []
    for school in creds["education"]:
        extra = ""
        if school.get("credentialUrl"):
            extra += f' <a href="{e(school["credentialUrl"])}">{e(ui(bundle, lang, "showCredential"))}</a>'
        for item in school.get("links") or []:
            extra += f' <a href="{e(item["url"])}">{e(item["label"])}</a>'
        mark = org_marks(assets, school_logos[school["school"]])
        schools.append(
            '<article class="school">'
            f"{mark}"
            f'<h4>{e(school["school"])}</h4>'
            f'<p>{e(text(school["degree"], lang))}</p>'
            f'<p class="muted">{e(fmt_range(school["start"], school["end"], lang, ui(bundle, lang, "present")))}</p>'
            f'<p>{e(text(school["summary"], lang))}{extra}</p>'
            "</article>"
        )
    certs = []
    for cert in creds["certifications"]:
        link = ""
        if cert.get("url"):
            link = f' <a href="{e(cert["url"])}">{e(ui(bundle, lang, "showCredential"))}</a>'
        detail = f'<p class="muted">{e(text(cert["detail"], lang))}</p>' if cert.get("detail") else ""
        certs.append(
            '<article class="cert">'
            f'{org_marks(assets, ISSUER_LOGOS[cert["issuer"]])}'
            f'<h4>{e(text(cert["name"], lang))}</h4>'
            f"{detail}"
            f'<p class="muted">{e(cert["issuer"])}{link}</p>'
            "</article>"
        )
    course_rows = []
    for item in creds["courses"]:
        course_ids = []
        if item["name"].startswith("MIT "):
            course_ids.append("mit")
        if item["name"].startswith("ACE "):
            course_ids.append("ace")
        if item["name"].startswith("Corel"):
            course_ids.append("coreldraw")
        course_ids.append(ISSUER_LOGOS[item["associated"]])
        course_rows.append(
            "<li>"
            f'{org_marks(assets, *course_ids)}'
            f'<span>{e(item["name"])} <span class="muted">({e(ui(bundle, lang, "associated"))} {e(item["associated"])})</span></span>'
            "</li>"
        )
    courses = f'<ul class="course-list">{"".join(course_rows)}</ul>'
    all_skills = chips(profile["skills"])
    languages = "<ul>" + "".join(
        f'<li>{e(text(item["name"], lang))} · {e(text(item["level"], lang))}</li>'
        for item in profile["languages"]
    ) + "</ul>"
    rec = profile["recommendations"][0]
    recommendation = (
        f'<h3>{e(ui(bundle, lang, "recommendationsTitle"))}</h3>'
        '<figure class="quote">'
        f'<blockquote><p>{e(text(rec["quote"], lang))}</p></blockquote>'
        "<figcaption>"
        f'{e(ui(bundle, lang, "quoteBy"))} <a href="{e(rec["url"])}">{e(rec["name"])}</a>, {e(rec["title"])}. '
        f'<span class="muted">{e(text(rec["relationship"], lang))} · {e(fmt_day(rec["date"], lang))}</span>'
        "</figcaption></figure>"
    )
    background = (
        f'<section id="background"><div class="wrap">{h2(CHAPTER["background"], ui(bundle, lang, "navBackground"))}'
        f'<h3>{e(ui(bundle, lang, "educationTitle"))}</h3>'
        + "".join(schools)
        + f'<h3>{e(ui(bundle, lang, "certificationsTitle"))}</h3>'
        + "".join(certs)
        + f'<h3>{e(ui(bundle, lang, "coursesTitle"))}</h3>'
        + courses
        + f'<h3>{e(ui(bundle, lang, "skillsTitle"))}</h3>'
        + all_skills
        + f'<h3>{e(ui(bundle, lang, "languagesTitle"))}</h3>'
        + languages
        + recommendation
        + "</div></section>"
    )
    note_bits = []
    for post in featured:
        note_bits.append(
            '<article class="note">'
            f'<h3>{e(post["title"])}</h3>'
            f'<p class="muted"><time datetime="{e(post["date"])}">{e(fmt_day(post["date"], lang))}</time></p>'
            f'<p>{e(post["excerpt"])}</p>'
            f'<p>{marked_link(assets, post["url"], ui(bundle, lang, "onLinkedin"), "linkedin", " rel=\"noopener noreferrer\"")}</p>'
            "</article>"
        )
    notes = (
        f'<section id="notes"><div class="wrap">{h2(CHAPTER["notes"], ui(bundle, lang, "featuredNotes"))}'
        + "".join(note_bits)
        + f'<p><a href="{e(bundle["site"]["locales"][lang]["notes"])}">{e(ui(bundle, lang, "allNotes"))}</a></p>'
        + "</div></section>"
    )
    experience_html = (
        f'<section id="experience"><div class="wrap">{h2(CHAPTER["experience"], ui(bundle, lang, "experienceTitle"))}'
        + "".join(grouped)
        + "</div></section>"
    )
    pillars = (
        f'<section id="pillars"><div class="wrap">{h2(CHAPTER["pillars"], ui(bundle, lang, "pillarsTitle"))}'
        '<div class="pillar-grid">'
        + "".join(
            '<article class="pillar reveal">'
            f"<h3>{e(ui(bundle, lang, key))}</h3>"
            f"<p>{e(ui(bundle, lang, body))}</p>"
            "</article>"
            for key, body in (
                ("pillarTechnology", "pillarTechnologyBody"),
                ("pillarPeople", "pillarPeopleBody"),
                ("pillarProjects", "pillarProjectsBody"),
            )
        )
        + "</div></div></section>"
    )
    return (
        hero
        + about
        + pillars
        + render_igor(bundle, lang, assets)
        + render_technologies(bundle, lang, assets)
        + render_world(bundle, lang, assets)
        + experience_html
        + work
        + speaking
        + render_footprint(bundle, lang, assets)
        + background
        + notes
    )


def footprint_when(value, lang: str) -> str:
    if not value or value == "null":
        return ""
    if len(value) == 4:
        return value
    if len(value) == 7:
        return fmt_month(value, lang)
    return fmt_day(value, lang)


def outbound(url: str, label: str) -> str:
    return f'<a href="{e(url)}" rel="noopener noreferrer">{e(label)}</a>'


def render_footprint(bundle, lang: str, assets) -> str:
    data = bundle["footprint"]

    def links(items) -> str:
        if not items:
            return ""
        bits = []
        for item in items:
            label = text(item["label"], lang)
            icon = ""
            if text(item["label"], "en") == "Spotify":
                icon = logo_chip(assets, "spotify", inline=True, alt="")
            bits.append(
                f'<a href="{e(item["url"])}" rel="noopener noreferrer">{icon}{e(label)}</a>'
            )
        return "<p>" + " · ".join(bits) + "</p>"

    press = []
    for item in data["press"]:
        when = footprint_when(item.get("date") or "", lang)
        url = text(item["url"], lang)
        press.append(
            '<article class="press-card reveal">'
            f'{org_marks(assets, ISSUER_LOGOS[item["outlet"]], *extra_logo_ids(text(item["title"], "en")))}'
            f'<p class="mast">{e(item["outlet"])}</p>'
            f'<h4>{outbound(url, text(item["title"], lang))}</h4>'
            f'{f"<p class=\"muted\">{e(when)}</p>" if when else ""}'
            f'<p>{e(text(item["summary"], lang))}</p>'
            "</article>"
        )
    talks = []
    for item in data["talks"]:
        when = footprint_when(item.get("date") or "", lang)
        still = still_by_url(assets, item["url"])
        if still:
            media = (
                f'<span class="still-media" style="--frame-max: {frame_max(still["w"], still["h"], 16, 9)}px">'
                f'{still_img(still)}'
                '<span class="play" aria-hidden="true"></span>'
                "</span>"
            )
            facade = "video-facade has-still"
        else:
            media = '<span class="play" aria-hidden="true"></span>'
            facade = "video-facade"
        watch = logo_chip(assets, "youtube", inline=True, alt="") + e(ui(bundle, lang, "watchYouTube"))
        talks.append(
            '<article class="talk">'
            f'{org_marks(assets, *talk_logo_ids(item))}'
            f'<a class="{facade}" href="{e(item["url"])}" rel="noopener noreferrer">'
            f"{media}<span>"
            f'<strong>{e(text(item["title"], lang))}</strong>'
            f'<span class="muted">{watch}'
            f'{(" · " + e(when)) if when else ""}</span>'
            "</span></a>"
            f'<p>{e(text(item["summary"], lang))}</p>'
            f'{links(item.get("links") or [])}'
            "</article>"
        )
    credentials = []
    for item in data["credentials"]:
        badge = badge_for(assets, item["url"])
        badge_art = ""
        if badge:
            badge_art = img_tag(badge, alt="", class_name="badge-art")
        mark = org_marks(assets, ISSUER_LOGOS[item["issuer"]]) + badge_art
        detail = f'<p class="muted">{e(text(item["detail"], lang))}</p>' if item.get("detail") else ""
        credentials.append(
            '<article class="seal">'
            f"{mark}"
            f'<h4>{outbound(item["url"], text(item["title"], lang))}</h4>'
            f"{detail}"
            f'<p class="muted">{e(item["issuer"])}</p>'
            "</article>"
        )
    milestones = []
    for item in data["milestones"]:
        title_en = text(item["title"], "en")
        milestone_ids = []
        if "IFSC" in title_en:
            milestone_ids.append("ifsc")
        if "USJ" in title_en:
            milestone_ids.append("usj")
        milestones.append(
            "<li>"
            f'{org_marks(assets, *milestone_ids)}'
            f'<p class="when">{e(text(item["when"], lang))}</p>'
            "<h4>"
            f'{e(text(item["title"], lang))}'
            f'<span class="age">{e(text(item.get("age"), lang))}</span>'
            "</h4>"
            f'<p>{e(text(item["summary"], lang))}</p>'
            f'{links(item.get("links") or [])}'
            "</li>"
        )
    elsewhere = []
    for item in data["elsewhere"]:
        elsewhere.append(
            "<li>"
            f'{org_marks(assets, ISSUER_LOGOS[text(item["title"], "en")])}'
            f'{outbound(item["url"], text(item["title"], lang))}. '
            f'{e(text(item["summary"], lang))}'
            "</li>"
        )
    return (
        f'<section id="footprint"><div class="wrap">{h2(CHAPTER["footprint"], ui(bundle, lang, "navFootprint"))}'
        f'<p class="lede reveal">{e(ui(bundle, lang, "footprintLead"))}</p>'
        f'<h3 id="press">{e(ui(bundle, lang, "pressTitle"))}</h3>'
        + f'<div class="card-grid">{"".join(press)}</div>'
        + f'<h3 id="talks">{e(ui(bundle, lang, "talksTitle"))}</h3>'
        + "".join(talks)
        + f'<h3 id="credentials">{e(ui(bundle, lang, "credentialLinksTitle"))}</h3>'
        + f'<div class="seal-row">{"".join(credentials)}</div>'
        + f'<h3 id="milestones">{e(ui(bundle, lang, "milestonesTitle"))}</h3>'
        + f'<ol class="timeline">{"".join(milestones)}</ol>'
        + f'<h3>{e(ui(bundle, lang, "elsewhereTitle"))}</h3>'
        + f'<ul class="plain-list">{"".join(elsewhere)}</ul>'
        + "</div></section>"
    )


def render_notes(bundle, lang) -> str:
    assets = bundle["_assets"]

    def block(post) -> str:
        title = ui(bundle, lang, "imagePost") if post.get("imageOnly") else post["title"]
        excerpt = f'<p>{e(post["excerpt"])}</p>' if post.get("excerpt") else ""
        who = ""
        if post["kind"] == "repost":
            who = f'<p class="muted">{e(ui(bundle, lang, "repostOf"))} {e(post["author"])}'
            if post.get("authorTitle"):
                who += f', {e(post["authorTitle"])}'
            who += "</p>"
        return (
            '<article class="note">'
            f'<h3>{e(title)}</h3>'
            f'<p class="muted"><time datetime="{e(post["date"])}">{e(fmt_day(post["date"], lang))}</time></p>'
            f"{who}{excerpt}"
            f'<p>{marked_link(assets, post["url"], ui(bundle, lang, "onLinkedin"), "linkedin", " rel=\"noopener noreferrer\"")}</p>'
            "</article>"
        )

    posts = bundle["posts"]["posts"]
    own = "".join(block(p) for p in posts if p["kind"] == "own")
    reposts = "".join(block(p) for p in posts if p["kind"] == "repost")
    return (
        '<div class="wrap" style="padding-top:2rem">'
        f'<h1>{e(ui(bundle, lang, "notesPageTitle"))}</h1>'
        f'<p class="lede">{e(ui(bundle, lang, "notesLead"))}</p>'
        f'<h2>{e(ui(bundle, lang, "ownPosts"))}</h2>{own}'
        f'<h2>{e(ui(bundle, lang, "reposts"))}</h2>{reposts}'
        "</div>"
    )


def render_privacy(bundle, lang) -> str:
    paragraphs = bundle["privacy"]["paragraphs"][lang]
    return (
        '<div class="wrap" style="padding-top:2rem">'
        f'<h1>{e(ui(bundle, lang, "privacyTitle"))}</h1>'
        f'<p class="lede">{e(ui(bundle, lang, "privacyLead"))}</p>'
        + "".join(f"<p>{e(p)}</p>" for p in paragraphs)
        + "</div>"
    )


def render_404(bundle, css, ga) -> str:
    host = bundle["site"]["canonicalHost"]
    page_url = host + "/404.html"
    title = "Page not found, Igor Agenor Piovezan"
    description = "That address is not on this site."
    bundle["_alts"] = {"en": "/404.html", "pt-BR": "/404.html"}
    assets = bundle["_assets"]
    document = head(
        bundle,
        lang="en",
        title=title,
        description=description,
        path="/404.html",
        robots="noindex, nofollow",
        css=css,
        ga=ga,
        assets=assets,
    )
    body = (
        '<body><div class="progress" aria-hidden="true"></div>'
        + header(bundle, "en", "404")
        + '<main id="content"><div class="wrap" style="padding-top:2rem">'
        + f'<h1>{e(ui(bundle, "en", "notFoundTitle"))}</h1>'
        + f'<p>{e(ui(bundle, "en", "notFoundBody"))}</p>'
        + '<p><a href="/">Home</a></p>'
        + f'<h2 lang="pt-BR">{e(ui(bundle, "pt-BR", "notFoundTitle"))}</h2>'
        + f'<p lang="pt-BR">{e(ui(bundle, "pt-BR", "notFoundBody"))}</p>'
        + '<p><a href="/pt-br/" hreflang="pt-BR" lang="pt-BR">Início</a></p>'
        + "</div></main>"
        + footer(bundle, "en", assets)
        + consent(bundle, "en")
        + f'<script src="{e(assets["motion"])}"></script>'
        + f'<script src="{e(assets["analytics"])}" defer></script>'
        + "</body></html>\n"
    )
    return document + body


def page_title(bundle, page_id, lang) -> str:
    name = bundle["profile"]["name"]
    if page_id == "home":
        role = "CTO at Segware" if lang == "en" else "CTO na Segware"
        return f"{name}, {role}"
    if page_id == "notes":
        return f"{ui(bundle, lang, 'notesPageTitle')}, {name}"
    return f"{ui(bundle, lang, 'privacyTitle')}, {name}"


def page_description(bundle, page_id, lang) -> str:
    if page_id == "home":
        return text(bundle["profile"].get("metaDescription") or bundle["profile"]["description"], lang)
    if page_id == "notes":
        return ui(bundle, lang, "notesLead")
    return ui(bundle, lang, "privacyLead")


def page_path(bundle, page_id, lang) -> str:
    locale = bundle["site"]["locales"][lang]
    return {"home": locale["home"], "notes": locale["notes"], "privacy": locale["privacy"]}[page_id]


def robots_txt(host: str, env: str) -> str:
    directive = "Allow" if env == "prod" else "Disallow"
    lines = [
        f"# {'Production' if env == 'prod' else 'Preview'}: canonical host {host}/",
        "# Search and AI crawlers.",
        "",
    ]
    for bot in BOTS:
        lines.append(f"User-agent: {bot}")
        lines.append(f"{directive}: /")
        lines.append("")
    if env == "prod":
        lines.append(f"Sitemap: {host}/sitemap.xml")
    return "\n".join(lines).rstrip() + "\n"


def sitemap(bundle, assets) -> str:
    host = bundle["site"]["canonicalHost"]
    updated = bundle["site"]["updated"]
    hero = absolute(host, assets["hero"])
    og = absolute(host, assets["og"])
    rows = []
    specs = (
        ("home", "monthly", "1.0", True),
        ("notes", "monthly", "0.6", False),
    )
    for page_id, freq, priority, images in specs:
        for lang in ("en", "pt-BR"):
            path = page_path(bundle, page_id, lang)
            loc = absolute(host, path)
            alternates = (
                '    <xhtml:link rel="alternate" hreflang="en" href="' + e(absolute(host, page_path(bundle, page_id, "en"))) + '"/>\n'
                '    <xhtml:link rel="alternate" hreflang="pt-BR" href="' + e(absolute(host, page_path(bundle, page_id, "pt-BR"))) + '"/>\n'
                '    <xhtml:link rel="alternate" hreflang="x-default" href="' + e(absolute(host, page_path(bundle, page_id, "en"))) + '"/>'
            )
            image_xml = ""
            if images:
                jpg = assets.get("portrait_jpg")
                portrait_xml = ""
                if jpg:
                    cap = PORTRAIT_CAPTION[lang]
                    portrait_xml = (
                        "\n    <image:image>\n"
                        f"      <image:loc>{e(host + jpg['href'])}</image:loc>\n"
                        "      <image:title>Igor Agenor Piovezan</image:title>\n"
                        f"      <image:caption>{e(cap)}</image:caption>\n"
                        "    </image:image>"
                    )
                image_xml = portrait_xml + (
                    "\n    <image:image>\n"
                    f"      <image:loc>{e(hero)}</image:loc>\n"
                    "      <image:title>Igor Agenor Piovezan</image:title>\n"
                    "    </image:image>\n"
                    "    <image:image>\n"
                    f"      <image:loc>{e(og)}</image:loc>\n"
                    "      <image:title>Igor Agenor Piovezan</image:title>\n"
                    "    </image:image>"
                )
            rows.append(
                "  <url>\n"
                f"    <loc>{e(loc)}</loc>\n"
                f"    <lastmod>{e(updated)}</lastmod>\n"
                f"    <changefreq>{freq}</changefreq>\n"
                f"    <priority>{priority}</priority>\n"
                f"{alternates}{image_xml}\n"
                "  </url>"
            )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(rows)
        + "\n</urlset>\n"
    )


def llms_url(host: str, url) -> str:
    """Plain absolute URL for llms files. Picks English when a link has one URL per language."""
    url = text(url, "en")
    url = url.replace(
        "https://www.mongodb.com/blog/post/atlas-data-federation-segware-tames-growing-demands-security-companies-affordably",
        "https://www.mongodb.com/company/blog/technical/atlas-data-federation-segware-tames-growing-demands-security-companies-affordably",
    )
    return host + url if url.startswith("/") else url


def llms_cv_lines(bundle) -> list[str]:
    host = bundle["site"]["canonicalHost"]
    names = {"en": "CV (English, PDF)", "pt-BR": "CV (Portuguese, PDF)"}
    cvs = sorted(bundle["_assets"].get("cvs") or [], key=lambda c: c["lang"] != "en")
    return [f"- {names.get(c['lang'], c['download'])}: {host}{c['href']}" for c in cvs]


def llms_press_lines(bundle) -> list[str]:
    host = bundle["site"]["canonicalHost"]
    out = []
    for item in bundle["footprint"]["press"]:
        url = item["url"]
        line = f"- {item['outlet']}: {text(item['title'], 'en')} {llms_url(host, url)}"
        if isinstance(url, dict) and url.get("pt-BR") and url.get("pt-BR") != url.get("en"):
            line += f" (Portuguese: {url['pt-BR']})"
        out.append(line)
    return out


def llms_txt(bundle) -> str:
    host = bundle["site"]["canonicalHost"]
    profile = bundle["profile"]
    about = profile["about"]["en"]
    scale = [p for p in about if "16" in p and ("million" in p or "IoT" in p)][:1]
    return "\n".join([
        f"# {profile['name']}",
        "",
        f"> {text(profile['description'], 'en')}",
        "",
        f"> {text(profile['description'], 'pt-BR')}",
        "",
        f"Canonical site: {host}/",
        "Languages: English (primary), Portuguese (Brazil) at /pt-br/",
        "Location: São Paulo, Brazil",
        f"Role: {text(profile['jobTitle'], 'en')} at {profile['worksFor']['name']} ({profile['worksFor']['url']})",
        *([f"Portrait: {host}/assets/{PORTRAIT_FILE}"] if bundle["_assets"].get("portrait_jpg") else []),
        f"LinkedIn: {bundle['site']['linkedin']}",
        f"GitHub: {bundle['site']['github']}",
        f"Email: {bundle['site']['email']}",
        f"Phone: {bundle['site']['phone']}",
        f"WhatsApp: {bundle['site']['whatsapp']}",
        "",
        "This site publishes his public career only. The email, phone, and WhatsApp link above are the contact details he approved from his résumé. It has no contact form.",
        "",
        "## Summary",
        "",
        *[p for p in about if p not in scale and not p.startswith(("What I bring", "•", "Website:", "Let's connect"))][:3],
        *scale,
        "",
        "## CV",
        "",
        *llms_cv_lines(bundle),
        "",
        "## Certifications",
        "",
        *[
            f"- {text(cert['name'], 'en')}, {cert['issuer']}." + (f" {cert['url']}" if cert.get("url") else "")
            for cert in bundle["credentials"]["certifications"]
        ],
        "",
        "## Footprint",
        "",
        text(profile["description"], "en"),
        "",
        f"Press, talks, credentials, and milestones: {host}/#footprint",
        f"Portuguese: {host}/pt-br/#footprint",
        "",
        *llms_press_lines(bundle),
        "",
        "## Pages",
        "",
        f"- [Home]({host}/)",
        f"- [Home in Portuguese]({host}/pt-br/)",
        f"- [Notes]({host}/notes/)",
        f"- [Notas]({host}/pt-br/notas/)",
        f"- [Privacy]({host}/privacy/)",
        f"- [Privacidade]({host}/pt-br/privacidade/)",
        f"- [Full career summary]({host}/llms-full.txt)",
        "",
    ])


def llms_full(bundle) -> str:
    profile = bundle["profile"]
    lines = [
        f"# {profile['name']}",
        "",
        text(profile["description"], "en"),
        "",
        f"Email: {bundle['site']['email']}",
        f"Phone: {bundle['site']['phone']}",
        f"LinkedIn: {bundle['site']['linkedin']}",
        "",
        "## About",
        "",
        *profile["about"]["en"],
        "",
        "## Experience",
        "",
    ]
    companies = {c["id"]: c for c in bundle["experience"]["companies"]}
    for role in bundle["experience"]["roles"]:
        company = companies[role["companyId"]]
        end = role["end"] or "present"
        lines.append(f"### {text(role['title'], 'en')}, {company['name']} ({role['start']} – {end})")
        lines.append("")
        lines.append(text(role["summary"], "en"))
        lines.append("")
        for item in role["highlights"].get("en") or []:
            lines.append(f"- {item}")
        if role.get("technologies"):
            lines.append("")
            lines.append("Technologies: " + "; ".join(role["technologies"]) + ".")
        lines.append("")
    lines.append("## CV")
    lines.append("")
    lines.extend(llms_cv_lines(bundle))
    lines.append("")
    lines.append("## Public footprint")
    lines.append("")
    lines.append("Milestones")
    lines.append("")
    for item in bundle["footprint"]["milestones"]:
        age = text(item.get("age"), "en")
        prefix = f"{text(item['when'], 'en')}, {age}" if age else text(item["when"], "en")
        lines.append(f"- {prefix}: {text(item['summary'], 'en')}")
        for link in item.get("links") or []:
            lines.append(f"  {text(link['label'], 'en')}: {llms_url(bundle['site']['canonicalHost'], link['url'])}")
    lines.append("")
    lines.append("Press")
    lines.append("")
    lines.extend(llms_press_lines(bundle))
    lines.append("")
    lines.append("Talks and videos")
    lines.append("")
    for item in bundle["footprint"]["talks"]:
        lines.append(f"- {text(item['title'], 'en')} {item['url']}")
    lines.append("")
    lines.append("Credential links")
    lines.append("")
    for item in bundle["footprint"]["credentials"]:
        lines.append(f"- {text(item['title'], 'en')}, {item['issuer']}. {item['url']}")
    lines.append("")
    lines.append("## Education")
    lines.append("")
    for school in bundle["credentials"]["education"]:
        lines.append(f"- {school['school']}: {text(school['degree'], 'en')} ({school['start']} – {school['end']})")
    lines.append("")
    lines.append("## Certifications")
    lines.append("")
    for cert in bundle["credentials"]["certifications"]:
        url = f" {cert['url']}" if cert.get("url") else ""
        lines.append(f"- {text(cert['name'], 'en')}, {cert['issuer']}.{url}")
    lines.append("")
    lines.append("## Publications and talks")
    lines.append("")
    for honor in bundle["credentials"]["honors"]:
        url = f" {honor['url']}" if honor.get("url") else ""
        lines.append(f"- {text(honor['title'], 'en')} ({honor['issuer']}).{url}")
    for pub in bundle["credentials"]["publications"]:
        lines.append(f"- {text(pub['title'], 'en')}, {pub['publisher']}. {llms_url(bundle['site']['canonicalHost'], pub['url'])}")
    lines.append("")
    lines.append("## Public LinkedIn posts")
    lines.append("")
    for post in bundle["posts"]["posts"]:
        kind = "Post" if post["kind"] == "own" else f"Repost of {post['author']}"
        lines.append(f"- {post['date']}, {kind}: {post['title']} {post['url']}")
    lines.append("")
    return "\n".join(lines)


def manifest(assets) -> str:
    data = {
        "name": "Igor Agenor Piovezan",
        "short_name": "Piovezan",
        "lang": "en",
        "start_url": "/",
        "display": "browser",
        "background_color": "#10211e",
        "theme_color": "#10211e",
        "icons": [
            {"src": assets["icon192"], "sizes": "192x192", "type": "image/png"},
            {"src": assets["icon512"], "sizes": "512x512", "type": "image/png"},
        ],
    }
    return json.dumps(data, indent=2) + "\n"


def build(env: str, out: Path) -> None:
    if env not in ("prod", "test"):
        raise SystemExit("env must be prod or test")
    bundle = {
        "site": load_json("site.json"),
        "profile": load_json("profile.json"),
        "experience": load_json("experience.json"),
        "credentials": load_json("credentials.json"),
        "footprint": load_json("footprint.json"),
        "ui": load_json("ui.json"),
        "posts": load_json("posts.json"),
        "privacy": load_json("privacy.json"),
        "chapters": load_json("chapters.json"),
        "stack": load_json("stack.json"),
    }
    validate_chapters(bundle["chapters"])
    validate_stack(bundle)
    measurement_id = bundle["site"]["ga4MeasurementId"]
    if out.exists():
        shutil.rmtree(out)
    assets_dir = out / "assets"
    assets_dir.mkdir(parents=True)
    docs_src = ASSETS / "docs"
    if docs_src.is_dir():
        (assets_dir / "docs").mkdir(exist_ok=True)
        for doc in sorted(docs_src.iterdir()):
            if doc.is_file():
                shutil.copyfile(doc, assets_dir / "docs" / doc.name)
    media = json.loads((ASSETS / "media.json").read_text(encoding="utf-8"))
    hero_img = sharp_asset(ASSETS / media["hero"]["file"], assets_dir, media["hero"]["width"], media["hero"]["height"])
    assets = {
        "hero": hero_img.get("src2") or hero_img["src"],
        "hero_img": hero_img,
        "hero_w": media["hero"]["width"],
        "hero_h": media["hero"]["height"],
        "og": write_hashed(ASSETS / media["og"]["file"], assets_dir),
        "og_w": media["og"]["width"],
        "og_h": media["og"]["height"],
        "svg": write_hashed(ASSETS / "favicon.svg", assets_dir),
        "icon192": write_hashed(ASSETS / "icon-192.png", assets_dir),
        "icon512": write_hashed(ASSETS / "icon-512.png", assets_dir),
        "analytics": write_hashed(SRC / "analytics.js", assets_dir),
        "motion": write_hashed(SRC / "motion.js", assets_dir),
        "stills": {},
        "portrait": "",
        "photos": [],
        "logos": {},
        "badges": [],
        "cvs": [],
    }
    assets["cvs"] = load_cvs(assets_dir)
    for still in media.get("stills") or []:
        pair = sharp_asset(ASSETS / still["file"], assets_dir, still["width"], still["height"])
        assets["stills"][still["id"]] = pair
    portrait = media.get("portrait") or None
    if isinstance(portrait, dict) and portrait.get("file"):
        pair = sharp_asset(ASSETS / portrait["file"], assets_dir, portrait["width"], portrait["height"])
        assets["portrait"] = pair.get("src2") or pair["src"]
        assets["portrait_img"] = pair
        assets["portrait_w"] = portrait["width"]
        assets["portrait_h"] = portrait["height"]
        assets["portrait_alt"] = portrait.get("alt") or {}
        write_stable_portrait(assets, assets_dir)
    for photo in media.get("photos") or []:
        pair = sharp_asset(ASSETS / photo["file"], assets_dir, photo["width"], photo["height"])
        if photo.get("avif"):
            pair["avif"] = write_hashed(ASSETS / photo["avif"], assets_dir)
        if photo.get("fallback"):
            pair["fallback"] = write_hashed(ASSETS / photo["fallback"], assets_dir)
        pair.update({
            "source": photo["source"],
            "caption": photo["caption"],
            "alt": photo.get("alt") or {},
            "focus": photo.get("focus") or "",
        })
        assets["photos"].append(pair)
    for logo in media.get("logos") or []:
        pair = sharp_asset(ASSETS / logo["file"], assets_dir, logo["width"], logo["height"])
        pair.update({
            "chip": logo.get("chip") or "light",
            "name": logo.get("name") or "",
            "mono": logo_is_mono(ASSETS / logo["file"]),
        })
        assets["logos"][logo["id"]] = pair
    for badge in media.get("badges") or []:
        pair = sharp_asset(ASSETS / badge["file"], assets_dir, badge["width"], badge["height"])
        pair["match"] = badge.get("match") or ""
        assets["badges"].append(pair)
    shutil.copyfile(ASSETS / "favicon.ico", out / "favicon.ico")
    shutil.copyfile(ASSETS / "apple-touch-icon.png", out / "apple-touch-icon.png")
    bundle["_assets"] = assets
    css = (SRC / "site.css").read_text(encoding="utf-8")
    ga = ga_script(measurement_id)
    robots = "index, follow, max-snippet:-1, max-image-preview:large, max-video-preview:-1"
    if env == "test":
        robots = "noindex, nofollow"
    for page in PAGES:
        bundle["_alts"] = {
            "en": page_path(bundle, page["id"], "en"),
            "pt-BR": page_path(bundle, page["id"], "pt-BR"),
        }
        lang = page["lang"]
        title = page_title(bundle, page["id"], lang)
        description = page_description(bundle, page["id"], lang)
        path = page_path(bundle, page["id"], lang)
        page_robots = robots
        if page["id"] == "privacy" and env != "test":
            page_robots = "noindex, follow"
        if page["id"] == "home":
            main = render_home(bundle, lang, assets)
        elif page["id"] == "notes":
            main = render_notes(bundle, lang)
        else:
            main = render_privacy(bundle, lang)
        document = head(
            bundle,
            lang=lang,
            title=title,
            description=description,
            path=path,
            robots=page_robots,
            css=css,
            ga=ga,
            assets=assets,
        )
        html_doc = (
            document
            + '<body>\n<div class="progress" aria-hidden="true"></div>\n'
            + header(bundle, lang, page["id"])
            + f'<main id="content">{main}</main>'
            + footer(bundle, lang, assets)
            + consent(bundle, lang)
            + f'<script src="{e(assets["motion"])}"></script>'
            + f'<script src="{e(assets["analytics"])}" defer></script>'
            + "</body></html>\n"
        )
        target = out / page["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(with_csp(html_doc), encoding="utf-8")
    (out / "404.html").write_text(with_csp(render_404(bundle, css, ga)), encoding="utf-8")
    host = bundle["site"]["canonicalHost"]
    (out / "robots.txt").write_text(robots_txt(host, env), encoding="utf-8")
    (out / "sitemap.xml").write_text(sitemap(bundle, assets), encoding="utf-8")
    (out / "llms.txt").write_text(llms_txt(bundle), encoding="utf-8")
    (out / "llms-full.txt").write_text(llms_full(bundle), encoding="utf-8")
    (out / "site.webmanifest").write_text(manifest(assets), encoding="utf-8")
    key = indexnow_key(bundle["site"])
    (out / f"{key}.txt").write_text(key, encoding="utf-8")
    print(f"built {env} -> {out}")


def indexnow_key(site: dict) -> str:
    key = site.get("indexNow") or ""
    if not re.fullmatch(r"[0-9a-f]{32}", key):
        raise SystemExit("content/site.json indexNow must be 32 lowercase hex characters")
    return key


SCRIPT_RE = re.compile(r"<script(?![^>]*\ssrc=)([^>]*)>(.*?)</script>", re.S)


def with_csp(html_doc: str) -> str:
    """Add a meta Content-Security-Policy that allows only same-origin scripts,
    GA4, and the page's own inline scripts (by sha256 hash)."""
    import base64
    import hashlib

    hashes = []
    for attrs, body in SCRIPT_RE.findall(html_doc):
        if "application/ld+json" in attrs:
            continue
        digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode("ascii")
        hashes.append(f"'sha256-{digest}'")
    ga = "https://*.googletagmanager.com https://*.google-analytics.com https://*.analytics.google.com"
    policy = "; ".join([
        "default-src 'self'",
        "script-src 'self' " + " ".join(dict.fromkeys(hashes)) + " https://www.googletagmanager.com",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: " + ga,
        "font-src 'self' data:",
        "connect-src 'self' " + ga,
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
    ])
    tag = '<meta name="referrer" content="strict-origin-when-cross-origin">'
    if tag not in html_doc:
        raise SystemExit("referrer meta not found; cannot place CSP")
    return html_doc.replace(tag, tag + f'\n<meta http-equiv="Content-Security-Policy" content="{policy}">', 1)

def main() -> None:
    parser = argparse.ArgumentParser(description="Build igorpiovezan.com into a static folder")
    parser.add_argument("--env", choices=("prod", "test"), default="prod")
    parser.add_argument("--out", default=str(ROOT / "dist"))
    args = parser.parse_args()
    build(args.env, Path(args.out))


if __name__ == "__main__":
    main()
