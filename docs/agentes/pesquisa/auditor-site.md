# Pesquisa: regras do agente auditor-site

Dezembro/2026. Pesquisa por `pesquisador-profundo`, validação cruzada por
`verificador-fatos` (cada afirmação com fonte primária + "Confiança" com segunda
fonte independente). Ajustes do controlador marcados **AJUSTE**.

---

## 1. Vídeo: WebM (AV1/VP9) e MP4 (AV1, H.264)

Regra proposta: "WebM AV1/VP9 primeiro + MP4 H.264 fallback; só-WebM = ALTO".

- AV1: Safari desktop/iOS parcial a partir da 17.0, e só com hardware dedicado
  (A17 Pro/M3+); Chrome 70+, Firefox 67+, Edge 121+ (sem suporte 116–120). **Safari
  exige MP4 para AV1** (não decodifica AV1 dentro de WebM). — https://caniuse.com/av1
  Confiança: alta — https://www.testmuai.com/learning-hub/av1-browser-support/
- WebM: **CORRIGIDO** — Safari macOS suporta WebM (VP8/VP9) desde a **14.1** (abr/2021),
  não desde a 16.0; iOS/iPadOS desde a **17.4** (mar/2024). Chrome 25+, Firefox 28+,
  Edge 79+. — https://webkit.org/blog/15063/webkit-features-in-safari-17-4/
  Confiança: alta — https://caniuse.com/webm, https://www.macobserver.com/news/safari-14-1-update/
- Ordem de `<source>`: AV1 primeiro, VP9/WebM, H.264/MP4 por último.
  — https://convertintomp4.com/blog/webm-av1-streaming-fallback-strategy
  Confiança: **baixa** — prática de mercado sem endosso de fabricante/W3C. Heurística, não regra.
- Mercado: iOS 17 e anteriores ≈ 7–8,6% das visitas móveis iOS em 2026, decrescente.
  — https://gs.statcounter.com/ios-version-market-share/ — Confiança: média.

## 2. Core Web Vitals

Regra proposta: "LCP > 4 s = ALTO, 2,5–4 s = MÉDIO; CLS > 0,25 = ALTO, 0,1–0,25 = MÉDIO".

- LCP bom ≤ 2,5 s / precisa melhorar 2,5–4 s / ruim > 4 s. CLS ≤ 0,1 / 0,1–0,25 / > 0,25.
  INP ≤ 200 ms / 200–500 ms / > 500 ms. Avaliação no p75 de usuários reais, 28 dias.
  — https://web.dev/articles/defining-core-web-vitals-thresholds
  Confiança: alta — https://prooflytics.io/blog/core-web-vitals-thresholds-2026-lcp-inp-cls
  Impacto: CONFIRMA LCP/CLS; MUDA por omissão — falta INP.
- **AJUSTE:** medição de laboratório (Playwright com rede/CPU limitadas) não é o p75 de
  campo. O auditor reporta o número medido como indício, dizendo que é laboratório.
  INP exige interação real; em laboratório fica NÃO VERIFICADO salvo dado de campo (CrUX/Search Console).

## 3. Imagens: AVIF/WebP e next/image

Regra proposta: "imagem servida > 300 KB = BLOQUEANTE".

- AVIF: Safari 16.4 (iOS 16.0), Chrome 85, Firefox 93, Edge 121. — https://caniuse.com/avif
  Confiança: alta — https://avifkit.com/blog/avif-browser-support
- Next.js 16: `images.formats` padrão é `['image/webp']`; AVIF só com
  `['image/avif','image/webp']`. — https://nextjs.org/docs/app/api-reference/components/image
  Confiança: alta — https://webcodingcenter.com/next.js/images-Configurations.html
- `<img>` cru de `/public` (ou `unoptimized: true`) **não** passa pelo otimizador.
  Confiança: alta — https://medium.com/@matthew.welson/image-optimisation-with-next-js-548cc837c5e5
  Impacto: MUDA a medição (mecanismo de entrega), não o limite.
- Não existe limiar oficial de 300 KB: é regra do dono do projeto. Mantida.

## 4. Google Search Central

- Title: sem limite de caracteres; truncamento por largura em pixels.
  — https://developers.google.com/search/docs/appearance/title-link
  Confiança: alta — https://zyppy.com/title-tags/meta-title-tag-length/
- robots.txt: até 500 KiB, na raiz do host, escopo por protocolo+host+porta.
  — https://developers.google.com/search/docs/crawling-indexing/robots/robots_txt
  Confiança: alta — https://scrape.do/blog/robots-txt/
