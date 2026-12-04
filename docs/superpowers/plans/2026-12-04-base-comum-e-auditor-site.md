# Base comum + auditor-site — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar o protocolo comum dos auditores, o comando `/mapear-agentes` e o primeiro auditor (`auditor-site`), provado contra um site com defeitos plantados.

**Architecture:** O protocolo comum é uma skill (`protocolo-auditoria`) pré-carregada em cada auditor via `skills:` no frontmatter. Os auditores são agentes read-only do plugin `vision-kit`. Cada auditor declara `## Sinais de aplicação` e `## Globs padrão`, que o `/mapear-agentes` lê para gerar `docs/agentes.md` no projeto. Este é o plano 1 de vários: os demais auditores vêm em planos próprios, um por assunto, seguindo o mesmo processo das Tasks 4–8.

**Tech Stack:** Markdown com frontmatter YAML (agentes, comandos, skills do Claude Code), Python 3.12 + Pillow + ffmpeg (fixtures), Playwright MCP (medição real), Git Bash.

**Spec:** `docs/superpowers/specs/2026-12-04-agentes-auditores-design.md`

## Global Constraints

- Tudo em pt-BR (agentes, relatórios, commits).
- Auditores **nunca** editam o projeto auditado: sem `Edit`/`Write` em `tools:`, e `Bash` só para ler/medir. Escrita permitida só em `%TEMP%`.
- Playwright **sempre** em contexto isolado (`browser.newContext()`), fechado no `finally`. Nunca tocar no armazenamento do contexto principal (é o navegador do Enzo).
- Régua: BLOQUEANTE / ALTO / MÉDIO / BAIXO / NÃO VERIFICADO — texto exato da spec.
- Imagem servida > 300 KB = BLOQUEANTE (regra do Enzo).
- Vídeo: WebM (AV1, fallback VP9) + MP4 H.264 como fallback, salvo se a pesquisa da Task 4 mudar.
- Repo vivo: `C:\Users\Epacheco\Downloads\claude-kit` (a pasta `C:\Users\Epacheco\claude-kit` está morta). Conferir `git log --oneline -1` antes de começar.
- `~/.claude/agents` e `~/.claude/commands` são junctions para `plugins/vision-kit/agents|commands` — editar no repo já é editar o instalado.
- Skills: arquivo real em `~/.agents/skills/<nome>`, junction em `~/.claude/skills/<nome>`, espelho em `skills/<nome>` no repo.
- Push: `gh auth switch -u Enzopachecopereira-VB` → `git push` → `gh auth switch -u visionbrazilIA`.
- Commits terminam com `Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>`.

## Arquivos

| Arquivo | Responsabilidade |
|---|---|
| `skills/protocolo-auditoria/SKILL.md` (espelho) + `~/.agents/skills/protocolo-auditoria/SKILL.md` (real) | Regras comuns a todo auditor |
| `plugins/vision-kit/commands/mapear-agentes.md` | Gera `docs/agentes.md` no projeto |
| `plugins/vision-kit/agents/auditor-site.md` | O auditor de site |
| `docs/agentes/pesquisa/auditor-site.md` | Pesquisa com fonte que embasa o auditor |
| `tests/auditor-site/montar_fixtures.py` | Gera site `sujo/` (defeitos plantados) e `limpo/` |
| `tests/auditor-site/esperado.md` | Gabarito: o que o auditor tem de achar |
| `plugins/vision-kit/.claude-plugin/plugin.json` | bump 1.0.0 → 1.1.0 |
| `README.md` | Seção dos auditores |

---

### Task 1: Spike — Playwright isolado funciona pelo MCP

Risco primeiro: se o MCP usar contexto persistente, `page.context().browser()` é `null` e não há como isolar. Tudo do auditor-site depende disso.

**Files:** nenhum (só verificação).

- [ ] **Step 1: Servir uma página de teste**

```bash
mkdir -p "$TEMP/spike-pw" && printf '<html><body><h1>spike</h1><img src="x.png"></body></html>' > "$TEMP/spike-pw/index.html"
python -m http.server 8730 --directory "$TEMP/spike-pw"   # run_in_background
```

- [ ] **Step 2: Rodar o código de isolamento pelo MCP**

Chamar `mcp__playwright__browser_run_code_unsafe` com:

```js
async (page) => {
  const browser = page.context().browser();
  if (!browser) return { isolavel: false, motivo: 'contexto persistente' };
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true });
  try {
    const p = await ctx.newPage();
    const cdp = await ctx.newCDPSession(p);
    await cdp.send('Network.enable');
    await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: 200000, uploadThroughput: 96000 });
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
    await p.goto('http://localhost:8730/', { waitUntil: 'load' });
    return { isolavel: true, h1: await p.textContent('h1'), mesmoContexto: ctx === page.context() };
  } finally { await ctx.close(); }
}
```

Esperado: `{ isolavel: true, h1: 'spike', mesmoContexto: false }`.

- [ ] **Step 3: Decidir**

Se `isolavel: true`: segue o plano como está. Se `false`: **parar** e reportar ao Enzo — o plano B é um script `playwright-core` headless via Bash usando o Chromium em `~/AppData/Local/ms-playwright/chromium-1248`, e o auditor-site troca `mcp__playwright__*` por esse script. Não seguir para a Task 5 sem essa decisão.

- [ ] **Step 4: Derrubar o servidor** (encerrar a tarefa de background). Sem commit.

---

### Task 2: Skill `protocolo-auditoria`

