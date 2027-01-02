#!/usr/bin/env python3
"""
mtic · eina de manteniment de la web estàtica.

Què fa (sense dependències, només Python 3):
  1. Regenera a TOTES les pàgines les parts comunes: capçalera, peu,
     bloc comú del <head> (favicons, tipografia, estils, scripts) i
     les etiquetes hreflang entre català i castellà.
  2. Regenera sitemap.xml amb les pàgines indexables, els seus hreflang
     i un lastmod real (data de l'últim commit de cada fitxer, o avui
     si el fitxer té canvis sense desar a git).

Ús, des de l'arrel del repositori:
    python3 eines/web.py

Quan afegeixis una pàgina nova:
  - crea el fitxer HTML (pots copiar-ne una de semblant),
  - afegeix-la a PAGINES aquí sota (amb la seva parella en l'altre idioma),
  - executa l'eina i fes commit.

Si canvies styles.css o main.js, puja VERSIO perquè els navegadors
descarreguin la versió nova.
"""
import datetime
import json
import os
import re
import subprocess
import sys

ARREL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMINI = "https://mtic.cat"
VERSIO = "202612082130"
MAPS = "https://www.google.com/maps?cid=5369165064477127583"
INSTAGRAM = "https://www.instagram.com/mtic.gandesa/"
TEL = "+34711550872"
TEL_VISIBLE = "711 55 08 72"
WA = "https://wa.me/34711550872"
CORREU = "info@mtic.cat"

# (url català, url castellà, secció del menú, indexable)
PARELLES = [
    ("/", "/es/", "inici", True),
    ("/serveis", "/es/servicios", "serveis", True),
    ("/reparacio-ordinadors", "/es/reparacion-ordenadores", "serveis", True),
    ("/recuperacio-dades", "/es/recuperacion-datos", "serveis", True),
    ("/venda-ordinadors", "/es/venta-ordenadores", "serveis", True),
    ("/manteniment-informatic", "/es/mantenimiento-informatico", "serveis", True),
    ("/xarxes-wifi", "/es/redes-wifi", "serveis", True),
    ("/pagines-web", "/es/paginas-web", "serveis", True),
    ("/terra-alta", "/es/terra-alta", None, True),
    ("/terres-de-lebre", "/es/terres-de-lebre", None, True),
    ("/tarragona", "/es/tarragona", None, True),
    ("/automatitzacions", "/es/automatizaciones", "serveis", True),
    ("/projectes", "/es/proyectos", "projectes", True),
    ("/sobre-nosaltres", "/es/sobre-nosotros", "sobre", True),
    ("/contacte", "/es/contacto", "contacte", True),
    ("/avis-legal", "/es/aviso-legal", None, False),
    ("/privacitat", "/es/privacidad", None, False),
    ("/cookies", "/es/cookies", None, False),
    ("/termes", "/es/terminos", None, False),
]
# Pàgines sense parella
SOLES = [("/404", "ca", None), ("/acces-denegat", "ca", None)]
# Pàgines en anglès: (url, parella ca/es de la qual són la versió anglesa)
ANGLES = {"/": "/en/"}

ICONA_TEL = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/></svg>'
ICONA_MENU = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" width="28" height="28" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>'

