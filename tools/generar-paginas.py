#!/usr/bin/env python3
"""Genera páginas HTML estáticas (para Google) de las noticias y los perfiles de requisitos.

Lee data/sitio.json, data/noticias.json y data/requisitos.json (lo que se edita en Pages CMS) y escribe:
  noticias/index.html, noticias/<slug>/index.html
  requisitos/index.html, requisitos/<perfil>/index.html
  sitemap.xml
Las páginas llevan el texto escrito en el HTML (Google no depende de JavaScript para leerlo).
Lo corre la Action "Generar páginas" cuando cambian esos datos. Uso local: python3 tools/generar-paginas.py
"""
import html
import json
import os
import re
import shutil
import unicodedata
import urllib.parse

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITIO = 'https://auto-opciones.com'
SLUG_PERFIL = {'pf': 'persona-fisica', 'pfae': 'persona-fisica-con-actividad-empresarial',
               'pm': 'persona-moral', 'ap': 'arrendamiento-puro', 'af': 'arrendamiento-financiero'}


def leer(nombre):
    with open(os.path.join(RAIZ, 'data', nombre), encoding='utf-8') as f:
        return json.load(f)


def uno(v):
    return v[0] if isinstance(v, list) and v else (v or {})


def slug(texto):
    # Igual que slug() de ao.js: sin acentos, minúsculas, todo lo demás a guiones, máx. 80.
    t = unicodedata.normalize('NFD', str(texto or ''))
    t = ''.join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')[:80]


e = html.escape


def enlazar(texto):
    """Escapa el texto y convierte las URLs en enlaces."""
    partes = re.split(r'(https?://[^\s<>"]+)', texto)
    out = []
    for p in partes:
        if re.match(r'https?://', p):
            url = p.rstrip('.,;)')
            resto = p[len(url):]
            out.append('<a href="%s" rel="noopener" target="_blank">%s</a>%s' % (e(url), e(url), e(resto)))
        else:
            out.append(e(p))
    return ''.join(out)


def parrafos_nota(contenido):
    """Separa el cuerpo de la nota de su bloque de fuentes."""
    cuerpo, fuentes = contenido, ''
    m = re.search(r'\n\s*Fuentes consultadas:\s*\n', contenido)
    if m:
        cuerpo, fuentes = contenido[:m.start()], contenido[m.end():]
    ps = [p.strip() for p in re.split(r'\n\s*\n', cuerpo.strip()) if p.strip()]
    fs = [f.strip() for f in fuentes.strip().splitlines() if f.strip()]
    return ps, fs


def fuente_html(linea):
    m = re.match(r'(.*?):\s*(https?://\S+)\s*$', linea)
    if m:
        return '<li><a href="%s" rel="noopener" target="_blank">%s</a></li>' % (e(m.group(2)), e(m.group(1)))
    return '<li>%s</li>' % enlazar(linea)