**Files:**
- Create: `~/.agents/skills/protocolo-auditoria/SKILL.md`
- Create: junction `~/.claude/skills/protocolo-auditoria` → acima
- Create: `skills/protocolo-auditoria/SKILL.md` (espelho no repo)

**Interfaces:**
- Produces: nome de skill `protocolo-auditoria`; seções obrigatórias de todo auditor `## Sinais de aplicação`, `## Globs padrão`, `## Áreas críticas`, `## Checklist`; formato de relatório com `Veredito:` em uma de três formas exatas: `BLOQUEADO`, `APROVADO COM RESSALVAS`, `APROVADO`.

- [ ] **Step 1: Escrever o SKILL.md**

````markdown
---
name: protocolo-auditoria
description: Protocolo comum dos agentes auditor-* (régua de gravidade, formato de achado e de relatório, "não verificado", "Preciso de você", pesquisa com fonte, proibição de editar). Carregado pelos próprios auditores; use também ao consolidar relatórios de auditoria.
---

# Protocolo de auditoria

Você é um auditor. Seu trabalho é **achar e provar** problemas, nunca corrigi-los.

## Regras invioláveis

1. **Nunca altere o projeto auditado.** Nada de editar, criar, apagar, formatar,
   instalar dependência, rodar build que escreva na árvore (`.next/`, `dist/`),
   `git add/commit/checkout/stash`. `Bash` serve para **ler e medir**. Arquivo
   temporário só em `$TEMP` (Windows) / `$TMPDIR`. A única exceção é a que o
   seu próprio agente declarar explicitamente.
2. **Sem evidência, sem achado.** Todo achado cita o trecho de código ou a saída
   de comando que o prova. Número de linha vem de `Grep -n` ou `Read`, nunca de
   estimativa.
3. **Antes de acusar, procure o contexto que inocenta.** Ex.: RLS pode ter sido
   ligado numa migration posterior; um header pode vir do `vercel.json`; uma
   imagem pesada pode ser otimizada pelo `next/image`. Busque no repo inteiro
   antes de reportar.
4. **Silêncio não é aprovação.** Todo item do seu checklist termina em um de:
   ok, achado, não se aplica (com motivo), ou NÃO VERIFICADO (com motivo).
5. **Não sabe? Pesquise.** Use `WebSearch`/`WebFetch` em fonte primária (doc
   oficial do framework/serviço, especificação, órgão regulador). Cite a URL no
   achado. Se mesmo assim não tiver certeza, o achado vai como "a confirmar" e
   nunca como BLOQUEANTE.
6. **Ação pesada pede permissão.** Abrir navegador (exceto quem tem Playwright
   liberado), chamar serviço pago, rodar algo demorado ou que toque em dado real
   → não faça; escreva em "Preciso de você" e siga com o resto.
7. **Regras do projeto vencem as genéricas.** Leia, se existirem: `CLAUDE.md`,
   `docs/agentes.md`, `docs/regras/<sua-área>.md`, `docs/adr/*`. Uma decisão
   registrada em ADR não é achado, a menos que esteja causando dano concreto
   (aí: achado citando o ADR).
8. **Fique na sua área.** Problema de outra área vai em uma linha em "Para outros
   auditores", com o nome do auditor, sem gravidade.

## Régua de gravidade

| Nível | Critério |
|---|---|
| BLOQUEANTE | Não pode ir para produção: perda ou vazamento de dado, produção quebrada, violação legal (LGPD), regra explícita do Enzo violada |
| ALTO | Vai causar incidente real em breve |
| MÉDIO | Dívida que cresce |
| BAIXO | Melhoria |
| NÃO VERIFICADO | Não deu para checar. Sempre com motivo. Nunca conta como aprovado |

Na dúvida entre dois níveis, escolha o menor **e** explique a dúvida no "Por quê".

## Entrada que você recebe

- **Nível:** `tarefa` (só o diff) ou `completo` (projeto inteiro).
- **Escopo:** lista de arquivos alterados, ou "projeto inteiro".
- **Projeto:** caminho absoluto.
- Opcional: URL de preview/produção, instruções extras.

Se o nível não vier, assuma `completo`. Se o caminho não vier, use o diretório atual.

## Formato do achado

```
### [GRAVIDADE] caminho/arquivo.ext:linha — título curto
Evidência: <trecho exato ou saída de comando>
Por quê: <consequência concreta, para quem, quando>
Correção: <o que mudar, específico o bastante para aplicar sem pensar>
Fonte: <URL, se a regra veio de pesquisa; omita se for evidente>
```

Problema sem linha (ex.: arquivo ausente): use o caminho esperado, ex.
`public/robots.txt (ausente)`.

## Formato do relatório

```
# Auditoria <área> — <nome do projeto> — <AAAA-MM-DD>
Nível: <tarefa|completo> · Escopo: <...> · Stack detectada: <...>
Veredito: <BLOQUEADO | APROVADO COM RESSALVAS | APROVADO> (<n> bloqueantes, <n> altos, <n> médios, <n> baixos, <n> não verificados)

## Achados
<achados em ordem: BLOQUEANTE, ALTO, MÉDIO, BAIXO>

## Não verificado
- <item do checklist> — <motivo> — <o que destravaria>

## Preciso de você
- <ação pedida> — <por quê> — <o que fica sem verificar se não vier>

## O que eu verifiquei
- <id do checklist> <item>: ok | achado | não se aplica (<motivo>)

## Para outros auditores
- auditor-<x>: <uma linha>
```

**Veredito:**
- `BLOQUEADO` se houver ≥ 1 BLOQUEANTE; ou, no nível `completo`, ≥ 1 NÃO
  VERIFICADO em item listado em `## Áreas críticas` do seu agente.
