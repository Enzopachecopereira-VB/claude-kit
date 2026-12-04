# Agentes auditores — design

Data: 04/12/2026 · Kit: `plugins/vision-kit` · Status: aprovado pelo Enzo; plano 1 (base comum + auditor-site) executado

## Objetivo

Um time de agentes que audita qualquer projeto do Enzo em profundidade e não deixa
passar nada: 1 agente de site + 13 agentes de engenharia (segurança entra depois,
quando a skill da Cloudflare for instalada). Substituem os rasos
`especialista-backend`, `especialista-frontend` e `especialista-database`.

## Decisões tomadas

| # | Decisão |
|---|---|
| 1 | **Auditores, não corretores.** Leem, rodam ferramentas, reportam. Nunca editam código do projeto. Quem corrige é a sessão principal. |
| 2 | **Princípios universais + checagens profundas da stack do Enzo** (Next.js 16/React, FastAPI/Python, Node, Supabase, Neo4j, Vercel, Railway, GitHub Actions). Fora dela: declara "só princípios aplicados". |
| 3 | **Lacuna de conhecimento:** pesquisa web direto (toda afirmação com URL da fonte). Ação pesada (navegador, ferramenta paga, algo que toque no que é do Enzo) → seção **"Preciso de você"** no relatório; a sessão principal pede e re-chama. |
| 4 | **Playwright liberado só para o auditor de site**, sempre em `newContext()` isolado — nunca no contexto do Enzo. |
| 5 | **Três camadas de acionamento:** mapa do projeto (`docs/agentes.md`), regra global no `~/.claude/CLAUDE.md`, e `description` com gatilhos em cada agente. Todos também chamáveis um a um. |
| 6 | **Dois níveis:** fim de tarefa → só os agentes das áreas tocadas; antes de merge/PR/deploy → auditoria completa. |
| 7 | **Régua comum de gravidade;** BLOQUEANTE trava. NÃO VERIFICADO em área crítica (dados, auth) trava no nível completo. |
| 8 | **Modelo por nível:** Sonnet 5 na checagem por tarefa, Opus 5.5 na auditoria completa (override via parâmetro `model` do Agent). |

## Arquitetura

```
skills/protocolo-auditoria/      ← regras comuns a todos (uma fonte só)
  SKILL.md                         formato de achado, régua, "não verificado",
                                   "Preciso de você", pesquisa com fonte, proibido editar
plugins/vision-kit/agents/
  auditor-site.md
  auditor-arquitetura.md   auditor-interface.md   auditor-apis.md
  auditor-banco.md         auditor-acesso.md      auditor-infra.md
  auditor-cicd.md          auditor-performance.md auditor-erros-logs.md
  auditor-monitoramento.md auditor-testes.md      auditor-escalabilidade.md
  (auditor-seguranca.md — depois)
plugins/vision-kit/commands/
  mapear-agentes.md     ← gera/atualiza docs/agentes.md do projeto
  auditar-projeto.md    ← auditoria completa (paralelo + consolidação)
setup/CLAUDE-global.md   ← bloco que o install.ps1 acrescenta ao ~/.claude/CLAUDE.md
```

O protocolo comum vira **skill** (não arquivo solto em `agents/`, que seria lido
como agente) e é pré-carregado em cada auditor pelo campo `skills:` do frontmatter.
Primeira tarefa do plano: confirmar que o Claude Code atual honra `skills:` em
subagente; se não honrar, cada agente instrui ler o `SKILL.md` pelo caminho.

### Formato de cada achado

```
[BLOQUEANTE] supabase/migrations/0007_pedidos.sql:12
Evidência: `create table pedidos (...)` sem `enable row level security`
Por quê: a anon key do front lê/escreve todas as linhas de todos os clientes
Correção: `alter table pedidos enable row level security;` + policy por `auth.uid()`
Fonte: https://supabase.com/docs/guides/database/postgres/row-level-security
```

### Régua de gravidade

| Nível | Critério |
|---|---|
| BLOQUEANTE | Não pode ir para produção: perda/vazamento de dado, prod quebrada, violação legal (LGPD), regra explícita do Enzo violada (ex.: imagem > 300 KB) |
| ALTO | Vai causar incidente real em breve |
| MÉDIO | Dívida que cresce |
| BAIXO | Melhoria |
| NÃO VERIFICADO | Não deu para checar, com o motivo. Nunca conta como aprovado |

Todo relatório termina com **"O que eu verifiquei"** (lista explícita) e
**"O que ficou fora"** — o silêncio não pode ser lido como aprovação.
O 'O que ficou fora' virou as seções 'Não verificado' e 'Para outros auditores' do protocolo.

