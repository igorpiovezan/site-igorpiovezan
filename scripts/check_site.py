#!/usr/bin/env python3
"""Build prod and preview trees and check the SEO contract."""

from __future__ import annotations

import hashlib
import re
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://igorpiovezan.com"
ID = "G-XNKKPQ0RHB"
NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "xhtml": "http://www.w3.org/1999/xhtml",
}


def fail(message: str) -> None:
    raise SystemExit(message)


def build(env: str, out: Path) -> None:
    subprocess.check_call(
        [sys.executable, str(ROOT / "scripts" / "build.py"), "--env", env, "--out", str(out)],
        cwd=ROOT,
    )


def html_files(out: Path) -> list[Path]:
    return sorted(out.rglob("*.html"))


def check_prod(out: Path) -> None:
    if not (out / "favicon.ico").is_file() or not (out / "apple-touch-icon.png").is_file():
        fail("favicon.ico and apple-touch-icon.png must sit at the site root")
    if not (out / "llms.txt").is_file() or not (out / "llms-full.txt").is_file():
        fail("llms.txt and llms-full.txt are required")
    robots = (out / "robots.txt").read_text(encoding="utf-8")
    if "Allow: /" not in robots or "Sitemap: https://igorpiovezan.com/sitemap.xml" not in robots:
        fail("production robots.txt must allow crawlers and list the sitemap")
    for bot in (
        "Googlebot",
        "GPTBot",
        "ClaudeBot",
        "PerplexityBot",
        "Google-Extended",
        "CCBot",
        "GrokBot",
        "xAI-SearchBot",
        "GrokAgent",
    ):
        if f"User-agent: {bot}" not in robots:
            fail(f"production robots.txt missing {bot}")
    if "Disallow: /" in robots:
        fail("production robots.txt must not disallow the site")
    pages = {path.relative_to(out).as_posix(): path.read_text(encoding="utf-8") for path in html_files(out)}
    for name, html in pages.items():
        if "FAQPage" in html:
            fail(f"{name} includes FAQPage without a visible FAQ")
        if HOST not in html:
            fail(f"{name} missing canonical host")
        canonical = re.findall(r'<link rel="canonical" href="([^"]+)"', html)
        og = re.findall(r'<meta property="og:url" content="([^"]+)"', html)
        if canonical != og or not canonical or not canonical[0].startswith(HOST):
            fail(f"{name} canonical and og:url must match on {HOST}")
        if "twitter:card" not in html or "og:image" not in html or "og:title" not in html:
            fail(f"{name} missing Open Graph or Twitter tags")
        for lang in ('hreflang="en"', 'hreflang="pt-BR"', 'hreflang="x-default"'):
            if lang not in html:
                fail(f"{name} missing {lang}")
        ids = re.findall(r'"@id":\s*"(https://igorpiovezan.com[^"]*)"', html)
        if not ids:
            fail(f"{name} missing JSON-LD @id on the canonical host")
        for kind in ("Person", "WebSite", "WebPage"):
            if f'"{kind}"' not in html:
                fail(f"{name} missing JSON-LD {kind}")
        if name in {"index.html", "pt-br/index.html"}:
            if '"ProfilePage"' not in html or '"mainEntity"' not in html:
                fail(f"{name} home JSON-LD must be a ProfilePage whose mainEntity is the person")
            if "Approved and ranked 8th, IFSC federal civil-service exam Edital 42/2014 (IT Technician)" not in html and "Aprovado e classificado em 8º lugar, concurso público federal do IFSC, Edital 42/2014 (Técnico em Tecnologia da Informação)" not in html:
                fail(f"{name} missing the IFSC exam award")
            for marker in (
                'id="about"',
                'id="pillars"',
                'id="igor"',
                'id="technologies"',
                'id="world"',
                'id="experience"',
                'id="work"',
                'id="speaking"',
                'id="footprint"',
                'id="background"',
                'id="notes"',
                "15+",
                "100+",
                "16M+",
                "2M+",
                "prefers-reduced-motion",
            ):
                if marker not in html:
                    fail(f"{name} missing {marker}")
            media = json.loads((ROOT / "assets" / "media.json").read_text(encoding="utf-8"))
            disclaimer = (
                "Employers, schools, and the companies named in the public record."
                if name == "index.html"
                else "Empregadores, escolas e as empresas citadas no registro público."
            )
            if disclaimer not in html:
                fail(f"{name} must keep the organizations context line")
            hero = html[html.find('<section class="hero"'):html.find('id="about"')]
            if "I lead 100+ tech professionals on AI-native platforms" in hero or "Lidero mais de 100 profissionais de tecnologia em plataformas AI-native de segurança eletrônica" in hero:
                fail(f"{name} hero still repeats the old summary")
            profile_headline = json.loads((ROOT / "content" / "profile.json").read_text(encoding="utf-8"))["headline"]
            wanted = profile_headline["en" if name == "index.html" else "pt-BR"]
            hero_text = re.sub(r"<[^>]+>", "", hero)
            hero_text = re.sub(r"\s+", " ", hero_text.replace("&amp;", "&"))
            if wanted not in hero_text:
                fail(f"{name} hero must show the exact LinkedIn headline")
            if not media.get("portrait"):
                expected = "Portrait reserved" if name == "index.html" else "Retrato reservado"
                if expected not in html:
                    fail(f"{name} must keep the portrait slot caption ({expected})")
            elif "Portrait reserved" in html or "Retrato reservado" in html:
                fail(f"{name} still shows the empty portrait slot")
        if "linkedin.com/in/igorpiovezan" not in html or "github.com/igorpiovezan" not in html:
            fail(f"{name} Person sameAs links missing")
        if name == "404.html":
            if 'content="noindex, nofollow"' not in html:
                fail("404 must be noindex")
        elif name in {"privacy/index.html", "pt-br/privacidade/index.html"}:
            if 'content="noindex, follow"' not in html:
                fail(f"{name} must be noindex, follow")
        elif 'content="index, follow, max-snippet:-1, max-image-preview:large, max-video-preview:-1"' not in html:
            fail(f"{name} must be indexable in the production build")
        if "igor_consent" not in html or ID not in html:
            fail(f"{name} missing consent key or measurement id")
        gate = html.find('if (host !== "igorpiovezan.com" && host !== "igorpiovezan.com.br") return;')
        tag = html.find("https://www.googletagmanager.com/gtag/js?id=" + ID)
        if gate < 0 or tag < 0 or gate > tag:
            fail(f"{name} must return before loading gtag unless the host is igorpiovezan.com or .com.br")
        for signal in ("ad_storage", "ad_user_data", "ad_personalization", "analytics_storage"):
            if f'{signal}: "denied"' not in html:
                fail(f"{name} consent default missing {signal}")
    home = pages["index.html"]
    imgs = re.findall(r"<img\b[^>]*>", home)
    if not imgs:
        fail("home needs an LCP image")
    first = imgs[0]
    if 'fetchpriority="high"' not in first or "width=" not in first or "height=" not in first:
        fail("LCP image needs width, height, and fetchpriority=high")
    if "loading=\"lazy\"" in first:
        fail("LCP image must not be lazy")
    for img in imgs[1:]:
        if 'loading="lazy"' not in img:
            fail("images below the LCP image must be lazy")
    for html in pages.values():
        for match in re.findall(r'(?:src|href)="(/assets/[^"]+)"', html):
            name = match.rsplit("/", 1)[-1]
            if match.startswith("/assets/docs/"):
                continue  # public documents keep a stable, readable name
            if not re.search(r"-[0-9a-f]{10}\.", name):
                fail(f"asset is not content-hashed: {match}")
            if not (out / match.lstrip("/")).is_file():
                fail(f"missing asset {match}")
    tree = ET.parse(out / "sitemap.xml")
    locs = [node.text for node in tree.findall(".//sm:loc", NS)]
    expected = {
        f"{HOST}/",
        f"{HOST}/pt-br/",
        f"{HOST}/notes/",
        f"{HOST}/pt-br/notas/",
    }
    if set(locs) != expected:
        fail(f"sitemap URLs must be exactly the indexable pages, found {locs}")
    if f"{HOST}/privacy/" in locs or f"{HOST}/pt-br/privacidade/" in locs:
        fail("sitemap must not list privacy pages")
    if 'href="/privacy/"' not in pages["index.html"] or 'href="/pt-br/privacidade/"' not in pages["pt-br/index.html"]:
        fail("footer must keep the privacy links")
    if f"{HOST}/404.html" in locs or "llms.txt" in "".join(locs):
        fail("sitemap includes a non-indexable URL")
    site = json.loads((ROOT / "content" / "site.json").read_text(encoding="utf-8"))
    key = site["indexNow"]
    key_file = out / f"{key}.txt"
    if not re.fullmatch(r"[0-9a-f]{32}", key) or not key_file.is_file() or key_file.read_text(encoding="utf-8") != key:
        fail("IndexNow key file must be published as /<key>.txt containing the key")
    if any(key in (loc or "") for loc in locs):
        fail("sitemap must not list the IndexNow key file")
    llms = (out / "llms.txt").read_text(encoding="utf-8")
    if "#footprint" not in llms or "Press, talks, credentials, and milestones" not in llms:
        fail("llms.txt must point at the footprint section")
    for url in tree.findall("sm:url", NS):
        langs = [link.attrib.get("hreflang") for link in url.findall("xhtml:link", NS)]
        if langs != ["en", "pt-BR", "x-default"]:
            fail(f"sitemap hreflang set is wrong: {langs}")
    blob = "\n".join(pages.values()) + (out / "llms.txt").read_text(encoding="utf-8") + (out / "llms-full.txt").read_text(encoding="utf-8")
    published_email = site.get("email") or ""
    if published_email:
        blob = blob.replace(published_email, "")
    approved_phone = site.get("phone") or ""
    if approved_phone:
        blob = blob.replace(approved_phone, "").replace(approved_phone.replace(" ", "").replace("-", ""), "")
        blob = blob.replace("tel:" + approved_phone.replace(" ", "").replace("-", ""), "")
    approved_whatsapp = site.get("whatsapp") or ""
    if approved_whatsapp:
        found = set(re.findall(r"https://wa\.me/\d+", blob))
        if found != {approved_whatsapp}:
            fail(f"unexpected WhatsApp links: {sorted(found)}")
        blob = blob.replace(approved_whatsapp, "")
        blob = re.sub(r"WhatsApp", "", blob)
    forbidden = (
        r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}",
        r"\+\d{10,}",
        r"wa\.me",
        r"generate_lead",
        r"whatsapp",
    )
    for pattern in forbidden:
        if re.search(pattern, blob, re.I):
            fail(f"published output matched forbidden pattern {pattern}")