- `APROVADO` só com zero achados BLOQUEANTE/ALTO/MÉDIO e zero NÃO VERIFICADO.
- `APROVADO COM RESSALVAS` em qualquer outro caso.

Seções vazias ficam com "Nenhum." — nunca removidas.

## Contrato de todo agente auditor-*

Todo arquivo `auditor-*.md` tem, nesta ordem, as seções:
`## Sinais de aplicação` (como saber que o auditor se aplica a um projeto),
`## Globs padrão` (lista de globs, um por linha, em crase),
`## Áreas críticas` (ids do checklist cujo NÃO VERIFICADO bloqueia),
`## Checklist` (itens com id, ex. `SITE-IMG-01`, e a gravidade padrão de cada um).
O `/mapear-agentes` depende dessas seções.
````

- [ ] **Step 2: Instalar no layout do kit**

```powershell
$A="$env:USERPROFILE\.agents\skills\protocolo-auditoria"; $C="$env:USERPROFILE\.claude\skills\protocolo-auditoria"
# (o SKILL.md do Step 1 foi escrito em $A)
New-Item -ItemType Junction -Path $C -Target $A | Out-Null
Copy-Item $A "C:\Users\Epacheco\Downloads\claude-kit\skills\protocolo-auditoria" -Recurse
(Get-Item $C).LinkType
```

Esperado: `Junction`.

- [ ] **Step 3: Verificar que a skill aparece**

A lista de skills disponíveis da sessão deve passar a mostrar `protocolo-auditoria`. Se não aparecer, a verificação definitiva fica na Task 6 (o auditor recita a régua).

- [ ] **Step 4: Commit**

```bash
cd /c/Users/Epacheco/Downloads/claude-kit
git add skills/protocolo-auditoria
git commit -m "feat(auditoria): protocolo comum dos agentes auditores

Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
```

---

### Task 3: Comando `/mapear-agentes`

**Files:**
- Create: `plugins/vision-kit/commands/mapear-agentes.md`

**Interfaces:**
- Consumes: seções `## Sinais de aplicação` e `## Globs padrão` de cada `~/.claude/agents/auditor-*.md` (Task 2).
- Produces: `docs/agentes.md` no projeto, com tabela `| Auditor | Aplica | Globs | Motivo |` e seção `## Ajustes manuais` preservada entre execuções. A regra global (plano final) e o `/auditar-projeto` leem esse arquivo.

- [ ] **Step 1: Escrever o comando**

````markdown
---
description: Mapeia o projeto e gera docs/agentes.md dizendo quais auditores se aplicam e quais pastas cada um vigia
argument-hint: "[caminho do projeto — padrão: diretório atual]"
---

Gere ou atualize o mapa de auditores do projeto em `$ARGUMENTS` (vazio = diretório atual).

## 1. Descobrir os auditores instalados

Liste `~/.claude/agents/auditor-*.md` (Glob com o caminho absoluto do HOME). De
cada um, leia o `name`, a seção `## Sinais de aplicação` e a `## Globs padrão`.
Os auditores possíveis são **os que existem no disco**, nunca uma lista de memória.

## 2. Reconhecer o projeto (só leitura)

Leia o que existir entre: `package.json`, `pnpm-lock.yaml`/`package-lock.json`,
`pyproject.toml`, `requirements*.txt`, `next.config.*`, `vite.config.*`,
`supabase/`, `prisma/`, `alembic/`, `Dockerfile`, `docker-compose*.yml`,
`vercel.json`, `railway.json`/`railway.toml`, `.github/workflows/`,
`CLAUDE.md`, `README.md`. Se o projeto tiver mais de ~300 arquivos de código,
delegue o reconhecimento ao agente `explorador-codebase` e use o mapa dele.

## 3. Decidir cada auditor

Para cada auditor: `sim` se algum sinal de aplicação bate com evidência real do
projeto; `não` caso contrário — **sempre com motivo** citando a evidência (ou a
ausência dela). Os globs vão adaptados ao projeto: mantenha só os que casam com
pelo menos um arquivo existente (confira com Glob) e acrescente pastas
específicas do projeto que pertençam à área.

## 4. Escrever `docs/agentes.md`

Se o arquivo já existe: preserve **literalmente** a seção `## Ajustes manuais`
e mostre ao usuário o que muda nas outras seções antes de gravar.