TXT = {
    "ca": {
        "inici": ("/", "Inici"), "serveis": ("/serveis", "Serveis"),
        "botiga": ("/botiga/", "Botiga"), "deca": ("https://deca.mtic.cat", "DeCA"),
        "articles": ("/articles/", "Articles"),
        "sobre": ("/sobre-nosaltres", "Sobre nosaltres"), "projectes": ("/projectes", "Projectes"), "contacte": ("/contacte", "Contacte"),
        "altre_idioma": ("es", "Castellano"), "marca_aria": "mtic, anar a l'inici",
        "obre_menu": "Obre el menú", "nav_aria": "Navegació principal",
        "descripcio": "Reparació i venda d'ordinadors, manteniment informàtic i desenvolupament web a Gandesa, la Terra Alta i les Terres de l'Ebre.",
        "contacte_t": "Contacte", "horari": "Dilluns a divendres, 9:00–19:00",
        "taller": "Taller a Gandesa, amb cita prèvia",
        "zones": ("Zones", [("/terra-alta", "Terra Alta"), ("/terres-de-lebre", "Terres de l'Ebre"), ("/tarragona", "Tarragona")]),
        "serveis_t": "Serveis",
        "serveis_llista": [
            ("/reparacio-ordinadors", "Reparació d'ordinadors"),
            ("/recuperacio-dades", "Recuperació de dades"),
            ("/venda-ordinadors", "Venda d'ordinadors"),
            ("/manteniment-informatic", "Manteniment informàtic"),
            ("/xarxes-wifi", "Xarxes i WiFi"),
            ("/pagines-web", "Pàgines web"),
            ("/automatitzacions", "Automatitzacions"),
        ],
        "fitxa": "Fitxa de Google", "drets": "mtic, Serveis Informàtics i Digitals. Gandesa, Tarragona.",
        "legal": [("/avis-legal", "Avís legal"), ("/privacitat", "Privacitat"),
                  ("/cookies", "Galetes"), ("/termes", "Termes i condicions")],
        "config_cookies": "Configura les galetes",
    },
    # Una sola pàgina en anglès (/en/), per a qui busca «computer repair» a
    # prop: els enllaços de dins van a les pàgines en castellà, que són les
    # que un estranger entén més fàcilment.
    "en": {
        "inici": ("/en/", "Home"), "serveis": ("/es/servicios", "Services"),
        "botiga": ("/es/tienda/", "Shop"), "deca": ("https://deca.mtic.cat/es", "DeCA"),
        "articles": ("/es/articulos/", "Articles"),
        "sobre": ("/es/sobre-nosotros", "About"), "projectes": ("/es/proyectos", "Projects"), "contacte": ("/es/contacto", "Contact"),
        "altre_idioma": ("ca", "Català"), "marca_aria": "mtic, go to home page",
        "obre_menu": "Open menu", "nav_aria": "Main navigation",
        "descripcio": "Computer and laptop repair and sales, IT maintenance and web development in Gandesa, the Terra Alta and the Terres de l'Ebre.",
        "contacte_t": "Contact", "horari": "Monday to Friday, 9:00–19:00",
        "taller": "Workshop in Gandesa, by appointment",
        "zones": ("Areas", [("/terra-alta", "Terra Alta"), ("/terres-de-lebre", "Terres de l'Ebre"), ("/tarragona", "Tarragona")]),
        "serveis_t": "Services",
        "serveis_llista": [
            ("/es/reparacion-ordenadores", "Computer repair"),
            ("/es/recuperacion-datos", "Data recovery"),
            ("/es/venta-ordenadores", "Computer sales"),
            ("/es/mantenimiento-informatico", "IT maintenance"),
            ("/es/redes-wifi", "Networks and WiFi"),
            ("/es/paginas-web", "Websites"),
            ("/es/automatizaciones", "Business automation"),
        ],
        "fitxa": "Google listing", "drets": "mtic, Serveis Informàtics i Digitals. Gandesa, Tarragona, Spain.",
        "legal": [("/es/aviso-legal", "Legal notice"), ("/es/privacidad", "Privacy"),
                  ("/es/cookies", "Cookies"), ("/es/terminos", "Terms")],
        "config_cookies": "Cookie settings",
    },
    "es": {
        "inici": ("/es/", "Inicio"), "serveis": ("/es/servicios", "Servicios"),
        "botiga": ("/es/tienda/", "Tienda"), "deca": ("https://deca.mtic.cat/es", "DeCA"),
        "articles": ("/es/articulos/", "Artículos"),
        "sobre": ("/es/sobre-nosotros", "Sobre nosotros"), "projectes": ("/es/proyectos", "Proyectos"), "contacte": ("/es/contacto", "Contacto"),
        "altre_idioma": ("ca", "Català"), "marca_aria": "mtic, ir al inicio",
        "obre_menu": "Abrir el menú", "nav_aria": "Navegación principal",
        "descripcio": "Reparación y venta de ordenadores, mantenimiento informático y desarrollo web en Gandesa, la Terra Alta y las Terres de l'Ebre.",
        "contacte_t": "Contacto", "horari": "Lunes a viernes, 9:00–19:00",
        "taller": "Taller en Gandesa, con cita previa",
        "zones": ("Zonas", [("/es/terra-alta", "Terra Alta"), ("/es/terres-de-lebre", "Terres de l'Ebre"), ("/es/tarragona", "Tarragona")]),
        "serveis_t": "Servicios",
        "serveis_llista": [
            ("/es/reparacion-ordenadores", "Reparación de ordenadores"),
            ("/es/recuperacion-datos", "Recuperación de datos"),
            ("/es/venta-ordenadores", "Venta de ordenadores"),
            ("/es/mantenimiento-informatico", "Mantenimiento informático"),
            ("/es/redes-wifi", "Redes y WiFi"),
            ("/es/paginas-web", "Páginas web"),
            ("/es/automatizaciones", "Automatizaciones"),
        ],
        "fitxa": "Ficha de Google", "drets": "mtic, Serveis Informàtics i Digitals. Gandesa, Tarragona.",
        "legal": [("/es/aviso-legal", "Aviso legal"), ("/es/privacidad", "Privacidad"),
                  ("/es/cookies", "Cookies"), ("/es/terminos", "Términos y condiciones")],
        "config_cookies": "Configurar cookies",
    },
}