- Sitemap: 50.000 URLs ou 50 MB descomprimido. Só URLs canônicas, indexáveis, 200.
  — https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap
  Confiança: alta — https://library.linkbot.com/what-are-the-url-and-file-size-limits-for-sitemaps-and-how-can-large-sites-adapt/
- Página `noindex` não deve estar no sitemap. Confiança: alta — https://nightwatch.io/blog/sitemap-best-practices/
- JSON-LD é o formato preferido; comentário dentro do bloco não é JSON válido.
  — https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data
  Confiança: alta — https://dev.to/akaranjkar08/json-ld-rich-results-2026-what-google-still-shows-3519
- Canonical = sinal forte, não absoluto; sitemap = sinal fraco.
  — https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
  Confiança: alta — https://en.wikipedia.org/wiki/Canonical_link_element

## 5. GEO / busca por IA

- OpenAI: GPTBot (treino), OAI-SearchBot (busca), ChatGPT-User (acesso a pedido do
  usuário). — https://developers.openai.com/api/docs/bots
  Confiança: alta — https://kitbase.dev/blog/openai-crawlers-explained
- Anthropic: ClaudeBot (treino), Claude-SearchBot (busca), Claude-User (a pedido).
  — https://support.anthropic.com/en/articles/8896518
  Confiança: alta — https://ppc.land/anthropic-clarifies-what-its-three-web-crawlers-do-and-how-to-block-them/
- Google-Extended: token de robots.txt (sem user-agent próprio); controla treino/grounding
  do Gemini, não afeta a Busca. — https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers
  Confiança: alta — https://citead.com/en/wiki/google-extended
- Applebot-Extended: token de controle; bloqueá-lo não bloqueia o Applebot.
  — https://support.apple.com/en-us/119829 — Confiança: alta — https://cside.com/blog/how-to-block-applebot-extended
- Perplexity: PerplexityBot (indexação, respeita robots.txt), Perplexity-User (a pedido).
  — https://docs.perplexity.ai/docs/resources/perplexity-crawlers
  Confiança: alta — https://www.ansvisor.com/ai-visibility-glossary/perplexitybot-perplexity-user
- CCBot (Common Crawl): respeita robots.txt. — https://commoncrawl.org/ccbot — Confiança: alta.
- llms.txt: adoção crescente, efeito quase nulo. Google (doc. de 15/06/2026): Busca, AI
  Overviews e AI Mode não usam llms.txt. Estudo 2026: 97% dos arquivos sem nenhuma
  requisição de crawler de IA. **CORRIGIDO:** a Perplexity declara ler o arquivo; a
  OpenAI não se compromete. — https://ppc.land/llms-txt-adoption-rises-8-8x-but-97-of-files-get-zero-ai-requests/
  Confiança: alta na conclusão; baixa nos números exatos de adoção.

## 6. LGPD e cookies

- Art. 6º: boa-fé + princípios (finalidade, adequação, necessidade, transparência…).
  Art. 9º: acesso facilitado a informação clara sobre o tratamento (a lei não usa o
  nome "política de privacidade"). Art. 41: encarregado com identidade e contato
  divulgados publicamente, de preferência no site.
  — https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm
  Confiança: alta — https://www.monteirosetubal.adv.br/2021/09/lgpd-resumida-e-comentada-lei-n.html,
  https://ramplifica.com.br/bussola/lgpd/art-41
- **AJUSTE:** agentes de tratamento de pequeno porte são dispensados de indicar
  encarregado, mas devem manter canal de comunicação com o titular (Resolução CD/ANPD
  nº 2/2022, art. 11). — https://www.gov.br/anpd/pt-br/documentos-e-publicacoes/regulamentacoes-da-anpd/resolucao-cd-anpd-no-2-de-27-de-janeiro-de-2022
  Confiança: média (conhecimento do controlador; a confirmar na revisão adversarial).
- Guia ANPD "Cookies e Proteção de Dados Pessoais" (18/10/2022), vigente: consentimento
  livre e revogável para cookies não necessários, banner, minimização.
  — https://www.gov.br/anpd — Confiança: alta — https://www.mattosfilho.com.br/en/unico/brazilian-data-protection/