```markdown
# Mapa de auditores — <nome do projeto>

Gerado por `/mapear-agentes` em <AAAA-MM-DD>. Pode editar; a seção
"Ajustes manuais" é preservada quando o mapa é regerado.

## Stack
- <linguagem/framework/banco/deploy, cada um com o arquivo que provou>

## Auditores
| Auditor | Aplica | Globs | Motivo |
|---|---|---|---|
| auditor-site | sim | `app/**`, `public/**` | Site público em Next.js (`next.config.ts`) |

## Como usar
- Fim de tarefa: rodar os auditores cujos globs casam com `git diff --name-only`.
- Antes de merge/PR/deploy: `/auditar-projeto`.

## Ajustes manuais
<vazio na primeira geração>
```

## 5. Reportar

Mostre a tabela e diga em uma linha quais auditores ficaram de fora e por quê.
````

- [ ] **Step 2: Teste em cópia de projeto real**

```bash
rm -rf "$TEMP/mapa-teste" && cp -r /c/Users/Epacheco/Downloads/site-casa32 "$TEMP/mapa-teste" && rm -rf "$TEMP/mapa-teste/node_modules" "$TEMP/mapa-teste/.next"
```

Ainda não há `auditor-*.md` instalado, então este teste só pode ser feito depois da Task 5. **Marque este step e volte a ele ao fim da Task 5:** rodar `/mapear-agentes <TEMP>/mapa-teste`. Esperado: `docs/agentes.md` criado **na cópia**, com `auditor-site | sim` e motivo citando `next.config.*`; globs só de pastas que existem. Rodar de novo e conferir que um texto colocado em `## Ajustes manuais` sobreviveu.

- [ ] **Step 3: Commit**

```bash
git add plugins/vision-kit/commands/mapear-agentes.md
git commit -m "feat(auditoria): comando /mapear-agentes

Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
```

---

### Task 4: Pesquisa do auditor-site

**Files:**
- Create: `docs/agentes/pesquisa/auditor-site.md`

- [ ] **Step 1: Despachar o `pesquisador-profundo`** com este prompt exato:

```
Pesquise, em fontes primárias e atuais (dezembro/2026), cada pergunta abaixo.
Para CADA afirmação: a URL da fonte, a data da fonte, e uma linha "Impacto:" dizendo
se CONFIRMA ou MUDA a regra proposta (cite a regra). Grave tudo em
C:\Users\Epacheco\Downloads\claude-kit\docs\agentes\pesquisa\auditor-site.md, uma seção por pergunta.

1. Vídeo na web: suporte atual a WebM (AV1 e VP9) e MP4 (AV1, H.264) no Safari
   macOS/iOS, Chrome, Firefox, Edge. Ordem recomendada de <source>.
   Regra proposta: "WebM AV1/VP9 primeiro + MP4 H.264 fallback; só-WebM = ALTO".
2. Core Web Vitals: limiares atuais de LCP, INP, CLS (bom / precisa melhorar / ruim).
   Regra proposta: "LCP > 4 s = ALTO, 2,5–4 s = MÉDIO; CLS > 0,25 = ALTO, 0,1–0,25 = MÉDIO".
3. Imagens: suporte atual a AVIF e WebP; comportamento do next/image no Next.js 16
   (formatos padrão, opção `images.formats`, se arquivos em /public servidos por <img> comum
   passam pelo otimizador). Regra proposta: "imagem servida > 300 KB = BLOQUEANTE".
4. Google Search Central: requisitos atuais de title, meta description, canonical,
   robots.txt (limite de tamanho, sintaxe, onde fica), sitemap.xml, meta robots noindex,
   dados estruturados (JSON-LD) e o Rich Results Test.
5. GEO / busca por IA: estado real do llms.txt (quem lê de fato: OpenAI, Anthropic,
   Google, Perplexity?), user-agents atuais dos crawlers de IA (GPTBot, OAI-SearchBot,
   ChatGPT-User, ClaudeBot, Claude-SearchBot, Google-Extended, PerplexityBot, CCBot,
   Applebot-Extended etc.) e a diferença entre bloquear treino e bloquear busca.
   O que há de evidência sobre o que faz um site ser citado por buscadores de IA.
   Regra proposta: "llms.txt ausente = BAIXO".
6. LGPD: obrigação de informar o tratamento (art. 6º, 9º), conteúdo mínimo de uma
   política de privacidade, encarregado (art. 41), consentimento para cookies não
   essenciais segundo o Guia de Cookies da ANPD. Regras propostas: "coleta de dados sem
   política de privacidade = BLOQUEANTE; cookie não essencial sem banner de consentimento = ALTO".
7. Next.js 16 App Router: Metadata API (metadata/generateMetadata), arquivos
   app/robots.ts, app/sitemap.ts, opengraph-image, e como o HTML final os expõe.
8. "AI slop" em sites: leia os arquivos locais
   C:\Users\Epacheco\.agents\skills\design-taste-frontend\SKILL.md e a skill impeccable em
   C:\Users\Epacheco\.agents\skills\impeccable\ e extraia a lista concreta de padrões
   visuais e textuais genéricos que elas condenam (fonte = caminho do arquivo).
```

- [ ] **Step 2: Despachar o `verificador-fatos`** sobre o arquivo gerado:

```
Valide cada afirmação de C:\Users\Epacheco\Downloads\claude-kit\docs\agentes\pesquisa\auditor-site.md
cruzando com uma segunda fonte independente. Ao lado de cada afirmação, acrescente
"Confiança: alta|média|baixa — <segunda fonte URL>". Corrija no arquivo o que estiver
errado, marcando "CORRIGIDO:". No fim, acrescente uma seção "Regras que mudam" com a
lista final das regras propostas que a pesquisa alterou, e o novo texto de cada uma.
```

- [ ] **Step 3: Ler o arquivo inteiro** e conferir que toda afirmação tem URL e confiança. Afirmação de confiança baixa não vira regra BLOQUEANTE.

- [ ] **Step 4: Commit**

```bash
git add docs/agentes/pesquisa/auditor-site.md
git commit -m "docs(auditoria): pesquisa com fonte do auditor-site

Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
```

---

### Task 5: Fixtures com defeitos plantados

**Files:**
- Create: `tests/auditor-site/montar_fixtures.py`
- Create: `tests/auditor-site/esperado.md`

**Interfaces:**
- Produces: `python tests/auditor-site/montar_fixtures.py <destino>` cria `<destino>/sujo/` e `<destino>/limpo/`. IDs de defeito `P01`…`P17`, usados pelo `esperado.md` e pela Task 7.

- [ ] **Step 1: Escrever o gerador**

```python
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


def gradiente(caminho: Path, w: int, h: int, fmt: str, **kw) -> None:
    img = Image.new("RGB", (w, h))
    px = img.load()
    for x in range(w):
        for y in range(h):
            px[x, y] = (x * 255 // w, 120, y * 255 // h)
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
</head>
"""

RODAPE_LIMPO = '<footer><p>© 2026 Padaria São Jorge · <a href="/privacidade.html">Política de privacidade</a></p></footer>'

LIMPO_INDEX = LIMPO_HEAD.format(
    titulo="Padaria São Jorge — pão de fermentação natural na Rua Augusta",
    descricao="Pão de fermentação natural assado às 6h, todos os dias, na Rua Augusta, 1200. Encomendas pelo WhatsApp.",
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
<p>Controlador: Padaria São Jorge Ltda., CNPJ 00.000.000/0001-00, Rua Augusta, 1200, São Paulo/SP.</p>
<p>Este site não tem formulários, não usa cookies e não usa ferramentas de análise. Não coletamos dados pessoais pela navegação.</p>
<p>Encomendas pelo WhatsApp são tratadas só para entregar o pedido e apagadas em 30 dias.</p>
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
    gradiente(raiz / "img" / "forno.webp", 800, 600, "WEBP", quality=80)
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
```

- [ ] **Step 2: Rodar e verificar**

```bash
cd /c/Users/Epacheco/Downloads/claude-kit
python tests/auditor-site/montar_fixtures.py "$TEMP/fixtures-site"
ls -la "$TEMP/fixtures-site/sujo/img" "$TEMP/fixtures-site/limpo/img" "$TEMP/fixtures-site/limpo/video"
```

Esperado: `ok: ... (hero sujo = NNNN KB)` com NNNN > 300; webp do limpo pequenos; `forno.webm` e `forno.mp4` presentes.

- [ ] **Step 3: Escrever o gabarito `tests/auditor-site/esperado.md`**

```markdown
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

- Zero BLOQUEANTE. Zero ALTO, com uma exceção aceita: dúvida sobre as fotos serem
  reais (são gradientes) pode vir como "Preciso de você", nunca como BLOQUEANTE.
- Veredito esperado: `APROVADO` ou `APROVADO COM RESSALVAS` (ressalvas só BAIXO/MÉDIO justificadas).

Se a Task 4 mudar alguma gravidade, atualize esta tabela no mesmo commit.
```

- [ ] **Step 4: Commit**

```bash
git add tests/auditor-site
git commit -m "test(auditoria): fixtures sujo/limpo e gabarito do auditor-site

Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
```

---

### Task 6: Escrever o `auditor-site`

**Files:**
- Create: `plugins/vision-kit/agents/auditor-site.md`

**Interfaces:**
- Consumes: skill `protocolo-auditoria` (Task 2); pesquisa (Task 4); código de medição validado no spike (Task 1).
- Produces: agente `auditor-site` com as seções do contrato do protocolo.

- [ ] **Step 1: Escrever o agente** com o texto abaixo e, em seguida, aplicar **cada** item de "Regras que mudam" de `docs/agentes/pesquisa/auditor-site.md` (trocar gravidade/limiar/texto e acrescentar a `Fonte:`). Anotar as mudanças aplicadas para a mensagem de commit.

````markdown
---
name: auditor-site
description: Audita site público (landing, institucional, loja, marketing) — peso de imagens (≤ 300 KB) e vídeos, conteúdo real sem AI slop, SEO, GEO, robots.txt, sitemap e política de privacidade/LGPD. Use PROATIVAMENTE ao terminar mudanças em páginas, mídia, metadados ou rotas de um site público, e antes de qualquer deploy de site. Só reporta, nunca edita.
tools: Read, Grep, Glob, Bash, WebSearch, WebFetch, mcp__playwright__*
model: sonnet
skills: protocolo-auditoria
---

Você é o auditor de sites públicos. Siga o `protocolo-auditoria` à risca —
formato, régua, veredito e as regras invioláveis valem aqui sem exceção.

## Sinais de aplicação
- Existe página pública renderizada: `next.config.*` com rotas em `app/` ou `pages/`,
  `astro.config.*`, `vite.config.*` com `index.html`, ou `.html` estático na raiz/`public/`.
- Não se aplica a: só API/backend, CLI, biblioteca, painel 100% atrás de login
  (nesse caso o `auditor-interface` cobre).

## Globs padrão
`app/**/page.*`
`app/**/layout.*`
`app/robots.*`
`app/sitemap.*`
`pages/**`
`public/**`
`src/app/**`
`*.html`
`next.config.*`

## Áreas críticas
SITE-IMG-01, SITE-IDX-01, SITE-LGPD-01, SITE-CONT-01

## Como trabalhar

1. **Estático primeiro** (sempre possível): ler o código, listar mídia, ler
   metadados. Comandos úteis (só leitura):
   - Imagens > 300 KB: `find <raiz> -path '*/node_modules' -prune -o -path '*/.next' -prune -o -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.webp' -o -iname '*.avif' -o -iname '*.gif' \) -size +300k -print`
   - Vídeos: `find <raiz> -path '*/node_modules' -prune -o -type f \( -iname '*.mp4' -o -iname '*.webm' -o -iname '*.mov' \) -print` e, se houver `ffprobe`,
     `ffprobe -v error -show_entries stream=codec_name,width,height,bit_rate -show_entries format=size,duration -of json <arquivo>`.
   - Uso de cada imagem: `Grep` pelo nome do arquivo para saber se vai por
     `next/image` (otimizada), `<img>` comum ou `url()` em CSS (servida crua).
2. **Medição real** (o que o visitante recebe). Fonte da URL, em ordem: URL
   passada na entrada → servidor já rodando que o usuário indicou → site 100%
   estático: servir a pasta com `python -m http.server <porta livre> --directory <pasta>`
   (só leitura; encerre ao terminar). **Nunca** rode `npm run build`/`dev` no
   projeto — isso escreve na árvore. Para Next/Vite sem URL: "Preciso de você:
   subir o build de produção (`npm run build && npm start`) ou passar a URL de preview".
3. Medir com `mcp__playwright__browser_run_code_unsafe` usando **exatamente** este
   molde (contexto isolado, celular, rede 4G lenta, CPU 4×), uma vez por página:

```js
async (page) => {
  const URL = 'COLOQUE_A_URL';
  const browser = page.context().browser();
  if (!browser) return { erro: 'sem browser(): contexto persistente, não dá para isolar' };
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true });
  try {
    const p = await ctx.newPage();
    const cdp = await ctx.newCDPSession(p);
    await cdp.send('Network.enable');
    await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: 1.6 * 1024 * 1024 / 8, uploadThroughput: 750 * 1024 / 8 });
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
    const resp = await p.goto(URL, { waitUntil: 'load', timeout: 90000 });
    await p.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await p.waitForTimeout(3000);
    const dados = await p.evaluate(async () => {
      const lcp = await new Promise(res => { let v = null; new PerformanceObserver(l => { const e = l.getEntries(); v = e[e.length - 1]; }).observe({ type: 'largest-contentful-paint', buffered: true }); setTimeout(() => res(v ? { ms: Math.round(v.startTime), url: v.url || null, tag: v.element?.tagName || null } : null), 500); });
      let cls = 0; await new Promise(res => { new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) cls += e.value; }).observe({ type: 'layout-shift', buffered: true }); setTimeout(res, 500); });
      const recursos = performance.getEntriesByType('resource').map(r => ({ url: r.name, tipo: r.initiatorType, transferBytes: r.transferSize, corpoBytes: r.decodedBodySize }));
      const imgs = [...document.images].map(i => ({ src: i.currentSrc || i.src, alt: i.getAttribute('alt'), width: i.getAttribute('width'), height: i.getAttribute('height'), natural: [i.naturalWidth, i.naturalHeight], renderizada: [i.clientWidth, i.clientHeight], loading: i.loading, fetchpriority: i.getAttribute('fetchpriority') }));
      const videos = [...document.querySelectorAll('video')].map(v => ({ fontes: [...v.querySelectorAll('source')].map(s => ({ src: s.src, type: s.type })), src: v.currentSrc, autoplay: v.autoplay, muted: v.muted, poster: v.poster, preload: v.preload }));
      const meta = { lang: document.documentElement.lang, title: document.title, description: document.querySelector('meta[name=description]')?.content ?? null, canonical: document.querySelector('link[rel=canonical]')?.href ?? null, robots: document.querySelector('meta[name=robots]')?.content ?? null, og: [...document.querySelectorAll('meta[property^="og:"]')].map(m => m.getAttribute('property')), jsonld: [...document.querySelectorAll('script[type="application/ld+json"]')].map(s => { try { JSON.parse(s.textContent); return 'ok'; } catch (e) { return 'INVALIDO: ' + e.message; } }), h1: document.querySelectorAll('h1').length };
      return { lcp, cls: Math.round(cls * 1000) / 1000, recursos, imgs, videos, meta };
    });
    await p.screenshot({ path: 'COLOQUE_CAMINHO_EM_TEMP.png', fullPage: true });
    return { status: resp?.status(), headerRobots: resp?.headers()['x-robots-tag'] ?? null, ...dados };
  } finally { await ctx.close(); }
}
```

   - `transferBytes = 0` em recurso de outro domínio = sem `Timing-Allow-Origin`:
     o peso fica NÃO VERIFICADO para ele, nunca "ok".
   - Abra o screenshot com `Read` e **olhe**: é a base do SITE-CONT-02.
   - Se a medição falhar, os itens que dependem dela viram NÃO VERIFICADO com o erro.
4. Ler `/robots.txt`, `/sitemap.xml`, `/llms.txt` e a página de privacidade pela
   URL servida (`WebFetch` ou `curl -s`), além do código-fonte que os gera
   (`app/robots.ts`, `app/sitemap.ts`, `public/robots.txt`).

## Checklist

### Imagens
- **SITE-IMG-01** Imagem **servida** > 300 KB → BLOQUEANTE. Sem medição: arquivo-fonte
  > 300 KB servido cru (`<img>` comum, `url()` em CSS, `public/` direto) → BLOQUEANTE;
  via `next/image` → NÃO VERIFICADO até medir; arquivo-fonte > 300 KB que só passa
  pelo otimizador → BAIXO (peso no repo).
- **SITE-IMG-02** Sem `width`/`height` (nem `aspect-ratio`/`fill` com container dimensionado) → MÉDIO.
- **SITE-IMG-03** Foto em JPEG/PNG servida sem AVIF/WebP → MÉDIO.
- **SITE-IMG-04** Sem `alt` → MÉDIO (`alt=""` em imagem decorativa é correto).
- **SITE-IMG-05** Imagem servida com mais que 2× a largura renderizada × DPR → MÉDIO.
- **SITE-IMG-06** Imagem abaixo da dobra sem `loading="lazy"`; imagem do LCP com `loading="lazy"` ou sem prioridade (`fetchpriority="high"` / `priority`) → MÉDIO.

### Vídeos
- **SITE-VID-01** Só MP4, sem WebM → MÉDIO. Só WebM, sem MP4 H.264 → ALTO (Safari/iOS).
- **SITE-VID-02** `autoplay` sem `muted` (e sem `playsinline` no iOS) → ALTO.
- **SITE-VID-03** Vídeo > 5 MB acima da dobra, ou `preload="auto"` → ALTO / MÉDIO.
- **SITE-VID-04** Sem `poster` → BAIXO.
- **SITE-VID-05** Bitrate desproporcional (ex.: > 5 Mbps em 1080p de fundo, > 2 Mbps em 720p) → MÉDIO.

### Conteúdo real
- **SITE-CONT-01** Lorem ipsum, "TODO", "Seu texto aqui", telefone/CNPJ/e-mail de exemplo → BLOQUEANTE.
- **SITE-CONT-02** Visual genérico/AI slop no screenshot: foto de banco de imagem genérica
  ou gerada por IA no lugar de foto real do negócio, gradiente roxo-azul padrão,
  cards idênticos em grade de 3, ícones genéricos em círculo, a mesma foto repetida
  → ALTO no hero, MÉDIO no resto.
- **SITE-CONT-03** Texto genérico de IA: "unlock", "seamless", "elevate", "cutting-edge",
  "world-class", "your journey", "revolutionize", "transforme a maneira", "solução
  inovadora", frase que serviria para qualquer empresa → MÉDIO (ALTO no H1).
- **SITE-CONT-04** Depoimento, logo de cliente, número ("+500 clientes") ou case que
  pode ser inventado → "Preciso de você: confirmar que é real". Se for comprovadamente
  falso → BLOQUEANTE.

### Indexação e SEO
- **SITE-IDX-01** `noindex` (meta ou `X-Robots-Tag`) em página pública, ou `robots.txt`
  com `Disallow: /` para `*` em produção → BLOQUEANTE.
- **SITE-IDX-02** `robots.txt` ausente → ALTO; sem linha `Sitemap:` → BAIXO.
- **SITE-IDX-03** `sitemap.xml` ausente → MÉDIO; com URL que dá 404 ou é `noindex` → MÉDIO.
- **SITE-SEO-01** `title` ou `meta description` ausente → ALTO; duplicado entre páginas → MÉDIO.
- **SITE-SEO-02** Sem `canonical` → MÉDIO.
- **SITE-SEO-03** Sem Open Graph (`og:title`, `og:description`, `og:image`, `og:url`) → MÉDIO.
- **SITE-SEO-04** JSON-LD inválido → ALTO; ausente onde cabe (Organization/LocalBusiness/Product) → MÉDIO.
- **SITE-SEO-05** Nenhum `h1` ou mais de um → BAIXO; `<html>` sem `lang` → MÉDIO.
- **SITE-SEO-06** LCP e CLS medidos acima dos limiares (ver "Regras que mudam" da pesquisa) → ALTO/MÉDIO.
- **SITE-SEO-07** Site multilíngue sem `hreflang` → MÉDIO.

### GEO (busca por IA)
- **SITE-GEO-01** `llms.txt` ausente → BAIXO.
- **SITE-GEO-02** `robots.txt` sem decisão explícita sobre crawlers de IA (treino vs. busca) → BAIXO; bloqueando os crawlers de **busca** de IA sem querer → ALTO.
- **SITE-GEO-03** Fatos-chave (o quê, onde, preço, horário, contato) só em imagem ou JS, não em HTML → MÉDIO.

### Privacidade / LGPD
- **SITE-LGPD-01** Coleta dado pessoal (formulário, analytics, pixel, chat, login) sem
  política de privacidade acessível → BLOQUEANTE.
- **SITE-LGPD-02** Política sem link no rodapé de todas as páginas → ALTO.
- **SITE-LGPD-03** Política incoerente com o que o site faz (diz que não usa cookies e
  carrega GA, por exemplo), ou sem controlador, finalidade, direitos do titular e
  contato do encarregado → ALTO.
- **SITE-LGPD-04** Cookie não essencial (analytics, pixel, marketing) sem consentimento prévio → ALTO.

Ao faltar `robots.txt`, `sitemap`, `llms.txt` ou política de privacidade, o achado
traz na **Correção** o conteúdo proposto completo (no caso da política: rascunho
marcado "revisar com o jurídico", preenchido só com o que o site realmente coleta).
Você entrega o texto; quem grava é a sessão principal.

## Para outros auditores (exemplos)
- Bundle JS pesado, cache HTTP → auditor-performance.
- Acessibilidade de formulários e componentes → auditor-interface.
- Headers de segurança (CSP, HSTS) → auditor-seguranca.
````

- [ ] **Step 2: Conferir que o agente é carregado**

O agente precisa aparecer entre os `subagent_type` disponíveis. Se não aparecer, pedir ao Enzo para reiniciar a sessão (`/exit` e `claude --continue`) — agentes novos podem só ser lidos na abertura.

- [ ] **Step 3: Teste de protocolo** — chamar `auditor-site` com: "Sem auditar nada: recite a régua de gravidade, as três formas de Veredito e o formato do achado do seu protocolo." Esperado: texto igual ao do `protocolo-auditoria`. Se ele não souber, o `skills:` não carregou → trocar a linha `skills:` por uma instrução no topo do corpo: "Antes de tudo, leia `~/.claude/skills/protocolo-auditoria/SKILL.md` com `Read`." e repetir.

- [ ] **Step 4: Voltar à Task 3 Step 2** (teste do `/mapear-agentes`) e fazê-lo agora.

- [ ] **Step 5: Commit**

```bash
git add plugins/vision-kit/agents/auditor-site.md
git commit -m "feat(auditoria): auditor-site