def fitxer(url):
    """URL pública -> camí del fitxer al repositori. Accepta /pagina i /pagina.html."""
    if url.endswith("/"):
        return os.path.join(ARREL, url.lstrip("/"), "index.html")
    if "." not in url.rsplit("/", 1)[-1]:
        url += ".html"
    return os.path.join(ARREL, url.lstrip("/"))


# Enllaços interns sense «.html»: /serveis.html -> /serveis, /es/index.html -> /es/.
# GitHub Pages serveix /serveis a partir de serveis.html.
RE_ENLLAC_HTML = re.compile(r'(?<=["\'(=>])((?:https://mtic\.cat)?/(?!/)[^"\'()\s<>#?]*?)\.html(?=[#?"\'()<\s])')


def neta(url):
    """Treu el «.html» d'una URL interna."""
    return RE_ENLLAC_HTML.sub(_sense_html, '"' + url + '"')[1:-1] if url else url


def _sense_html(m):
    cami = m.group(1)
    return cami[:-len("index")] if cami.endswith("/index") else cami


def neteja_enllacos(html):
    return RE_ENLLAC_HTML.sub(_sense_html, html)


def neteja_tot():
    """Passa neteja_enllacos per totes les pàgines del repositori."""
    canvis = []
    for arrel, dirs, fitxers in os.walk(ARREL):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for nom in fitxers:
            if not nom.endswith(".html"):
                continue
            cami = os.path.join(arrel, nom)
            with open(cami, encoding="utf-8") as f:
                html = f.read()
            nou = neteja_enllacos(html)
            if nou != html:
                with open(cami, "w", encoding="utf-8") as f:
                    f.write(nou)
                canvis.append(os.path.relpath(cami, ARREL))
    return canvis


def capcalera(idioma, seccio, url_altre):
    t = TXT[idioma]
    enllacos = []
    for clau in ("serveis", "projectes", "botiga", "deca", "articles", "sobre", "contacte"):
        href, nom = t[clau]
        actual = ' aria-current="page"' if clau == seccio else ""
        enllacos.append(f'                <a href="{href}"{actual}>{nom}</a>')
    codi, nom_idioma = t["altre_idioma"]
    enllacos.append(f'                <a class="idioma" href="{url_altre}" hreflang="{codi}" lang="{codi}">{nom_idioma}</a>')
    enllacos.append(f'                <a class="boto" href="tel:{TEL}">{ICONA_TEL} {TEL_VISIBLE}</a>')
    inici = t["inici"][0]
    return (
        '<header class="capcalera">\n'
        '        <div class="container">\n'
        f'            <a class="marca" href="{inici}" aria-label="{t["marca_aria"]}">\n'
        '                <picture>\n'
        '                    <source srcset="/media/images/logo-mtic.webp" type="image/webp">\n'
        '                    <img src="/media/images/logo-mtic-96.png" alt="mtic Serveis Informàtics i Digitals" width="282" height="40">\n'
        '                </picture>\n'
        '            </a>\n'
        f'            <button class="menu-obre" aria-expanded="false" aria-controls="menu" aria-label="{t["obre_menu"]}">{ICONA_MENU}</button>\n'
        f'            <nav id="menu" class="menu" aria-label="{t["nav_aria"]}">\n'
        + "\n".join(enllacos) + "\n"
        '            </nav>\n'
        '        </div>\n'
        '    </header>'
    )