def check_test(out: Path) -> None:
    robots = (out / "robots.txt").read_text(encoding="utf-8")
    if "Allow: /" in robots or "Sitemap:" in robots:
        fail("preview robots.txt must not allow crawling or advertise the sitemap")
    for bot in ("GPTBot", "GrokBot", "xAI-SearchBot", "GrokAgent"):
        if f"User-agent: {bot}" not in robots or "Disallow: /" not in robots:
            fail("preview robots.txt must disallow every crawler, including AI crawlers")
    for path in html_files(out):
        html = path.read_text(encoding="utf-8")
        if 'content="noindex, nofollow"' not in html:
            fail(f"preview {path.name} must be noindex")


def check_organization_marks(out: Path) -> None:
    """Every organization slot must render a real mark, and branded stack items must not fall back to text."""
    import build

    stack = json.loads((ROOT / "content" / "stack.json").read_text(encoding="utf-8"))
    text_only = []
    branded = []
    for group in stack:
        for item in group["items"]:
            if build.stack_logo_ids(item):
                branded.append(item["name"])
            else:
                text_only.append(item["name"])
    home_pages = ("index.html", "pt-br/index.html")
    for name in home_pages:
        html = (out / name).read_text(encoding="utf-8")
        for classes in (
            "company",
            "school",
            "cert",
            "honor",
            "press-card",
            "cover",
            "talk",
            "seal",
            "plate",
        ):
            blocks = re.findall(rf'<article class="{classes}[^"]*">.*?</article>', html, re.S)
            if not blocks:
                fail(f"{name} renders no {classes} organization blocks")
            for block in blocks:
                if 'class="logo"' not in block:
                    fail(f"{name} renders a {classes} block without a mark")
        for block in re.findall(r'<ul class="plain-list">(.*?)</ul>', html, re.S):
            items = re.findall(r"<li>.*?</li>", block, re.S)
            if not items:
                fail(f"{name} elsewhere list is empty")
            for item in items:
                if 'class="logo"' not in item:
                    fail(f"{name} renders an elsewhere organization without a mark")
        for item in re.findall(r'<ol class="timeline">(.*?)</ol>', html, re.S):
            for entry in re.findall(r"<li>.*?</li>", item, re.S):
                if ("IFSC" in entry or "USJ" in entry) and 'class="logo"' not in entry:
                    fail(f"{name} renders IFSC or USJ in the timeline without a mark")
        missing = [
            concept for concept in text_only
            if f'<span class="mark-name">{concept}</span>' not in html and f"<li>{concept}</li>" not in html
        ]
        if missing:
            fail(f"{name} drops unmarked concepts: {missing[:6]}")
        for brand in branded:
            if f">{brand}<" not in html and f">{brand}</span>" not in html:
                # labeled chips put the name in mark-name
                if brand not in html:
                    fail(f"{name} drops branded stack item {brand}")
        for link_label in ("LinkedIn", "GitHub", "YouTube"):
            if link_label in html and 'class="logo"' not in html:
                fail(f"{name} names {link_label} without any mark")