def plantilla(sitio, *, titulo, descripcion, ruta, cuerpo, imagen=None, jsonld=None, con_cta=True):
    contacto = uno(sitio.get('contacto'))
    analitica = uno(sitio.get('ajustes')).get('analitica') or {}
    colores = uno(sitio.get('colores'))
    azul = colores.get('azul', '#1F3466')
    naranja = colores.get('principal', '#EE8A52')
    acento = colores.get('texto_acento', '#9C4A1E')
    suave = colores.get('fondo_suave', '#FEF3EB')
    wa = re.sub(r'\D', '', contacto.get('whatsapp') or contacto.get('telefono') or '')
    wa = ('52' + wa) if len(wa) == 10 else wa
    frase = contacto.get('frase', '')
    url = SITIO + ruta
    img = imagen or (SITIO + '/assets/AutoOpciones_og.png')
    redes = []
    for r in contacto.get('redes') or []:
        for dom, nom in (('facebook.com', 'Facebook'), ('instagram.com', 'Instagram'), ('tiktok.com', 'TikTok'),
                         ('youtube.com', 'YouTube'), ('linkedin.com', 'LinkedIn')):
            if dom in r:
                redes.append('<a href="%s" rel="noopener" target="_blank">%s</a>' % (e(r), nom))
    legales = ''.join('<a href="%s">%s</a>' % (e(l.get('enlace', '')), e(l.get('texto', '')))
                      for l in contacto.get('legales') or [])
    scripts = ''
    if re.fullmatch(r'[0-9a-f-]{36}', analitica.get('umami_id', '') or ''):
        scripts += ('<script defer src="https://cloud.umami.is/script.js" data-website-id="%s" '
                    'data-domains="auto-opciones.com,www.auto-opciones.com" data-do-not-track="true"></script>\n'
                    % analitica['umami_id'])
    if re.fullmatch(r'[0-9a-f]{32}', analitica.get('cloudflare_token', '') or ''):
        scripts += ('<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
                    'data-cf-beacon=\'{"token": "%s"}\'></script>\n' % analitica['cloudflare_token'])
    ld = ('<script type="application/ld+json">%s</script>\n' % json.dumps(jsonld, ensure_ascii=False)) if jsonld else ''
    cta = ''
    if wa and con_cta:
        msg = 'Hola, vi su página "%s" y quiero un comparativo para comprar un auto nuevo.' % titulo
        cta = ('<section class="cta"><p>¿Quieres que comparemos opciones para ti?</p>'
               '<a class="boton" href="https://wa.me/%s?text=%s" rel="noopener" target="_blank" '
               'data-umami-event="lead" data-umami-event-tipo="pagina">Pide tu comparativo por WhatsApp</a></section>'
               % (wa, urllib.parse.quote(msg)))
    return f'''<!DOCTYPE html>
<html lang="es-MX">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titulo)} | Auto-Opciones</title>
<meta name="description" content="{e(descripcion)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="article">
<meta property="og:locale" content="es_MX">
<meta property="og:site_name" content="Auto-Opciones">
<meta property="og:title" content="{e(titulo)}">
<meta property="og:description" content="{e(descripcion)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(img)}">
<meta name="theme-color" content="{e(azul)}">
<link rel="icon" href="/AutoOpciones_Logo/06_favicon/favicon.ico?v=2" sizes="any">
<link rel="icon" type="image/svg+xml" href="/AutoOpciones_Logo/06_favicon/favicon.svg?v=2">
<link rel="apple-touch-icon" href="/AutoOpciones_Logo/06_favicon/favicon_180.png?v=2">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;800&display=swap">
<style>
:root{{--azul:{azul};--naranja:{naranja};--acento:{acento};--suave:{suave};--gris:#56607A}}
*{{box-sizing:border-box}}
body{{margin:0;background:#fff;color:var(--azul);font-family:Archivo,system-ui,sans-serif;font-size:17px;line-height:1.6}}
a{{color:var(--acento)}}a:hover{{color:var(--naranja)}}
a:focus-visible{{outline:3px solid var(--naranja);outline-offset:2px;border-radius:4px}}
header{{border-bottom:1px solid #E6E8EF;background:#fff}}
.barra{{max-width:1080px;margin:0 auto;padding:14px 16px;display:flex;align-items:center;justify-content:space-between;gap:16px}}
.barra img{{height:28px;display:block}}
.barra nav{{display:flex;gap:18px;font-size:15px;font-weight:500}}
.barra nav a{{color:var(--azul);text-decoration:none}}
main{{max-width:760px;margin:0 auto;padding:28px 16px 48px}}
.migas{{font-size:14px;color:var(--gris);margin-bottom:18px}}.migas a{{color:var(--gris)}}
.categoria{{display:inline-block;font-size:13px;font-weight:600;color:var(--acento);background:var(--suave);padding:4px 10px;border-radius:999px;margin-bottom:12px}}
h1{{font-weight:500;font-size:clamp(28px,5vw,42px);line-height:1.15;letter-spacing:-.02em;margin:0 0 14px}}
h2{{font-weight:600;font-size:22px;margin:36px 0 10px}}
.lead{{font-size:19px;color:var(--gris);margin:0 0 22px}}
.foto{{width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;border-radius:18px;margin:4px 0 24px;display:block}}
.fuentes{{font-size:15px;color:var(--gris)}}.fuentes li{{margin:4px 0}}
.aviso{{font-size:15px;color:var(--gris);border-left:3px solid var(--naranja);padding:6px 0 6px 14px;margin:24px 0}}
ul.lista li{{margin:6px 0}}
.tarjetas{{display:grid;gap:14px;padding:0;list-style:none;margin:0}}
.tarjetas a{{display:block;border:1px solid #E6E8EF;border-radius:16px;padding:16px 18px;text-decoration:none;color:var(--azul)}}
.tarjetas a:hover{{border-color:var(--naranja)}}
.tarjetas strong{{display:block;font-size:18px;font-weight:600}}.tarjetas span{{color:var(--gris);font-size:15px}}
.cta{{background:var(--suave);border-radius:18px;padding:20px;margin:36px 0 0}}.cta p{{margin:0 0 12px;font-weight:600}}
.boton{{display:inline-block;background:var(--azul);color:#fff;text-decoration:none;font-weight:600;padding:13px 20px;border-radius:14px;min-height:48px}}
.boton:hover{{color:#fff;background:#16264b}}
.secundario{{display:inline-block;margin-top:14px;font-weight:600}}
.contactos{{display:grid;gap:12px;margin:8px 0 8px}}.contactos a{{display:flex;flex-direction:column;border:1px solid #E6E8EF;border-radius:16px;padding:16px 18px;text-decoration:none;color:var(--azul)}}.contactos a:hover{{border-color:var(--naranja)}}.contactos strong{{font-size:18px;font-weight:600}}.contactos span{{color:var(--gris);font-size:15px}}
ol.pasos{{padding-left:20px}}ol.pasos li{{margin:10px 0}}
footer{{background:#F7F5F2;border-top:1px solid #E6E8EF;font-size:15px;color:var(--gris)}}
footer .pie{{max-width:1080px;margin:0 auto;padding:24px 16px;display:flex;flex-wrap:wrap;gap:10px 24px;align-items:center;justify-content:space-between}}
footer .pie div{{display:flex;flex-wrap:wrap;gap:8px 16px}}
@media (max-width:560px){{.barra{{flex-wrap:wrap;gap:8px}}.barra img{{height:24px;width:auto}}.barra nav{{width:100%;gap:16px;font-size:15px;overflow-x:auto}}}}
</style>
{scripts}{ld}</head>
<body>
<header><div class="barra"><a href="/" aria-label="Auto-Opciones, inicio"><img src="/AutoOpciones_Logo/02_solo-texto/AutoOpciones_02_solo-texto.svg" alt="Auto-Opciones" width="170" height="28"></a>
<nav aria-label="Secciones"><a href="/">Catálogo</a><a href="/noticias/">Noticias</a><a href="/requisitos/">Requisitos</a><a href="/contacto/">Contacto</a></nav></div></header>
<main>
{cuerpo}
{cta}
</main>
<footer><div class="pie"><span>{e(frase)}</span><div>{''.join(redes)}{legales}</div></div></footer>
</body>
</html>
'''