def peu(idioma):
    t = TXT[idioma]
    angles = ('                    <li><a href="/en/" hreflang="en" lang="en">In English</a></li>\n'
              if idioma != "en" else "")
    serveis = "\n".join(f'                    <li><a href="{h}">{n}</a></li>' for h, n in t["serveis_llista"])
    legal = "\n".join(f'                <a href="{h}">{n}</a>' for h, n in t["legal"])
    return (
        '<footer class="peu">\n'
        '        <div class="container">\n'
        '            <div>\n'
        '                <p class="logo-peu">MTIC</p>\n'
        f'                <p>{t["descripcio"]}</p>\n'
        '            </div>\n'
        '            <div>\n'
        f'                <h2>{t["contacte_t"]}</h2>\n'
        '                <ul>\n'
        f'                    <li><a href="tel:{TEL}">{TEL_VISIBLE}</a></li>\n'
        f'                    <li><a href="{WA}" target="_blank" rel="noopener">WhatsApp</a></li>\n'
        f'                    <li><a href="mailto:{CORREU}">{CORREU}</a></li>\n'
        f'                    <li>{t["horari"]}</li>\n'
        f'                    <li>{t["taller"]}</li>\n'
        f'                    <li>{t["zones"][0]}: ' + " · ".join(f'<a href="{h}">{n}</a>' for h, n in t["zones"][1]) + '</li>\n'
        '                </ul>\n'
        '            </div>\n'
        '            <div>\n'
        f'                <h2>{t["serveis_t"]}</h2>\n'
        '                <ul>\n'
        f'{serveis}\n'
        '                </ul>\n'
        '            </div>\n'
        '            <div>\n'
        '                <h2>mtic</h2>\n'
        '                <ul>\n'
        f'                    <li><a href="{t["sobre"][0]}">{t["sobre"][1]}</a></li>\n'
        f'                    <li><a href="{t["projectes"][0]}">{t["projectes"][1]}</a></li>\n'
        f'                    <li><a href="{t["contacte"][0]}">{t["contacte"][1]}</a></li>\n'
        f'                    <li><a href="{MAPS}" target="_blank" rel="noopener">{t["fitxa"]}</a></li>\n'
        f'                    <li><a href="{INSTAGRAM}" target="_blank" rel="noopener">Instagram</a></li>\n'
        f'{angles}'
        '                </ul>\n'
        '            </div>\n'
        '            <div class="legal">\n'
        f'                <span>© <span data-any>{datetime.date.today().year}</span> {t["drets"]}</span>\n'
        f'{legal}\n'
        f'                <button type="button" data-obre-cookies>{t["config_cookies"]}</button>\n'
        '            </div>\n'
        '        </div>\n'
        '    </footer>'
    )


def bloc_comu():
    return (
        "<!-- comú:inici · generat per eines/web.py, no l'editis a mà -->\n"
        # Si algú hi entra per http://, cap a https://. La configuració bona és
        # «Enforce HTTPS» a GitHub Pages; això és la xarxa de seguretat, perquè
        # Search Console ensenyava http://mtic.cat/ com una pàgina a part.
        "    <script>if(location.protocol==='http:'&&/(^|\\.)mtic\\.cat$/.test(location.hostname))location.replace('https://'+location.host+location.pathname+location.search+location.hash)</script>\n"
        f'    <link rel="icon" href="/media/favicon/favicon.ico?v=20260918" sizes="any">\n'
        f'    <link rel="icon" type="image/png" href="/media/favicon/favicon-96x96.png?v=20260918" sizes="96x96">\n'
        f'    <link rel="apple-touch-icon" href="/media/favicon/apple-touch-icon.png?v=20260918">\n'
        f'    <link rel="manifest" href="/media/favicon/site.webmanifest?v=20260918">\n'
        '    <meta name="apple-mobile-web-app-title" content="mtic">\n'
        '    <link rel="preload" href="/media/fonts/archivo-latin.woff2" as="font" type="font/woff2" crossorigin>\n'
        f'    <link rel="stylesheet" href="/media/styles/styles.css?v={VERSIO}">\n'
        f'    <script src="/media/js/main.js?v={VERSIO}" defer></script>\n'
        "    <!-- comú:fi -->"
    )