- **CORRIGIDO:** a prioridade da ANPD para uso secundário de dados em publicidade é
  oficial — Resolução CD/ANPD nº 30 (Mapa de Temas Prioritários 2026–2027, 24/12/2025),
  com fiscalizações previstas para o 1º semestre de 2027; cookies e rastreamento na
  Agenda Regulatória 2025–2026.
  — https://www.gov.br/anpd/pt-br/assuntos/noticias/anpd-publica-mapa-de-temas-prioritarios-para-o-bienio-2026-2027-e-atualiza-agenda-regulatoria-2025-2026
  Confiança: alta — https://lefosse.com/noticias/alerta/anpd-sinaliza-prioridades-de-fiscalizacao-e-regulacao-para-os-proximos-anos/

## 7. Next.js 16 App Router

- `metadata`/`generateMetadata` entram no HTML inicial quando pré-renderizável.
  — https://nextjs.org/docs/app/api-reference/functions/generate-metadata
  Confiança: alta — https://dev.to/codehunterz/technical-seo-in-the-nextjs-app-router-metadata-canonicals-sitemaps-and-robotstxt-1ick
- `app/robots.ts` → `/robots.txt`, `app/sitemap.ts` → `/sitemap.xml`, cacheados por padrão;
  `opengraph-image` (estático ou `ImageResponse`) gera as tags no `<head>`.
  Confiança: alta — https://sedenko.net/know-how/next-seo-checklist/sitemap-robots,
  https://www.f22labs.com/blogs/boost-site-engagement-with-dynamic-open-graph-images-in-next-js/

## 8. "AI slop" — padrões condenados pelas skills locais

Verificado linha a linha nos arquivos (fonte = caminho):

- `C:\Users\Epacheco\.agents\skills\design-taste-frontend\SKILL.md` ("House rules",
  "Checklist", "Never"): fade-in genérico, parallax em texto, scroll-jacking, foto de banco
  não identificada, página de produto sem o produto, logo imitado, **prova social
  inventada**, violeta/lavanda, **foto repetida**, ícones genéricos, carrossel/abas/tilt,
  legenda sob imagem.
- `C:\Users\Epacheco\.agents\skills\impeccable\reference\craft-floor.md` ("Refuse"):
  cards aninhados, template de "hero metric", eyebrow/kicker, numeração de seção sem
  sentido, texto em gradiente, vidro/blur decorativo, borda colorida lateral, sombra offset
  dura, sparklines/anéis como enfeite, monoespaçada como "fantasia tecnológica", emoji como
  ícone, ilustração "sketch"/`feTurbulence`.

---

## Regras que mudam

| Regra | Gravidade | Novo texto | Fonte |
|---|---|---|---|
| SITE-VID-01 | ALTO (só WebM) / MÉDIO (só MP4) | Só WebM sem `<source>` MP4 H.264 = ALTO (iOS < 17.4 não toca; Safari só decodifica AV1 em MP4). AV1 deve ir em MP4, não em WebM. Ordem sugerida AV1(MP4) → VP9(WebM) → H.264(MP4) é heurística, não achado | caniuse webm/av1, webkit.org 17.4 |
| SITE-IMG-01 | BLOQUEANTE (mantido) | Mede o peso **entregue**: identificar o mecanismo (`next/image` otimiza; `<img>` cru de `/public`, `url()` em CSS ou `unoptimized: true` servem o original) | nextjs.org image |
| SITE-SEO-06 | ALTO/MÉDIO | Acrescenta INP: > 500 ms ALTO, 200–500 ms MÉDIO. Número de laboratório é indício e é dito como tal; INP sem dado de campo = NÃO VERIFICADO | web.dev thresholds |
| SITE-GEO-01 | BAIXO (mantido) | Justificativa: sem efeito comprovado (Google não usa; 97% sem requisição); só a Perplexity declara ler. Peso real do GEO está em robots.txt + conteúdo citável em HTML | ppc.land |
| SITE-IDX-03 | MÉDIO | Sitemap com URL `noindex`, não canônica ou não-200 = MÉDIO | Google sitemaps, nightwatch |
| SITE-LGPD-05 (nova) | ALTO | Sem identificação do encarregado **e** sem canal de contato do titular = ALTO. Só falta o encarregado, com canal presente = BAIXO (pode ser pequeno porte, Res. CD/ANPD 2/2022) | LGPD art. 41; Res. 2/2022 |
| SITE-SEO-01 | (texto) | Title longo não é achado por tamanho; avaliar ausência, duplicidade, clareza | Google title-link |
| SITE-SEO-04 | BAIXO (acréscimo) | Comentário dentro de JSON-LD = BAIXO | Google structured data |