ORG_ID = SITIO + '/#organizacion'


def organizacion(sitio):
    """Ficha de la empresa (schema.org) con los datos de contacto y redes del CMS."""
    ct = uno(sitio.get('contacto'))
    tel = re.sub(r'\D', '', ct.get('telefono') or '')
    org = {'@type': 'Organization', '@id': ORG_ID, 'name': 'Auto-Opciones', 'alternateName': 'Auto Opciones',
           'url': SITIO + '/', 'logo': SITIO + '/AutoOpciones_Logo/02_solo-texto/AutoOpciones_02_solo-texto.svg',
           'image': SITIO + '/assets/AutoOpciones_og.png',
           'description': 'Bróker de autos nuevos en Monterrey: comparamos agencias y financieras para que compres tu auto con toda la información.',
           'areaServed': {'@type': 'AdministrativeArea', 'name': 'Monterrey y su área metropolitana, Nuevo León'}}
    if ct.get('frase'):
        org['slogan'] = ct['frase']
    if len(tel) == 10:
        org['telephone'] = '+52' + tel
    correos = ct.get('correos') or []
    if correos:
        org['email'] = correos[0]
    redes = [r for r in (ct.get('redes') or []) if re.match(r'https?://', r)]
    if redes:
        org['sameAs'] = redes
    return org


def actualizar_index(sitio):
    """Escribe la ficha de la empresa en index.html (entre marcas) para que Google la lea sin JavaScript."""
    ruta = os.path.join(RAIZ, 'index.html')
    with open(ruta, encoding='utf-8') as f:
        html_idx = f.read()
    bloque = ('<!-- org-jsonld:inicio (lo escribe tools/generar-paginas.py; no editar a mano) -->\n'
              '<script type="application/ld+json">%s</script>\n<!-- org-jsonld:fin -->'
              % json.dumps(dict({'@context': 'https://schema.org'}, **organizacion(sitio)), ensure_ascii=False))
    if '<!-- org-jsonld:inicio' in html_idx:
        html_idx = re.sub(r'<!-- org-jsonld:inicio.*?<!-- org-jsonld:fin -->', lambda m: bloque, html_idx, flags=re.S)
    else:
        html_idx = html_idx.replace('</head>', bloque + '\n</head>', 1)
    with open(ruta, 'w', encoding='utf-8') as f:
        f.write(html_idx)