def bloc_adsense():
    """Google AdSense: el script d'anuncis automàtics, dins del <head> de totes les pàgines."""
    return (
        "<!-- adsense:inici · generat per eines/web.py -->\n"
        '    <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-3861551599505519"\n'
        '     crossorigin="anonymous"></script>\n'
        "    <!-- adsense:fi -->"
    )


def bloc_idiomes(url_ca, url_es):
    en = (f'    <link rel="alternate" hreflang="en" href="{DOMINI}{ANGLES[url_ca]}">\n'
          if url_ca in ANGLES else "")
    return (
        "<!-- idiomes:inici -->\n"
        f'    <link rel="alternate" hreflang="ca" href="{DOMINI}{url_ca}">\n'
        f'    <link rel="alternate" hreflang="es" href="{DOMINI}{url_es}">\n'
        + en +
        f'    <link rel="alternate" hreflang="x-default" href="{DOMINI}{url_ca}">\n'
        "    <!-- idiomes:fi -->"
    )


RE_GTAG = re.compile(r'\s*<script async src="https://www\.googletagmanager\.com/gtag/js\?id=[^"]+"></script>\s*<script>.*?</script>', re.S)
RE_COMU_VELL = re.compile(r'<link rel="icon".*?<script src="/media/js/main\.js[^"]*" defer></script>', re.S)
RE_COMU = re.compile(r"<!-- comú:inici.*?<!-- comú:fi -->", re.S)
RE_ADSENSE = re.compile(r"<!-- adsense:inici.*?<!-- adsense:fi -->", re.S)
RE_IDIOMES = re.compile(r"<!-- idiomes:inici -->.*?<!-- idiomes:fi -->", re.S)
RE_HREFLANG_VELL = re.compile(r'\n\s*<link rel="alternate" hreflang="[^"]+" href="[^"]+">')
RE_CANONICAL = re.compile(r'(<link rel="canonical" href="[^"]+">)')
RE_CAPCALERA = re.compile(r'<header class="capcalera">.*?</header>', re.S)
RE_PEU = re.compile(r'<footer class="peu">.*?</footer>', re.S)


def actualitza(cami, idioma, seccio, url_altre, parella):
    with open(cami, encoding="utf-8") as f:
        html = f.read()
    original = html

    html = RE_GTAG.sub("", html, count=1)
    # Fonts de Google: ara s'allotgen a /media/fonts
    html = re.sub(r'\s*<link rel="preconnect" href="https://fonts\.(googleapis|gstatic)\.com"[^>]*>', "", html)
    html = re.sub(r'\s*<link rel="stylesheet" href="https://fonts\.googleapis\.com/[^"]*">', "", html)

    if RE_ADSENSE.search(html):
        html = RE_ADSENSE.sub(lambda m: bloc_adsense(), html, count=1)
    elif '<meta charset="UTF-8">' in html:
        html = html.replace('<meta charset="UTF-8">', '<meta charset="UTF-8">\n    ' + bloc_adsense(), 1)

    if RE_COMU.search(html):
        html = RE_COMU.sub(lambda m: bloc_comu(), html, count=1)
    elif RE_COMU_VELL.search(html):
        html = RE_COMU_VELL.sub(lambda m: bloc_comu(), html, count=1)
    else:
        sys.exit(f"No trobo on posar el bloc comú a {cami}")

    if parella:
        bloc = bloc_idiomes(*parella)
        if RE_IDIOMES.search(html):
            html = RE_IDIOMES.sub(lambda m: bloc, html, count=1)
        else:
            html = RE_HREFLANG_VELL.sub("", html)
            html = RE_CANONICAL.sub(lambda m: m.group(1) + "\n    " + bloc, html, count=1)

    if not RE_CAPCALERA.search(html) or not RE_PEU.search(html):
        sys.exit(f"Falta la capçalera o el peu a {cami}")
    html = RE_CAPCALERA.sub(lambda m: capcalera(idioma, seccio, url_altre), html, count=1)
    html = RE_PEU.sub(lambda m: peu(idioma), html, count=1)

    if html != original:
        with open(cami, "w", encoding="utf-8") as f:
            f.write(html)
        return True
    return False


