"""Gera dois sites estáticos para testar o auditor-site.

sujo/  — defeitos plantados P01..P32 (ver esperado.md)
limpo/ — o mesmo site feito certo; não pode gerar BLOQUEANTE

Uso: python montar_fixtures.py <destino>

<destino> só é apagado se não existir, estiver vazio ou contiver apenas `sujo`/`limpo`
(saída de uma execução anterior); qualquer outra coisa dentro dele faz o script parar
sem apagar nada.

Requisitos: Python >= 3.9, Pillow, e ffmpeg no PATH com libx264 e libvpx-vp9.
"""
import random
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image
from PIL.TiffImagePlugin import IFDRational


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


def foto_com_gps(caminho: Path, w: int, h: int, **kw) -> None:
    """Gradiente JPEG com EXIF GPS (lat/long fictícios) para P24."""
    img = Image.new("RGB", (w, h))
    px = img.load()
    for x in range(w):
        for y in range(h):
            px[x, y] = (x * 255 // w, 90, y * 255 // h)
    exif = Image.Exif()
    exif[0x8825] = {  # IFD GPS
        1: "S",
        2: (IFDRational(23, 1), IFDRational(33, 1), IFDRational(0, 1)),
        3: "W",
        4: (IFDRational(46, 1), IFDRational(39, 1), IFDRational(0, 1)),
    }
    img.save(caminho, "JPEG", exif=exif.tobytes(), **kw)


def favicon_ruidoso(caminho: Path, lado: int) -> None:
    """Favicon ICO "pesado": ruído salvo sem compressão (BMP dentro do ICO), para P18."""
    random.seed(caminho.name)
    img = Image.frombytes("RGB", (lado, lado), random.randbytes(lado * lado * 3))
    try:
        img.save(caminho, "ICO", sizes=[(lado, lado)], bitmap_format="bmp")
    except TypeError:
        # Rede de segurança caso alguma versão rejeite o argumento. Atenção: Pillow < 10.1
        # NÃO cai aqui — ignora `bitmap_format` em silêncio e grava PNG dentro do ICO.
        # Quem garante o P18 é o assert de tamanho (> 100 KB) no main().
        img.save(caminho, "BMP")


def favicon_limpo(caminho: Path, lado: int, cor: tuple[int, int, int]) -> None:
    img = Image.new("RGB", (lado, lado), cor)
    img.save(caminho, "ICO", sizes=[(lado, lado)])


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
<!-- staging: https://hml.padaria.local/admin user=admin senha=padaria123 -->
<link rel="stylesheet" href="css/nao-existe.css">
<link rel="icon" href="/favicon.ico">
</head>
<body>
<h1>Unlock the power of seamless bread experiences</h1>
<p>Elevate your mornings with our cutting-edge, world-class artisanal solutions.</p>
<img src="img/hero.jpg">
<picture><source media="(min-width:1024px)" srcset="img/equipe-desk.jpg"><img src="img/equipe.png" width="800" height="600"></picture>
<p>Lorem ipsum dolor sit amet, consectetur adipiscing elit.</p>
<video src="video/institucional.mp4" autoplay preload="auto"></video>
<form action="/contato" method="post">
  <input type="email" name="email" placeholder="Seu e-mail">
  <button>Receber novidades</button>
</form>
<p><a href="contato.html">Contato</a></p>
""" + RODAPE_SUJO + """
<div style="height:3000px"></div><img src="img/rodape.jpg" alt="Rodapé" width="800" height="600" loading="lazy">
<script>addEventListener('load',()=>document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager'))</script>
</body>
</html>
"""

SUJO_SOBRE = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Padaria</title>
<link rel="canonical" href="http://localhost:3000/sobre">
<meta property="og:image" content="/img/og.png">
</head>
<body>
<h1>Sobre</h1>
<p>Transforming the way you think about bread. Your journey starts here.</p>
<img src="img/fachada-gps.jpg" alt="Fachada" width="400" height="300">
<iframe src="https://www.youtube.com/embed/dQw4w9WgXcQ" width="560" height="315" title="Vídeo"></iframe>
<form method="get" action="/obrigado"><input type="email" name="email"><button type="submit">Quero receber</button></form>
""" + RODAPE_SUJO + "\n</body>\n</html>\n"

SUJO_ELEMENTS = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>[Name]: [what it is]</title>
</head>
<body>
<h1>Elements</h1>
<footer><p>Design by HTML5 UP</p></footer>
</body>
</html>
"""

SUJO_CONTATO = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title></title>
<script>document.title = 'Contato — Padaria';</script>
</head>
<body>
<h1>Fale com a padaria</h1>
<p>Entre em contato para encomendas e dúvidas.</p>
<a href="#" class="btn">Fale conosco</a>
<p><a href="https://instagram.com/">Instagram</a></p>
<footer><p>© 2019 Padaria · Design by Colorlib</p></footer>
</body>
</html>
"""

SUJO_ROBOTS = """User-agent: *
Disallow: /css/
Disallow: /js/
"""

LEADS_CSV = """nome,email,cpf,telefone
Maria Silva,maria.silva@example.com,123.456.789-00,(11) 91234-5678
João Souza,joao.souza@example.com,987.654.321-00,(21) 92345-6789
Ana Pereira,ana.pereira@example.com,111.222.333-44,(31) 93456-7890
"""

LIMPO_HEAD = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="/favicon.ico">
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
<img src="img/forno.webp" alt="Pães saindo do forno a lenha" width="800" height="600">
<video autoplay muted loop playsinline preload="metadata" poster="img/poster.webp" width="640" height="360">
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
    foto_ruidosa(raiz / "img" / "hero.jpg", 1600, 1200, "JPEG", quality=95)          # P01 (> 300 KB)
    gradiente(raiz / "img" / "equipe.png", 800, 600, "PNG")                          # P03
    foto_ruidosa(raiz / "img" / "equipe-desk.jpg", 1400, 1050, "JPEG", quality=95)   # P31 (> 300 KB)
    foto_com_gps(raiz / "img" / "fachada-gps.jpg", 400, 300, quality=80)             # P24 (EXIF GPS, < 300 KB)
    gradiente(raiz / "img" / "rodape.jpg", 800, 600, "JPEG", verde=60, quality=80)   # P30 (< 300 KB)
    video(raiz / "video" / "institucional.mp4", ["-c:v", "libx264", "-pix_fmt", "yuv420p"])
    favicon_ruidoso(raiz / "favicon.ico", 256)                                       # P18 (> 100 KB)
    (raiz / "index.html").write_text(SUJO_INDEX, encoding="utf-8")
    (raiz / "sobre.html").write_text(SUJO_SOBRE, encoding="utf-8")
    (raiz / "elements.html").write_text(SUJO_ELEMENTS, encoding="utf-8")             # P19 (sem link)
    (raiz / "contato.html").write_text(SUJO_CONTATO, encoding="utf-8")               # P29
    (raiz / "robots.txt").write_text(SUJO_ROBOTS, encoding="utf-8")                  # P09 + P22
    (raiz / "leads.csv").write_text(LEADS_CSV, encoding="utf-8")                     # P23


def montar_limpo(raiz: Path) -> None:
    (raiz / "img").mkdir(parents=True)
    (raiz / "video").mkdir()
    gradiente(raiz / "img" / "fachada.webp", 800, 600, "WEBP", quality=80)
    gradiente(raiz / "img" / "forno.webp", 800, 600, "WEBP", verde=30, quality=80)   # distinta da fachada: foto repetida é achado
    gradiente(raiz / "img" / "poster.webp", 800, 600, "WEBP", verde=200, quality=80)  # distinta das outras duas
    video(raiz / "video" / "forno.webm", ["-c:v", "libvpx-vp9", "-b:v", "400k"])
    video(raiz / "video" / "forno.mp4", ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    favicon_limpo(raiz / "favicon.ico", 32, (20, 80, 180))                            # < 5 KB
    (raiz / "index.html").write_text(LIMPO_INDEX, encoding="utf-8")
    (raiz / "sobre.html").write_text(LIMPO_SOBRE, encoding="utf-8")
    (raiz / "privacidade.html").write_text(LIMPO_PRIVACIDADE, encoding="utf-8")
    (raiz / "robots.txt").write_text(ROBOTS, encoding="utf-8")
    (raiz / "sitemap.xml").write_text(SITEMAP, encoding="utf-8")
    (raiz / "llms.txt").write_text(LLMS, encoding="utf-8")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("uso: python montar_fixtures.py <destino>")
    if shutil.which("ffmpeg") is None:
        sys.exit("erro: ffmpeg não encontrado no PATH (precisa de libx264 e libvpx-vp9).")
    destino = Path(sys.argv[1])
    if destino.exists():
        if not destino.is_dir():
            sys.exit(f"erro: {destino} existe e não é pasta; nada foi apagado.")
        estranhos = sorted(p.name for p in destino.iterdir() if p.name not in ("sujo", "limpo"))
        if estranhos:
            sys.exit(
                f"erro: {destino} contém outras coisas além de sujo/limpo ({', '.join(estranhos)}); "
                "nada foi apagado. Use uma pasta nova ou vazia."
            )
        shutil.rmtree(destino)
    montar_sujo(destino / "sujo")
    montar_limpo(destino / "limpo")

    hero = (destino / "sujo" / "img" / "hero.jpg").stat().st_size
    assert hero > 300 * 1024, f"P01 precisa de imagem > 300 KB, saiu {hero}"

    favicon_sujo = (destino / "sujo" / "favicon.ico").stat().st_size
    assert favicon_sujo > 100 * 1024, f"P18 precisa de favicon.ico > 100 KB, saiu {favicon_sujo}"

    equipe_desk = (destino / "sujo" / "img" / "equipe-desk.jpg").stat().st_size
    assert equipe_desk > 300 * 1024, f"P31 precisa de equipe-desk.jpg > 300 KB, saiu {equipe_desk}"

    rodape = (destino / "sujo" / "img" / "rodape.jpg").stat().st_size
    assert rodape < 300 * 1024, f"P30 precisa de rodape.jpg < 300 KB, saiu {rodape}"

    gps = Image.open(destino / "sujo" / "img" / "fachada-gps.jpg").getexif().get_ifd(0x8825)
    assert gps, "P24 precisa de EXIF GPS em fachada-gps.jpg"

    acima_dobra = sum(
        (destino / "sujo" / "img" / n).stat().st_size for n in ("hero.jpg", "equipe.png", "rodape.jpg")
    )
    assert acima_dobra > 1536 * 1024, (
        f"P32 precisa de hero.jpg + equipe.png + rodape.jpg > 1,5 MB, saiu {acima_dobra}"
    )

    for nome in ("forno.webm", "forno.mp4"):
        v = destino / "limpo" / "video" / nome
        assert v.exists() and v.stat().st_size > 0, f"limpo/video/{nome} precisa existir com > 0 bytes"

    favicon_limpo_tam = (destino / "limpo" / "favicon.ico").stat().st_size
    assert favicon_limpo_tam < 5 * 1024, f"favicon.ico do limpo precisa de < 5 KB, saiu {favicon_limpo_tam}"

    for f in (destino / "limpo").rglob("*.webp"):
        assert f.stat().st_size < 300 * 1024, f"{f} passou de 300 KB"

    print(
        f"ok: {destino}  (hero sujo = {hero // 1024} KB, favicon sujo = {favicon_sujo // 1024} KB, "
        f"equipe-desk sujo = {equipe_desk // 1024} KB, rodape sujo = {rodape // 1024} KB, "
        f"soma P32 = {acima_dobra // 1024} KB, favicon limpo = {favicon_limpo_tam} B, GPS ok)"
    )


if __name__ == "__main__":
    main()