CV_SPECS = (
    ("assets/cv/igor-piovezan-linkedin-en.pdf", "Download CV (English)", "igor-piovezan-linkedin-en.pdf", "en"),
    ("assets/cv/igor-piovezan-linkedin-pt-br.pdf", "Baixar CV (Português)", "igor-piovezan-linkedin-pt-br.pdf", "pt-BR"),
)


def check_cvs(out: Path) -> None:
    pages = [path.read_text(encoding="utf-8") for path in html_files(out)]
    for rel, label, filename, lang in CV_SPECS:
        src = ROOT / rel
        if not src.is_file():
            fail(f"{rel} must be present so the {label} button is always shown")
        digest = hashlib.sha256(src.read_bytes()).hexdigest()[:10]
        hashed = f"/assets/{src.stem}-{digest}{src.suffix}"
        if not (out / hashed.lstrip("/")).is_file():
            fail(f"build did not copy {rel} to a content-hashed asset")
        needle = f'href="{hashed}" download="{filename}" lang="{lang}"'
        for html in pages:
            if needle not in html or f">{label}<" not in html:
                fail(f"pages must offer {label}")
            if "LinkedIn gerou" in html or "LinkedIn generated" in html:
                fail("pages must not claim LinkedIn generated a résumé")


def check_source_id() -> None:
    hits = []
    for path in (ROOT / "content").rglob("*.json"):
        if ID in path.read_text(encoding="utf-8"):
            hits.append(path.relative_to(ROOT).as_posix())
    for path in (ROOT / "src").rglob("*"):
        if path.is_file() and ID in path.read_text(encoding="utf-8"):
            hits.append(path.relative_to(ROOT).as_posix())
    for path in (ROOT / "scripts").rglob("*.py"):
        if path.name == "check_site.py":
            continue
        if ID in path.read_text(encoding="utf-8"):
            hits.append(path.relative_to(ROOT).as_posix())
    if hits != ["content/site.json"]:
        fail(f"measurement id must live only in content/site.json, found {hits}")


def main() -> None:
    check_source_id()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        prod = root / "prod"
        preview = root / "test"
        build("prod", prod)
        build("test", preview)
        check_prod(prod)
        check_test(preview)
        check_organization_marks(prod)
        check_cvs(prod)
        check_cvs(preview)
    print("site checks passed")


if __name__ == "__main__":
    main()