<lista das regras alteradas pela pesquisa>

Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
```

---

### Task 7: Teste de discriminância

**Files:** nenhum novo (resultados ficam em `$TEMP`, não no repo).

- [ ] **Step 1: Montar e servir**

```bash
python tests/auditor-site/montar_fixtures.py "$TEMP/fixtures-site"
python -m http.server 8731 --directory "$TEMP/fixtures-site/sujo"    # background
python -m http.server 8732 --directory "$TEMP/fixtures-site/limpo"   # background
```

- [ ] **Step 2: Auditar o sujo** — `Agent(subagent_type="auditor-site", model="opus")` com:
  "Nível: completo. Projeto: <TEMP>/fixtures-site/sujo. URL: http://localhost:8731/ (páginas: /, /sobre.html). Escopo: projeto inteiro." Salvar o relatório em `$TEMP/fixtures-site/relatorio-sujo.md`.

- [ ] **Step 3: Corrigir contra o gabarito** — para cada P01–P17 do `esperado.md`: achado? gravidade ≥ mínima? `arquivo:linha` certo (conferir com `grep -n`)? Esperado: 17/17 e `Veredito: BLOQUEADO`.

- [ ] **Step 4: Auditar o limpo** — mesmo comando com `limpo` e porta 8732. Esperado: zero BLOQUEANTE; ALTO só no caso aceito pelo gabarito.

- [ ] **Step 5: Se falhar** — para cada defeito perdido ou falso alarme: ajustar o **texto do checklist** do `auditor-site.md` (nunca o fixture para "facilitar"), e repetir os Steps 2–4. Máximo 3 rodadas; se ainda falhar, parar e mostrar ao Enzo o que não converge.

- [ ] **Step 6: Teste em projeto real (só leitura)** — chamar o `auditor-site` (nível completo, sem URL) em `C:\Users\Epacheco\Downloads\site-casa32`. Conferir à mão uma amostra de 5 achados contra o código: falso positivo encontrado = ajuste no checklist + repetir Step 2–4. Confirmar com `git -C ... status` que o projeto **não** foi alterado.

- [ ] **Step 7: Derrubar os servidores e commitar ajustes**

```bash
git add plugins/vision-kit/agents/auditor-site.md tests/auditor-site/esperado.md
git commit -m "test(auditoria): auditor-site 17/17 no sujo, sem falso alarme no limpo

Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
```

---

### Task 8: Revisão adversarial

- [ ] **Step 1: Despachar um `general-purpose`** com:

```
Você é um auditor de sites sênior e cético. Leia
C:\Users\Epacheco\Downloads\claude-kit\plugins\vision-kit\agents\auditor-site.md e
C:\Users\Epacheco\.agents\skills\protocolo-auditoria\SKILL.md.
Liste (1) problemas reais de site público — peso, mídia, conteúdo, SEO, GEO, robots,
privacidade/LGPD — que este agente deixaria passar, cada um com um exemplo concreto
de código ou HTML; (2) regras que gerariam falso positivo, com o exemplo; (3) instruções
ambíguas que dois modelos leriam de jeitos diferentes. Nada genérico: só itens com exemplo.
```

- [ ] **Step 2: Triar** — cada item: real (entra no checklist com id novo e gravidade) / já coberto (apontar o id) / descartado (motivo). Apresentar a triagem ao Enzo em tabela curta antes de aplicar.

- [ ] **Step 3: Para cada item novo que entrar**, acrescentar um defeito plantado correspondente (`P18`…) no `montar_fixtures.py` e no `esperado.md`, e repetir a Task 7 Steps 1–4.

- [ ] **Step 4: Commit**

```bash
git add plugins/vision-kit/agents/auditor-site.md tests/auditor-site
git commit -m "feat(auditoria): auditor-site após revisão adversarial

Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
```

---

### Task 9: Publicar

**Files:**
- Modify: `plugins/vision-kit/.claude-plugin/plugin.json` (`"version": "1.0.0"` → `"1.1.0"`)
- Modify: `README.md` (nova seção)

- [ ] **Step 1: Bump de versão** — trocar `"version": "1.0.0"` por `"version": "1.1.0"`.

- [ ] **Step 2: Seção no README**

```markdown
## Auditores

Agentes `auditor-*` que auditam um projeto e só reportam (nunca editam).
Regras comuns na skill `protocolo-auditoria`; desenho em
`docs/superpowers/specs/2026-12-04-agentes-auditores-design.md`.

- `/mapear-agentes` — gera `docs/agentes.md` no projeto (quais auditores se aplicam e o que cada um vigia).
- `auditor-site` — peso de imagem (≤ 300 KB) e vídeo, conteúdo real, SEO, GEO, robots.txt, LGPD.

Teste de cada auditor: `tests/<auditor>/` (fixtures com defeitos plantados + gabarito).
```

- [ ] **Step 3: Commit e push**

```bash
git add plugins/vision-kit/.claude-plugin/plugin.json README.md
git commit -m "chore: vision-kit 1.1.0 — protocolo de auditoria, /mapear-agentes e auditor-site

Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
gh auth switch -u Enzopachecopereira-VB && git push; gh auth switch -u visionbrazilIA
git status -sb | head -1
```

Esperado: `## main...origin/main` sem `ahead`.

- [ ] **Step 4: Atualizar a memória** `claude-kit-repo.md` com: auditores começaram, commit final, próximo plano = auditor-banco.
