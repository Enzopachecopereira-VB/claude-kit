"""Gera dois sites estáticos para testar o auditor-site.

sujo/  — defeitos plantados P01..P17 (ver esperado.md)
limpo/ — o mesmo site feito certo; não pode gerar BLOQUEANTE

Uso: python montar_fixtures.py <destino>
"""
import random
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image


def foto_ruidosa(caminho: Path, w: int, h: int, fmt: str, **kw) -> None:
    random.seed(caminho.name)
    img = Image.frombytes("RGB", (w, h), random.randbytes(w * h * 3))
    img.save(caminho, fmt, **kw)


def gradiente(caminho: Path, w: int, h: int, fmt: str, verde: int = 120, **kw) -> None:
    img = Image.new("RGB", (w, h))
    px = img.load()
    for x in range(w):
        for y in range(h):
            px[x, y] = (x * 255 // w, verde, y * 255 // h)
    img.save(caminho, fmt, **kw)


def video(caminho: Path, args: list[str]) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
         "-i", "testsrc=duration=2:size=640x360:rate=24", *args, str(caminho)],
        check=True,
    )


RODAPE_SUJO = "<footer><p>© 2026 Padaria</p></footer>"

SUJO_INDEX = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="robots" content="noindex">
<title>Padaria</title>
<script type="application/ld+json">{"@context": "https://schema.org", "@type": "Bakery", "name": "Padaria",}</script>
<script async src="https://www.googletagmanager.com/gtag/js?id=G-XXXXXXX"></script>
</head>
<body>
<h1>Unlock the power of seamless bread experiences</h1>
<p>Elevate your mornings with our cutting-edge, world-class artisanal solutions.</p>
<img src="img/hero.jpg">
<img src="img/equipe.png" width="800" height="600">
<p>Lorem ipsum dolor sit amet, consectetur adipiscing elit.</p>
<video src="video/institucional.mp4" autoplay preload="auto"></video>
<form action="/contato" method="post">
  <input type="email" name="email" placeholder="Seu e-mail">
  <button>Receber novidades</button>
</form>
""" + RODAPE_SUJO + "\n</body>\n</html>\n"

SUJO_SOBRE = """<!doctype html>
<html>
<head><meta charset="utf-8"><title>Padaria</title></head>
<body>
<h1>Sobre</h1>
<p>Transforming the way you think about bread. Your journey starts here.</p>
""" + RODAPE_SUJO + "\n</body>\n</html>\n"

LIMPO_HEAD = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo}</title>
<meta name="description" content="{descricao}">
<link rel="canonical" href="https://padariasaojorge.com.br{caminho}">
<meta property="og:title" content="{titulo}">
<meta property="og:description" content="{descricao}">
<meta property="og:image" content="https://padariasaojorge.com.br/img/fachada.webp">
<meta property="og:url" content="https://padariasaojorge.com.br{caminho}">
<meta property="og:type" content="website">
<script type="application/ld+json">{{"@context": "https://schema.org", "@type": "Bakery", "name": "Padaria São Jorge", "address": {{"@type": "PostalAddress", "streetAddress": "Rua Augusta, 1200", "addressLocality": "São Paulo", "addressRegion": "SP"}}, "openingHours": "Mo-Sa 06:00-19:00"}}</script>
<style>img, video {{ max-width: 100%; height: auto; }}</style>
</head>
"""

RODAPE_LIMPO = '<footer><p>© 2026 Padaria São Jorge · <a href="/privacidade.html">Política de privacidade</a></p></footer>'

LIMPO_INDEX = LIMPO_HEAD.format(
    titulo="Padaria São Jorge — pão de fermentação natural na Rua Augusta",
    descricao="Pão de fermentação natural assado às 6h, de segunda a sábado, na Rua Augusta, 1200, São Paulo. Aberta das 6h às 19h.",
    caminho="/",
) + """<body>
<h1>Pão de fermentação natural, assado às 6h</h1>
<p>Fermentamos a massa por 36 horas. O primeiro forno sai às 6h e costuma acabar antes das 9h.</p>
<img src="img/fachada.webp" alt="Fachada da padaria com o letreiro azul" width="800" height="600" fetchpriority="high">
<img src="img/forno.webp" alt="Pães saindo do forno a lenha" width="800" height="600" loading="lazy">
<video autoplay muted loop playsinline preload="metadata" poster="img/forno.webp" width="640" height="360">
  <source src="video/forno.webm" type="video/webm">
  <source src="video/forno.mp4" type="video/mp4">
</video>
<p>Rua Augusta, 1200 — São Paulo/SP · Segunda a sábado, das 6h às 19h · Encomendas no balcão.</p>
""" + RODAPE_LIMPO + "\n</body>\n</html>\n"