### Fluxo

1. **Primeira vez no projeto:** `/mapear-agentes` → `explorador-codebase` mapeia →
   escreve `docs/agentes.md` (stack, agentes aplicáveis, globs de cada área,
   agentes "não se aplica" com motivo). Versionado no repo do projeto.
2. **Fim de tarefa:** a sessão cruza os arquivos alterados (`git diff --name-only`)
   com os globs do mapa → chama só esses auditores, Sonnet, em paralelo, escopo =
   o diff. BLOQUEANTE aberto = não diz "pronto".
3. **Antes de merge/PR/deploy:** `/auditar-projeto` → todos os aplicáveis, Opus,
   em paralelo, escopo = projeto inteiro → consolida, remove duplicata (mesmo
   `arquivo:linha` + mesma causa vira um achado com as perspectivas somadas),
   ordena por gravidade → gate.
4. **Sem mapa:** a regra global sugere rodar `/mapear-agentes`; enquanto isso, as
   `description` dos agentes ainda permitem acionamento espontâneo.

## Os agentes

Cada bloco abaixo é o escopo inicial. A pesquisa de cada um (ver "Processo de
criação") vai ampliar e corrigir esta lista — ela é o ponto de partida, não o teto.

### auditor-site
Ferramentas: Read, Grep, Glob, Bash, WebSearch, WebFetch, Playwright.
- **Imagens:** todas ≤ 300 KB (BLOQUEANTE acima), formato moderno (AVIF/WebP com
  fallback), `srcset`/`sizes` responsivos, dimensões declaradas (sem layout shift),
  `loading="lazy"` fora da dobra, LCP com `fetchpriority="high"`. Medido no build
  **e** no que o site serve de fato (Playwright).
- **Vídeos:** decisão — **WebM (AV1, fallback VP9) + MP4 H.264 como fallback**
  em `<source>` múltiplos; só WebM quebra em parte dos Safari/iOS. `poster`,
  `preload="none"`/`metadata`, sem autoplay com som, bitrate adequado à resolução.
  A pesquisa confirma o suporte atual antes de virar regra fixa.
- **Conteúdo real / anti-AI-slop:** fotos e vídeos reais (não stock genérico nem
  imagem gerada óbvia), sem texto-placeholder, sem os padrões de "cara de IA".
  Usa `design-taste-frontend`, `impeccable` (audit) e o histórico do Enzo
  (nenhuma foto repetida). 'marca nos fundos' é critério de design (skills
  design-taste-frontend/impeccable), não de auditoria — fica fora do auditor-site.
- **SEO:** title/description únicos por página, canonical, Open Graph/Twitter,
  `sitemap.xml`, headings, `alt`, dados estruturados (JSON-LD) válidos, `hreflang`
  se multilíngue, Core Web Vitals.
- **GEO** (otimização para buscadores de IA): conteúdo citável e factual,
  `llms.txt`, schema de organização/produto, política de robôs de IA explícita.
- **`robots.txt`:** existe, não bloqueia o que deve indexar, aponta o sitemap,
  decisão consciente sobre crawlers de IA. Se faltar: entrega o arquivo proposto
  no relatório (não escreve no projeto — decisão 1).
- **Política de privacidade (LGPD):** existe, linkada no rodapé, coerente com o
  que o site realmente coleta (cookies, analytics, formulários); banner de
  consentimento se houver cookie não essencial. Se faltar: entrega rascunho
  marcado "revisar com jurídico".
- **Produção real:** mede o build de produção servido (não `dev`), com rede e CPU
  limitadas de celular.

### auditor-arquitetura
Limites de módulo e profundidade (vocabulário de `codebase-design`), dependências
circulares, acoplamento entre camadas, lógica de negócio vazando para
handler/componente, duplicação de regra, decisões em `docs/adr/` respeitadas.
Usa `codebase-design`, `improve-codebase-architecture`, `domain-modeling`.

### auditor-interface
Absorve `especialista-frontend`. Estados (loading/vazio/erro/sucesso),
acessibilidade (contraste, teclado, foco, ARIA, leitor de tela), responsividade,
formulários (validação, mensagens), React/Next (server vs client components,
hidratação, keys). Usa `web-design-guidelines`, `vercel-react-best-practices`,
`break-ui`, `emil-design-eng`.

### auditor-apis
Absorve `especialista-backend`. Contrato (status, formato de erro consistente,
paginação, versionamento), validação na borda, idempotência, regras de negócio no
lugar certo, timeouts e retries em chamada externa, documentação (OpenAPI).

### auditor-banco
Absorve `especialista-database`. Schema, constraints, índices para os filtros
reais, N+1, migrations reversíveis e seguras em tabela grande, transações,
Supabase (RLS em toda tabela exposta, pooler 6543 + `prepare_threshold=None` no
psycopg), Neo4j (constraints, índices, Cypher sem cartesiano).

### auditor-acesso (autenticação e permissões)
Toda rota não pública checa sessão **e** autorização no servidor, IDOR, papéis,
RLS coerente com o código, expiração/rotação de token, service-role key nunca no
cliente, fluxos de reset/convite.

### auditor-infra
Configuração de Vercel/Railway/Docker, variáveis de ambiente por ambiente,
segredos fora do repo, regiões, limites de função (timeout, memória), `.env.example`
atualizado, reprodutibilidade (lockfile, versão de runtime fixada).

### auditor-cicd
Workflows do GitHub Actions: o gate local é igual ao do CI (lição do
`ruff check .` vs `ruff check src tests`), cache, proteção de branch,
versionamento/changelog, commits, preview deploy, segredos do CI.

### auditor-performance (cache e performance)
Estratégia de cache (Next cache components, HTTP, CDN), invalidação explícita,
bundle (tamanho, imports em barril, dynamic import), renderização, consultas
lentas, payloads. Usa `vercel-react-best-practices`, `vercel:runtime-cache`,
`animation-performance`.

### auditor-erros-logs
Nenhum erro engolido, `catch` vazio, fallback silencioso (lição do lexmaxia:
JSON truncado virou resumo sem aviso), logs estruturados com contexto, sem
segredo/PII em log, mensagem ao usuário vs detalhe interno.

### auditor-monitoramento
Erro em produção chega a alguém (Sentry ou equivalente), health checks, alertas
com dono e limiar, métricas de negócio mínimas, worker/fila monitorados (lição do
worker da plataforma que morria calado).

### auditor-testes
Testes provam o que dizem: **sabota o código e confere se algum teste fica
vermelho** (regra de discriminância do Enzo) — em cópia/worktree, nunca no
projeto. Cobertura dos caminhos críticos, testes opt-in pagos que apodrecem,
flakiness. Usa `tdd`, `testing-handbook-skills:coverage-analysis`.
Exceção à decisão 1: pode **criar worktree temporária** para sabotar; nunca toca
na árvore de trabalho.

### auditor-escalabilidade
O que quebra com 10×/100×: consultas sem limite, trabalho síncrono que deveria ir
para fila, estado em memória de processo, limites de conexão, rate limit,
custos que crescem por usuário (ex.: extração de LLM reenviando o mesmo texto).

### auditor-seguranca (adiado)
Entra quando a skill da Cloudflare for instalada; base complementar:
`static-analysis`, `insecure-defaults`, `supply-chain-risk-auditor`,
`security-review`, `fp-check`.

## Processo de criação (igual para cada agente)

1. **Pesquisa:** `pesquisador-profundo` estuda o assunto em fontes primárias
   (docs oficiais, OWASP, web.dev, Supabase, Vercel, Google Search Central) →
   `verificador-fatos` cruza cada afirmação. Saída: checklist com fonte por item,
   salvo em `docs/agentes/pesquisa/<agente>.md`.
2. **Rascunho** do agente a partir do checklist + protocolo comum.
3. **Revisão adversarial:** um subagente recebe o rascunho e tenta listar o que
   ele deixaria passar; o que for real entra.
4. **Teste de discriminância:** projeto de teste (cópia de um projeto real do
   Enzo) com defeitos **plantados** da área. O agente precisa achar todos;
   ausência de falso BLOQUEANTE num projeto limpo também é verificada. Agente que
   não acha o defeito plantado não está pronto.
5. **Commit** no kit + bump de `version` do plugin.

Ordem: protocolo comum + `/mapear-agentes` → auditor-site → banco → acesso →
apis → erros-logs → testes → arquitetura → interface → performance → infra →
cicd → monitoramento → escalabilidade → `/auditar-projeto` → regra global →
remoção dos `especialista-*`.

## Fora do escopo

- Agentes que corrigem (decisão 1).
- Auditor de segurança até a skill da Cloudflare chegar.
- Hook que force o gate: a regra global + o comando cobrem; hook fica para depois
  se a regra for ignorada na prática.

## Ponto para o Enzo confirmar

- "o uso de clientes reais em peso de produção" foi lido como **medir o site em
  condição real de produção** (build servido, rede/CPU de celular). Se a intenção
  era **conteúdo real de clientes** (logos, depoimentos, cases verdadeiros em vez
  de inventados), entra no item anti-AI-slop.