def escribir(ruta_rel, contenido):
    destino = os.path.join(RAIZ, ruta_rel.strip('/'), 'index.html')
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, 'w', encoding='utf-8') as f:
        f.write(contenido)


def main():
    sitio = leer('sitio.json')
    notas = leer('noticias.json')
    notas = notas if isinstance(notas, list) else notas.get('noticias', [])
    perfiles = leer('requisitos.json')
    perfiles = perfiles if isinstance(perfiles, list) else perfiles.get('perfiles', [])
    req_txt = uno(sitio.get('requisitos'))
    urls = ['/']

    # Limpia lo generado antes, para que una nota borrada o renombrada no deje su página vieja.
    for carpeta in ('noticias', 'requisitos', 'contacto'):
        shutil.rmtree(os.path.join(RAIZ, carpeta), ignore_errors=True)

    # ---- Noticias
    visibles = [n for n in notas if n.get('mostrar', True) is not False and str(n.get('contenido') or '').strip()]
    tarjetas = []
    notas_pag = []
    for n in visibles:
        s = slug(n['titulo'])
        ruta = '/noticias/%s/' % s
        ps, fs = parrafos_nota(n['contenido'])
        aviso = [p for p in ps if p.startswith('Este texto es informativo')]
        ps = [p for p in ps if not p.startswith('Este texto es informativo')]
        foto = (SITIO + '/' + n['foto'].lstrip('/')) if n.get('foto') else None
        cuerpo = '<nav class="migas" aria-label="Ruta"><a href="/">Inicio</a> › <a href="/noticias/">Noticias y tips</a></nav>\n<article>\n'
        if n.get('categoria'):
            cuerpo += '<span class="categoria">%s</span>\n' % e(n['categoria'])
        cuerpo += '<h1>%s</h1>\n' % e(n['titulo'])
        if n.get('resumen'):
            cuerpo += '<p class="lead">%s</p>\n' % e(n['resumen'])
        if foto:
            cuerpo += '<img class="foto" src="%s" alt="" width="1200" height="675">\n' % e('/' + n['foto'].lstrip('/'))
        cuerpo += ''.join('<p>%s</p>\n' % enlazar(p) for p in ps)
        if aviso:
            cuerpo += '<p class="aviso">%s</p>\n' % e(aviso[0])
        if fs:
            cuerpo += '<h2>Fuentes consultadas</h2>\n<ul class="fuentes">%s</ul>\n' % ''.join(fuente_html(f) for f in fs)
        cuerpo += '</article>'
        ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': n['titulo'][:110],
              'description': n.get('resumen', ''), 'inLanguage': 'es-MX', 'mainEntityOfPage': SITIO + ruta,
              'author': {'@id': ORG_ID}, 'publisher': {'@id': ORG_ID}}
        if foto:
            ld['image'] = [foto]
        notas_pag.append((n, s, ruta, cuerpo, foto, ld))
    # Segunda pasada: cada nota enlaza a 3 relacionadas (misma categoría primero, luego las más recientes).
    for n, s, ruta, cuerpo, foto, ld in notas_pag:
        otras = [x for x in notas_pag if x[0] is not n]
        otras.sort(key=lambda x: 0 if str(x[0].get('categoria', '')).lower() == str(n.get('categoria', '')).lower() else 1)
        if otras:
            cuerpo += ('\n<h2>También te puede interesar</h2>\n<ul class="tarjetas">%s</ul>'
                       % ''.join('<li><a href="%s"><strong>%s</strong><span>%s</span></a></li>'
                                 % (x[2], e(x[0]['titulo']), e(x[0].get('resumen', ''))) for x in otras[:3]))
        ld = {'@context': 'https://schema.org', '@graph': [dict(ld, **{'@context': None}), organizacion(sitio)]}
        ld['@graph'][0].pop('@context', None)
        escribir(ruta, plantilla(sitio, titulo=n['titulo'], descripcion=n.get('resumen') or n['titulo'], ruta=ruta,
                                 cuerpo=cuerpo, imagen=foto, jsonld=ld))
        urls.append(ruta)
        tarjetas.append('<li><a href="%s"><strong>%s</strong><span>%s</span></a></li>'
                        % (ruta, e(n['titulo']), e(n.get('resumen', ''))))
    if visibles:
        cuerpo = ('<nav class="migas" aria-label="Ruta"><a href="/">Inicio</a> › Noticias y tips</nav>\n'
                  '<h1>Noticias y tips para comprar tu auto</h1>\n'
                  '<p class="lead">Guías cortas sobre crédito, seguros, impuestos y cuidado de tu auto, con sus fuentes.</p>\n'
                  '<ul class="tarjetas">%s</ul>' % ''.join(tarjetas))
        escribir('/noticias/', plantilla(sitio, titulo='Noticias y tips para comprar tu auto',
                                         descripcion='Guías cortas sobre crédito automotriz, seguros, impuestos y cuidado de tu auto en Monterrey.',
                                         ruta='/noticias/', cuerpo=cuerpo))
        urls.append('/noticias/')

    # ---- Requisitos
    nota_req = req_txt.get('nota', '')
    tarjetas = []
    vis_perfiles = [p for p in perfiles if p.get('id') and p.get('mostrar', True) is not False]
    for p in vis_perfiles:
        s = SLUG_PERFIL.get(p['id']) or slug(p.get('titulo') or p['id'])
        ruta = '/requisitos/%s/' % s
        titulo = 'Requisitos de crédito de auto: %s' % (p.get('titulo') or p.get('pestana'))
        desc = 'Documentos y condiciones de referencia para pedir un crédito de auto como %s. %s' % (
            (p.get('titulo') or '').lower(), nota_req)
        otros = ''.join('<li><a href="/requisitos/%s/"><strong>%s</strong><span>%s</span></a></li>'
                        % (SLUG_PERFIL.get(o['id']) or slug(o.get('titulo', '')), e(o.get('titulo', '')), e(o.get('para', '')))
                        for o in vis_perfiles if o is not p)
        cuerpo = ('<nav class="migas" aria-label="Ruta"><a href="/">Inicio</a> › <a href="/requisitos/">Requisitos</a></nav>\n'
                  '<h1>%s</h1>\n<p class="lead">%s</p>\n' % (e(titulo), e(p.get('para', ''))))
        if nota_req:
            cuerpo += '<p class="aviso">%s</p>\n' % e(nota_req)
        if p.get('documentos'):
            cuerpo += '<h2>Documentos</h2>\n<ul class="lista">%s</ul>\n' % ''.join('<li>%s</li>' % e(d) for d in p['documentos'])
        if p.get('condiciones'):
            cuerpo += '<h2>Condiciones</h2>\n<ul class="lista">%s</ul>\n' % ''.join('<li>%s</li>' % e(c) for c in p['condiciones'])
        cuerpo += ('<a class="secundario" href="/#/requisitos/%s">Usa la lista interactiva y marca los documentos que ya tienes →</a>\n'
                   % e(p['id']))
        if otros:
            cuerpo += '<h2>Otros perfiles</h2>\n<ul class="tarjetas">%s</ul>' % otros
        escribir(ruta, plantilla(sitio, titulo=titulo, descripcion=desc, ruta=ruta, cuerpo=cuerpo))
        urls.append(ruta)
        tarjetas.append('<li><a href="%s"><strong>%s</strong><span>%s</span></a></li>'
                        % (ruta, e(p.get('titulo', '')), e(p.get('para', ''))))
    if vis_perfiles:
        cuerpo = ('<nav class="migas" aria-label="Ruta"><a href="/">Inicio</a> › Requisitos</nav>\n'
                  '<h1>Requisitos para un crédito de auto</h1>\n'
                  '<p class="lead">Elige tu perfil para ver los documentos y condiciones de referencia.</p>\n')
        if nota_req:
            cuerpo += '<p class="aviso">%s</p>\n' % e(nota_req)
        cuerpo += '<ul class="tarjetas">%s</ul>' % ''.join(tarjetas)
        escribir('/requisitos/', plantilla(sitio, titulo='Requisitos para un crédito de auto',
                                           descripcion='Documentos y condiciones de referencia para pedir un crédito de auto según tu perfil: persona física, con actividad empresarial, persona moral o arrendamiento.',
                                           ruta='/requisitos/', cuerpo=cuerpo))
        urls.append('/requisitos/')

    # ---- Contacto
    ct = uno(sitio.get('contacto'))
    wa = re.sub(r'\D', '', ct.get('whatsapp') or ct.get('telefono') or '')
    wa = ('52' + wa) if len(wa) == 10 else wa
    tel = re.sub(r'\D', '', ct.get('telefono') or '')
    correo = (ct.get('correos') or [''])[0]
    items = []
    if wa:
        items.append('<a href="https://wa.me/%s?text=%s" rel="noopener" target="_blank" data-umami-event="whatsapp" data-umami-event-origen="contacto"><strong>WhatsApp</strong><span>%s · la forma más rápida de pedir tu comparativo</span></a>'
                     % (wa, urllib.parse.quote('Hola, quiero un comparativo para comprar un auto nuevo.'), e(ct.get('whatsapp') or ct.get('telefono') or '')))
    if len(tel) == 10:
        items.append('<a href="tel:+52%s" data-umami-event="llamada" data-umami-event-origen="contacto"><strong>Llámanos</strong><span>%s</span></a>' % (tel, e(ct.get('telefono'))))
    if correo:
        items.append('<a href="mailto:%s" data-umami-event="correo" data-umami-event-origen="contacto"><strong>Correo</strong><span>%s</span></a>' % (e(correo), e(correo)))
    pasos = next((x.get('pasos') for x in sitio.get('secciones', []) if x.get('tipo') == 'como_funciona'), []) or []
    cuerpo = ('<nav class="migas" aria-label="Ruta"><a href="/">Inicio</a> › Contacto</nav>\n'
              '<h1>Contacto</h1>\n'
              '<p class="lead">Escríbenos y te ayudamos a comparar opciones de agencias y financieras para tu auto nuevo. '
              'Atendemos Monterrey y su área metropolitana.</p>\n'
              '<div class="contactos">%s</div>\n' % ''.join(items))
    if pasos:
        cuerpo += '<h2>Cómo trabajamos</h2>\n<ol class="pasos">%s</ol>\n' % ''.join(
            '<li><strong>%s.</strong> %s</li>' % (e(x.get('titulo', '')), e(x.get('texto', ''))) for x in pasos)
    redes_ct = [(r, n) for r in (ct.get('redes') or []) for d, n in (('facebook.com', 'Facebook'), ('instagram.com', 'Instagram'), ('tiktok.com', 'TikTok')) if d in r]
    if redes_ct:
        cuerpo += '<h2>Síguenos</h2>\n<p>%s</p>\n' % ' · '.join('<a href="%s" rel="noopener" target="_blank">%s</a>' % (e(r), n) for r, n in redes_ct)
    legales = ct.get('legales') or []
    if legales:
        cuerpo += '<p class="aviso">Cuando nos escribes, tratamos tus datos conforme a nuestro <a href="%s">%s</a>.</p>' % (e(legales[0].get('enlace', '')), e(legales[0].get('texto', 'aviso de privacidad').lower()))
    ld_ct = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'ContactPage', 'name': 'Contacto · Auto-Opciones', 'url': SITIO + '/contacto/', 'about': {'@id': ORG_ID}, 'inLanguage': 'es-MX'},
        organizacion(sitio)]}
    escribir('/contacto/', plantilla(sitio, titulo='Contacto', ruta='/contacto/', cuerpo=cuerpo, jsonld=ld_ct, con_cta=False,
                                     descripcion='Contacta a Auto-Opciones por WhatsApp, teléfono o correo. Bróker de autos nuevos en Monterrey y su área metropolitana.'))
    urls.append('/contacto/')

    actualizar_index(sitio)

    # ---- sitemap.xml (conserva el aviso de privacidad y cualquier página fija listada en EXTRA)
    extra = ['/aviso-de-privacidad.html']
    lineas = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls + extra:
        lineas += ['  <url>', '    <loc>%s%s</loc>' % (SITIO, u), '  </url>']
    lineas.append('</urlset>')
    with open(os.path.join(RAIZ, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lineas) + '\n')
    print('Páginas generadas: %d' % (len(urls) - 1))
    for u in urls:
        print('  ' + u)


if __name__ == '__main__':
    main()