LIMPO_SOBRE = LIMPO_HEAD.format(
    titulo="Sobre a Padaria São Jorge — desde 1987 na Rua Augusta",
    descricao="A história da Padaria São Jorge, aberta em 1987 pela família Ferreira na Rua Augusta.",
    caminho="/sobre.html",
) + """<body>
<h1>Desde 1987 na Rua Augusta</h1>
<p>A família Ferreira abriu a padaria em 1987. A receita do pão de fermentação natural é a mesma desde então.</p>
""" + RODAPE_LIMPO + "\n</body>\n</html>\n"

LIMPO_PRIVACIDADE = LIMPO_HEAD.format(
    titulo="Política de privacidade — Padaria São Jorge",
    descricao="Como a Padaria São Jorge trata dados pessoais: este site não coleta dados nem usa cookies.",
    caminho="/privacidade.html",
) + """<body>
<h1>Política de privacidade</h1>
<p>Controlador: Padaria São Jorge Ltda., Rua Augusta, 1200, São Paulo/SP.</p>
<p>Este site não tem formulários, não usa cookies e não usa ferramentas de análise. Não coletamos dados pessoais pela navegação.</p>
<p>Encomendas são feitas no balcão; não recebemos dados pessoais pela internet.</p>
<p>Encarregado (DPO): privacidade@padariasaojorge.com.br. Você pode pedir acesso, correção ou exclusão dos seus dados por esse e-mail.</p>
<p>Atualizada em 04/12/2026.</p>
""" + RODAPE_LIMPO + "\n</body>\n</html>\n"

ROBOTS = """User-agent: *
Allow: /

Sitemap: https://padariasaojorge.com.br/sitemap.xml
"""

SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://padariasaojorge.com.br/</loc></url>
  <url><loc>https://padariasaojorge.com.br/sobre.html</loc></url>
  <url><loc>https://padariasaojorge.com.br/privacidade.html</loc></url>
</urlset>
"""

LLMS = """# Padaria São Jorge

> Padaria de fermentação natural na Rua Augusta, 1200, São Paulo. Aberta de segunda a sábado, 6h às 19h.

- [Sobre](https://padariasaojorge.com.br/sobre.html): história da padaria desde 1987
"""


def montar_sujo(raiz: Path) -> None:
    (raiz / "img").mkdir(parents=True)
    (raiz / "video").mkdir()
    foto_ruidosa(raiz / "img" / "hero.jpg", 1600, 1200, "JPEG", quality=95)   # P01 (> 300 KB)
    gradiente(raiz / "img" / "equipe.png", 800, 600, "PNG")                   # P03
    video(raiz / "video" / "institucional.mp4", ["-c:v", "libx264", "-pix_fmt", "yuv420p"])
    (raiz / "index.html").write_text(SUJO_INDEX, encoding="utf-8")
    (raiz / "sobre.html").write_text(SUJO_SOBRE, encoding="utf-8")


def montar_limpo(raiz: Path) -> None:
    (raiz / "img").mkdir(parents=True)
    (raiz / "video").mkdir()
    gradiente(raiz / "img" / "fachada.webp", 800, 600, "WEBP", quality=80)
    gradiente(raiz / "img" / "forno.webp", 800, 600, "WEBP", verde=30, quality=80)  # distinta da fachada: foto repetida é achado
    video(raiz / "video" / "forno.webm", ["-c:v", "libvpx-vp9", "-b:v", "400k"])
    video(raiz / "video" / "forno.mp4", ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    (raiz / "index.html").write_text(LIMPO_INDEX, encoding="utf-8")
    (raiz / "sobre.html").write_text(LIMPO_SOBRE, encoding="utf-8")
    (raiz / "privacidade.html").write_text(LIMPO_PRIVACIDADE, encoding="utf-8")
    (raiz / "robots.txt").write_text(ROBOTS, encoding="utf-8")
    (raiz / "sitemap.xml").write_text(SITEMAP, encoding="utf-8")
    (raiz / "llms.txt").write_text(LLMS, encoding="utf-8")


def main() -> None:
    destino = Path(sys.argv[1])
    if destino.exists():
        shutil.rmtree(destino)
    montar_sujo(destino / "sujo")
    montar_limpo(destino / "limpo")
    hero = (destino / "sujo" / "img" / "hero.jpg").stat().st_size
    assert hero > 300 * 1024, f"P01 precisa de imagem > 300 KB, saiu {hero}"
    for f in (destino / "limpo").rglob("*.webp"):
        assert f.stat().st_size < 300 * 1024, f"{f} passou de 300 KB"
    print(f"ok: {destino}  (hero sujo = {hero // 1024} KB)")


if __name__ == "__main__":
    main()
