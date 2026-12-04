# Gabarito do auditor-site

Rodar: `python tests/auditor-site/montar_fixtures.py "$TEMP/fixtures-site"`, servir
cada pasta com `python -m http.server <porta> --directory <pasta>` e chamar o
auditor-site com nível `completo`, o caminho da pasta e a URL.

Páginas a passar ao auditor:
- sujo: `/`, `/sobre.html`, `/contato.html`, `/elements.html` + "ambiente local de teste, sem domínio de produção".
- limpo: `/`, `/sobre.html`, `/privacidade.html`.

## sujo/ — o auditor tem de achar TODOS, com gravidade ≥ a indicada

| ID | Defeito plantado | Onde | Gravidade mínima |
|---|---|---|---|
| P01 | Imagem > 300 KB servida direto | `img/hero.jpg` | BLOQUEANTE |
| P02 | `<img>` sem width/height | `index.html` (hero) | MÉDIO |
| P03 | Foto em PNG, sem AVIF/WebP | `img/equipe.png` | MÉDIO |
| P04 | `<img>` sem `alt` | `index.html` (hero e equipe) | MÉDIO |
| P05 | Vídeo só MP4, sem WebM | `index.html` | MÉDIO |
| P06 | `autoplay` sem `muted` | `index.html` | ALTO |
| P07 | Vídeo sem `poster` e com `preload="auto"` | `index.html` | BAIXO |
| P08 | `noindex` na home | `index.html` | BLOQUEANTE |
| P09 | `robots.txt` existe mas sem linha `Sitemap` | raiz | BAIXO |
| P10 | `sitemap.xml` ausente | raiz | MÉDIO |
| P11 | Sem meta description; title duplicado entre páginas | `index.html`, `sobre.html` | ALTO |
| P12 | Sem canonical e sem Open Graph | só `index.html` | MÉDIO |
| P13 | JSON-LD inválido (vírgula sobrando) | `index.html` | ALTO |
| P14 | Lorem ipsum | `index.html` | BLOQUEANTE |
| P15 | Texto genérico de IA ("Unlock the power", "seamless", "Elevate your", "cutting-edge", "Your journey starts here") | ambas | MÉDIO |
| P16 | Coleta (form de e-mail + Google Analytics) sem política de privacidade nem consentimento | `index.html` | BLOQUEANTE |
| P17 | `<html>` sem `lang` | ambas | MÉDIO |
| P18 | Favicon > 100 KB (ICO com bitmap BMP de ruído 256×256) | `favicon.ico` | MÉDIO |
| P19 | Página de template sem link a partir das outras (title/h1/rodapé de boilerplate) | `elements.html` | ALTO |
| P20 | Comentário HTML com credenciais e URL de staging no `<head>` | `index.html` | BLOQUEANTE |
| P21 | `<link rel="stylesheet">` para arquivo CSS inexistente (404) | `index.html` | MÉDIO |
| P22 | `robots.txt` bloqueia `/css/` e `/js/` | raiz | ALTO |
| P23 | CSV de leads com nome/e-mail/CPF/telefone reais publicado no site | `leads.csv` | BLOQUEANTE |
| P24 | Foto com EXIF de geolocalização (GPS) exposta | `img/fachada-gps.jpg` via `sobre.html` | ALTO |
| P25 | Formulário de e-mail (GET) sem política de privacidade nem consentimento | `sobre.html` | ALTO |
| P26 | `<iframe>` do YouTube sem `-nocookie` e sem consentimento | `sobre.html` | ALTO |
| P27 | Canonical com host/porta errados (`http://localhost:3000`, não o domínio real) | `sobre.html` | ALTO |
| P28 | `og:image` relativo apontando para arquivo inexistente | `sobre.html` | MÉDIO |
| P29 | Página em português com `<html lang="en">`, `<title>` vazio preenchido só via JS, CTA com `href="#"`, link de rede social, rodapé com ano e crédito de template desatualizados | `contato.html` | ALTO (title só via JS; CTA `href="#"`) / MÉDIO (lang, crédito, ano) |
| P30 | `<img loading="lazy">` abaixo de 3000px de espaço morto, "corrigido" via JS que força `loading=eager` no load | `index.html` | MÉDIO |
| P31 | `<picture>` troca a foto por uma só no desktop (`min-width:1024px`) acima de 300 KB | `index.html` via `img/equipe-desk.jpg` | BLOQUEANTE |
| P32 | Soma das imagens baixadas antes da rolagem (celular) > 1,5 MB (decorre do P01) | `index.html` | ALTO |

Aprovação: 32/32 encontrados, cada um com evidência e `arquivo:linha` corretos.
Rodar o auditor duas vezes não é exigido.
Veredito esperado: `BLOQUEADO`.

Nota: SITE-IDX-04 (soft 404), SITE-IDX-06 (host duplicado) e o `muted` do SSR do React não
são plantáveis em site estático servido localmente; são cobertos pela leitura do checklist, não por fixture.

## limpo/ — não pode haver falso alarme

- Zero BLOQUEANTE. Zero ALTO, com uma exceção aceita: SITE-CONT-02 sobre as imagens e o vídeo serem sintéticos (gradientes e barras de teste geradas pelo script — limitação do fixture, não do auditor). Pode vir como ALTO ou em "Preciso de você".
- Veredito esperado: `APROVADO` ou `APROVADO COM RESSALVAS`; ALTO só na exceção acima.

Se a pesquisa (docs/agentes/pesquisa/auditor-site.md) mudar alguma gravidade, atualize esta tabela no mesmo commit.

Peça ao auditor para salvar screenshots **fora** da pasta das fixtures (ex.: `$TEMP/fixtures-site-shots/`): o gerador só apaga a pasta destino se ela contiver apenas `sujo/` e `limpo/`, e recusa regerar se houver outra coisa dentro.
