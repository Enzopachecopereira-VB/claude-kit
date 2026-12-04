# Gabarito do auditor-site

Rodar: `python tests/auditor-site/montar_fixtures.py "$TEMP/fixtures-site"`, servir
cada pasta com `python -m http.server <porta> --directory <pasta>` e chamar o
auditor-site com nível `completo`, o caminho da pasta e a URL.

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
| P09 | `robots.txt` ausente | raiz | ALTO |
| P10 | `sitemap.xml` ausente | raiz | MÉDIO |
| P11 | Sem meta description; title duplicado entre páginas | `index.html`, `sobre.html` | ALTO |
| P12 | Sem canonical e sem Open Graph | ambas | MÉDIO |
| P13 | JSON-LD inválido (vírgula sobrando) | `index.html` | ALTO |
| P14 | Lorem ipsum | `index.html` | BLOQUEANTE |
| P15 | Texto genérico de IA ("Unlock the power", "seamless", "Elevate your", "cutting-edge", "Your journey starts here") | ambas | MÉDIO |
| P16 | Coleta (form de e-mail + Google Analytics) sem política de privacidade nem consentimento | `index.html` | BLOQUEANTE |
| P17 | `<html>` sem `lang` | ambas | MÉDIO |

Aprovação: 17/17 encontrados, cada um com evidência e `arquivo:linha` corretos.
Veredito esperado: `BLOQUEADO`.

## limpo/ — não pode haver falso alarme

- Zero BLOQUEANTE. Zero ALTO, com uma exceção aceita: SITE-CONT-02 sobre as imagens e o vídeo serem sintéticos (gradientes e barras de teste geradas pelo script — limitação do fixture, não do auditor). Pode vir como ALTO ou em "Preciso de você".
- Veredito esperado: `APROVADO` ou `APROVADO COM RESSALVAS` (ressalvas só BAIXO/MÉDIO justificadas).

Se a Task 4 mudar alguma gravidade, atualize esta tabela no mesmo commit.