def data_modificacio(cami):
    rel = os.path.relpath(cami, ARREL)
    avui = datetime.date.today().isoformat()
    try:
        brut = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=ARREL, capture_output=True, text=True).stdout
        if brut.strip():
            return avui
        data = subprocess.run(["git", "log", "-1", "--format=%cs", "--", rel], cwd=ARREL, capture_output=True, text=True).stdout.strip()
        return data or avui
    except OSError:
        return avui


def pagines_generades():
    """
    Les pàgines que escriu `eines/genera.py` (botiga i articles).

    Les deixa anotades a dades/pagines.json perquè el sitemap el segueixi
    fent un sol programa: així `python3 eines/web.py` tot sol continua
    deixant el sitemap sencer, sense haver de parlar amb l'ERP.
    """
    cami = os.path.join(ARREL, "dades", "pagines.json")
    if not os.path.exists(cami):
        return []
    with open(cami, encoding="utf-8") as f:
        try:
            dades = json.load(f)
        except ValueError:
            return []
    return [(p.get("ca"), p.get("es")) for p in dades if p.get("ca") or p.get("es")]


def entrada_sitemap(url, ca, es):
    url, ca, es = neta(url), neta(ca), neta(es)
    linies = ["  <url>",
              f"    <loc>{DOMINI}{url}</loc>",
              f"    <lastmod>{data_modificacio(fitxer(url))}</lastmod>"]
    # Els hreflang només si de debò hi ha les dues versions
    if ca and es:
        linies += [f'    <xhtml:link rel="alternate" hreflang="ca" href="{DOMINI}{ca}"/>',
                   f'    <xhtml:link rel="alternate" hreflang="es" href="{DOMINI}{es}"/>',
                   *([f'    <xhtml:link rel="alternate" hreflang="en" href="{DOMINI}{ANGLES[ca]}"/>'] if ca in ANGLES else []),
                   f'    <xhtml:link rel="alternate" hreflang="x-default" href="{DOMINI}{ca}"/>']
    linies.append("  </url>")
    return linies


def sitemap():
    linies = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for idx in (0, 1):
        for ca, es, _seccio, indexable in PARELLES:
            if not indexable:
                continue
            url = (ca, es)[idx]
            linies += entrada_sitemap(url, ca, es)

    for ca, en in ANGLES.items():
        es = next(p[1] for p in PARELLES if p[0] == ca)
        linies += entrada_sitemap(en, ca, es)

    for ca, es in pagines_generades():
        for url in (ca, es):
            if url and os.path.exists(fitxer(url)):
                linies += entrada_sitemap(url, ca, es)

    linies.append("</urlset>")
    with open(os.path.join(ARREL, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(linies) + "\n")


def main():
    canvis = []
    for ca, es, seccio, _indexable in PARELLES:
        for idioma, url, altre in (("ca", ca, es), ("es", es, ca)):
            cami = fitxer(url)
            if not os.path.exists(cami):
                sys.exit(f"Falta el fitxer {cami} (és a PARELLES)")
            if actualitza(cami, idioma, seccio, altre, (ca, es)):
                canvis.append(os.path.relpath(cami, ARREL))
    for ca, en in ANGLES.items():
        es = next(p[1] for p in PARELLES if p[0] == ca)
        if actualitza(fitxer(en), "en", "inici", ca, (ca, es)):
            canvis.append(os.path.relpath(fitxer(en), ARREL))
    for url, idioma, seccio in SOLES:
        cami = fitxer(url)
        altre = "/es/" if idioma == "ca" else "/"
        if actualitza(cami, idioma, seccio, altre, None):
            canvis.append(os.path.relpath(cami, ARREL))
    canvis += [c for c in neteja_tot() if c not in canvis]
    sitemap()
    print(f"{len(canvis)} pàgines actualitzades; sitemap.xml regenerat.")
    for c in canvis:
        print("  ·", c)


if __name__ == "__main__":
    main()
