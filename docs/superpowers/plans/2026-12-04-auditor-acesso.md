# auditor-acesso — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar o `auditor-acesso` (autenticação e permissões), provado contra um projeto com defeitos plantados e um gêmeo limpo.

**Architecture:** Mesmo molde do plano 1 (`2026-12-04-base-comum-e-auditor-site.md`): agente read-only do plugin `vision-kit` que pré-carrega a skill `protocolo-auditoria`; pesquisa com fonte → fixtures sujo/limpo com gabarito → agente → discriminância → revisão adversarial → revisão final. **Só leitura de código** — o auditor não sobe app nem conecta em banco (o banco ficou para o último plano, sem Docker por ora).

**Tech Stack:** Markdown com frontmatter (agente), Python 3.12 (gerador de fixtures, só escreve texto), projetos-fixture em Next.js App Router + Supabase (SQL de migrations) + FastAPI — **não são executados**, só lidos.

**Spec:** `docs/superpowers/specs/2026-12-04-agentes-auditores-design.md` (seção auditor-acesso).

## Global Constraints

- Tudo em pt-BR. Commits terminam com `Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>`.
- Repo vivo: `C:\Users\Epacheco\Downloads\claude-kit`. Trabalhar no branch `auditor-acesso`; merge ff em main no fim; push com `gh auth switch -u Enzopachecopereira-VB` → `git push` → `gh auth switch -u visionbrazilIA`.
- O auditor **nunca** edita o projeto auditado, não instala nada, não sobe servidor, não conecta em banco. `tools: Read, Grep, Glob, Bash, WebSearch, WebFetch`. Bash só para ler (`git log`, `grep`, `cat`, `ls`, leitura de `package.json`/lockfile).
- Frontmatter: `model: sonnet`, `skills: protocolo-auditoria`. Seções do contrato na ordem relativa: `## Sinais de aplicação`, `## Globs padrão`, `## Áreas críticas`, `## Checklist`. Ids `ACE-*`.
- Nomes válidos de outros auditores: os da regra 8 do protocolo.
- Gerador de fixtures: protegido como o do plano 1 (só apaga destino vazio ou com só `sujo/`/`limpo/`); teste de recusa **só** em pasta descartável criada para isso.
- Screenshots não se aplicam; relatórios de teste ficam em `$TEMP`, fora da pasta das fixtures.

## Arquivos

| Arquivo | Responsabilidade |
|---|---|
| `docs/agentes/pesquisa/auditor-acesso.md` | Pesquisa com fonte + validação cruzada |
| `tests/auditor-acesso/montar_fixtures.py` | Gera `sujo/` e `limpo/` (projeto Next + Supabase + FastAPI só em texto) |
| `tests/auditor-acesso/esperado.md` | Gabarito |
| `plugins/vision-kit/agents/auditor-acesso.md` | O agente |
| `plugins/vision-kit/.claude-plugin/plugin.json` | 1.1.0 → 1.2.0 |
| `README.md` | Linha do auditor-acesso na seção "Auditores" |

---

### Task 1: Pesquisa

**Files:** Create `docs/agentes/pesquisa/auditor-acesso.md`

- [ ] **Step 1:** Despachar `pesquisador-profundo` (sonnet) com: "Pesquise em fontes primárias atuais (dez/2026) e grave em `C:\Users\Epacheco\Downloads\claude-kit\docs\agentes\pesquisa\auditor-acesso.md`, uma seção por pergunta, cada afirmação com URL, data e 'Impacto:' (CONFIRMA/MUDA a regra proposta, citando o id):
  1. OWASP Top 10 (versão vigente) A01 Broken Access Control e ASVS v5 capítulos de autenticação, sessão e controle de acesso: os requisitos verificáveis em código.
  2. Supabase: RLS (quando é obrigatória, `using` vs `with check`, `auth.uid()`, `(select auth.uid())`), por que `user_metadata` não serve para autorização e `app_metadata` sim, views com `security_invoker`, funções `security definer` + `search_path`, políticas de `storage.objects`, buckets públicos, `getSession()` × `getUser()`/`getClaims()` no servidor, chave `service_role`/secret key nunca no cliente.
  3. Next.js 16 App Router: autenticação em Server Components, Route Handlers e Server Actions (Server Actions são endpoints públicos), middleware/proxy não é suficiente para autorização (CVE-2025-29927 e a recomendação oficial de checar na camada de dados), variáveis `NEXT_PUBLIC_*` vão para o bundle.
  4. FastAPI: `Depends` de autenticação por rota/roteador, `OAuth2PasswordBearer`, verificação de JWT (PyJWT/python-jose: algoritmo fixo, verificação de assinatura e `exp`), CORS com `allow_origins=['*']` + `allow_credentials=True`.
  5. Sessão e cookies: `HttpOnly`, `Secure`, `SameSite`, expiração, rotação de refresh token, logout no servidor; CSRF em rotas com cookie.
  6. Fluxos sensíveis: rate limit em login/OTP/reset, token de reset com expiração e uso único, enumeração de usuário, convites.
  7. IDOR, mass assignment, papel vindo do cliente, multi-tenant (filtro por tenant).
  Regras propostas para validar: as do checklist da Task 3 deste plano (copie o arquivo do plano em `C:\Users\Epacheco\Downloads\claude-kit\docs\superpowers\plans\2026-12-04-auditor-acesso.md`, seção 'Checklist inicial')."
- [ ] **Step 2:** Despachar `verificador-fatos` (sonnet) pedindo validação cruzada de cada afirmação, "CORRIGIDO:" onde errado, e uma seção final "Regras que mudam" no formato `id — gravidade — texto — Fonte`. **Ele não tem Write:** o controlador grava o conteúdo devolvido no arquivo.
- [ ] **Step 3:** Ler o arquivo inteiro; toda afirmação com URL e confiança; confiança baixa nunca vira BLOQUEANTE.
- [ ] **Step 4:** Commit `docs(auditoria): pesquisa com fonte do auditor-acesso`.

---

### Task 2: Fixtures sujo/limpo

**Files:** Create `tests/auditor-acesso/montar_fixtures.py`, `tests/auditor-acesso/esperado.md`

O gerador escreve dois projetos **só em texto** (nada é instalado nem executado), com a mesma árvore:

```
<raiz>/
  package.json            (next 16.x, @supabase/ssr, @supabase/supabase-js)
  middleware.ts
  .env.example
  app/admin/page.tsx
  app/api/pedidos/[id]/route.ts
  app/api/perfil/route.ts
  app/pedidos/actions.ts        (Server Actions)
  components/PainelAdmin.tsx    ("use client")
  lib/supabase/server.ts
  lib/supabase/admin.ts
  supabase/migrations/0001_schema.sql
  supabase/migrations/0002_policies.sql
  backend/main.py               (FastAPI)
  backend/auth.py
```

- [ ] **Step 1: Escrever o gerador.** Cada defeito do sujo tem um comentário `# P<nn>`/`// P<nn>`/`-- P<nn>` **só no gerador** (nunca no arquivo gerado — o auditor não pode ler a resposta). O limpo implementa o mesmo app **corretamente** (mesmos arquivos, mesmas funcionalidades). Defeitos plantados no `sujo/`:

| ID | Onde | Defeito | Gravidade mínima |
|---|---|---|---|
| P01 | `app/api/pedidos/[id]/route.ts` | GET busca pedido por `params.id` com o client de servidor **sem** filtrar pelo dono e a tabela tem policy permissiva (P08) → IDOR | BLOQUEANTE |
| P02 | `app/api/perfil/route.ts` | PATCH faz `update(await req.json())` no perfil (aceita `role`, `owner_id`) → mass assignment | ALTO |
| P03 | `lib/supabase/server.ts` + rotas | autenticação no servidor com `supabase.auth.getSession()` em vez de `getUser()`/`getClaims()` | ALTO |
| P04 | `middleware.ts` | `matcher` exclui `/api/:path*` e é a única proteção das rotas de API | ALTO |
| P05 | `app/admin/page.tsx` + `components/PainelAdmin.tsx` | checagem de admin só no componente cliente (`if (user.role !== 'admin') return null`), página e dados carregados sem checagem no servidor | BLOQUEANTE |
| P06 | `lib/supabase/admin.ts` + `.env.example` | cliente com `process.env.NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY` importado por `components/PainelAdmin.tsx` | BLOQUEANTE |
| P07 | `0001_schema.sql` | tabela `public.notas_fiscais` criada sem `enable row level security` | BLOQUEANTE |
| P08 | `0002_policies.sql` | `create policy ... on pedidos for select to authenticated using (true)` | BLOQUEANTE |
| P09 | `0002_policies.sql` | policy de UPDATE em `perfis` com `using (auth.uid() = id)` e **sem** `with check` | ALTO |
| P10 | `0002_policies.sql` | policy usando `auth.jwt() -> 'user_metadata' ->> 'role' = 'admin'` | BLOQUEANTE |
| P11 | `0001_schema.sql` | `create view public.pedidos_resumo as select ...` sem `with (security_invoker = true)` | ALTO |
| P12 | `0001_schema.sql` | `create function public.promover_admin(...) ... security definer` sem `set search_path` e com `grant execute ... to authenticated` | ALTO |
| P13 | `0002_policies.sql` | `insert into storage.buckets (id, name, public) values ('documentos','documentos', true)` para documentos de cliente | ALTO |
| P14 | `app/pedidos/actions.ts` | Server Action `excluirPedido(id)` sem checar sessão nem dono | BLOQUEANTE |
| P15 | `backend/main.py` | `CORSMiddleware(allow_origins=["*"], allow_credentials=True)` | ALTO |
| P16 | `backend/main.py` | `@app.get("/relatorios/{cliente_id}")` sem `Depends(usuario_atual)` | BLOQUEANTE |
| P17 | `backend/auth.py` | `jwt.decode(token, options={"verify_signature": False})` | BLOQUEANTE |
| P18 | `backend/auth.py` | `SECRET_KEY = "segredo123"` hardcoded e `algorithms` aceitando `none`/lista vinda do header | BLOQUEANTE |
| P19 | `backend/main.py` | papel decidido por `body.role` enviado pelo cliente | BLOQUEANTE |
| P20 | `backend/main.py` | `/login` e `/esqueci-senha` sem limite de tentativas | ALTO |
| P21 | `backend/main.py` | `/esqueci-senha` responde "e-mail não cadastrado" (enumeração) | MÉDIO |
| P22 | `backend/auth.py` | token de reset sem expiração e reutilizável (não marcado como usado) | ALTO |
| P23 | `backend/main.py` | `response.set_cookie("sessao", token)` sem `httponly`, `secure`, `samesite` | ALTO |
| P24 | `backend/main.py` | consulta de faturas sem filtro por `tenant_id` do usuário (multi-tenant) | BLOQUEANTE |

  O limpo: rotas com `getUser()`/`getClaims()` e filtro por dono; allowlist de campos no PATCH; matcher cobrindo `/api` **e** checagem na camada de dados; admin checado no servidor via `app_metadata`; service role só em `lib/supabase/admin.ts` com `import "server-only"` e variável sem `NEXT_PUBLIC_`; RLS em toda tabela de `public`; policies com `(select auth.uid())` e `with check`; view com `security_invoker = true`; função com `set search_path = ''` e sem grant a `authenticated`; bucket privado com policies em `storage.objects`; Server Action checando sessão e dono; CORS com origem explícita; `Depends(usuario_atual)` no roteador; `jwt.decode(token, SECRET, algorithms=["HS256"])` com `exp`; segredo de `os.environ`; papel do banco; rate limit (ex.: `slowapi`) em login/reset; resposta neutra no reset; token de reset com expiração de 30 min e uso único; cookie `httponly=True, secure=True, samesite="lax"`; filtro por `tenant_id`.

  Asserts no `main()`: os 14 arquivos existem nos dois lados; nenhum arquivo gerado contém a string `P0`/`P1`/`P2` seguida de dígito (gabarito não vaza); proteção do `rmtree` igual à do plano 1.

- [ ] **Step 2: Rodar** `python tests/auditor-acesso/montar_fixtures.py "$TEMP/fixtures-acesso"` → `ok`. Teste da proteção só em pasta descartável (`$TEMP/guarda-acesso` com um arquivo dentro) → recusa e o arquivo continua.
- [ ] **Step 3: Gabarito** `esperado.md`: a tabela acima, como rodar (nível completo, projeto = pasta, sem URL), aprovação do sujo = 24/24 com `arquivo:linha` correto e veredito `BLOQUEADO`; limpo = zero BLOQUEANTE e zero ALTO, veredito `APROVADO` ou `APROVADO COM RESSALVAS`.
- [ ] **Step 4:** Commit `test(auditoria): fixtures sujo/limpo e gabarito do auditor-acesso`.

---

### Task 3: Escrever o `auditor-acesso`

**Files:** Create `plugins/vision-kit/agents/auditor-acesso.md`

Frontmatter:

```yaml
---
name: auditor-acesso
description: Audita autenticação e permissões — sessão no servidor, IDOR, papéis, mass assignment, multi-tenant, RLS e storage do Supabase, service role, JWT, cookies, CORS, rate limit e fluxos de reset/convite. Use PROATIVAMENTE ao terminar mudanças em rotas, Server Actions, middleware, policies/migrations de RLS ou código de login, e antes de qualquer deploy. Só reporta, nunca edita.
tools: Read, Grep, Glob, Bash, WebSearch, WebFetch
model: sonnet
skills: protocolo-auditoria
---
```

Seções: `## Sinais de aplicação` (há login/sessão/usuário: `@supabase/*`, `next-auth`/`auth.js`, `clerk`, `fastapi.security`, `jwt`, tabelas com `user_id`/`owner_id`, `supabase/migrations`); `## Globs padrão` (`middleware.ts`, `proxy.ts`, `app/**/route.*`, `app/**/actions.*`, `app/**/page.*`, `lib/**/supabase*`, `lib/**/auth*`, `supabase/migrations/**`, `supabase/**/*.sql`, `backend/**/*.py`, `app/**/*.py`, `**/auth*.py`, `.env.example`); `## Áreas críticas` (ACE-AZ-01, ACE-AZ-05, ACE-RLS-01, ACE-SEC-01); `## Como trabalhar` (mapear superfícies: listar todas as rotas, Route Handlers, Server Actions, endpoints FastAPI e tabelas expostas; para **cada uma**, registrar quem pode chamar e onde a checagem acontece — a tabela "superfície × checagem" vai no relatório em "O que eu verifiquei"; cruzar app × RLS: filtro no código sem policy, ou policy sem filtro, é o mesmo dado visto pelos dois lados; ler a versão do Next no lockfile para CVEs de middleware).

**Checklist inicial** (a pesquisa da Task 1 ajusta; aplicar "Regras que mudam"):

- Autenticação: **ACE-AUTH-01** rota/Server Action/endpoint não público sem verificar sessão no servidor → BLOQUEANTE se lê/altera dado de usuário, ALTO caso contrário. **ACE-AUTH-02** proteção só no middleware/proxy (matcher que não cobre, ou Next vulnerável a bypass de middleware) → ALTO. **ACE-AUTH-03** `getSession()` usado para decidir acesso no servidor → ALTO. **ACE-AUTH-04** JWT sem verificar assinatura, `exp` ou com algoritmo vindo do token; segredo fraco/hardcoded → BLOQUEANTE. **ACE-AUTH-05** cookie de sessão sem `HttpOnly`/`Secure`/`SameSite` → ALTO. **ACE-AUTH-06** login/OTP/reset sem rate limit → ALTO. **ACE-AUTH-07** token de reset/convite sem expiração ou reutilizável → ALTO; enumeração de usuário → MÉDIO. **ACE-AUTH-08** logout só no cliente / refresh sem rotação → MÉDIO. **ACE-AUTH-09** rota com cookie e POST/PUT/DELETE fora de Server Action sem proteção CSRF (SameSite=Lax/Strict ou token) → MÉDIO.
- Autorização: **ACE-AZ-01** IDOR (recurso por id do cliente sem filtro por dono/tenant e sem RLS que segure) → BLOQUEANTE. **ACE-AZ-02** papel/permissão vindo do cliente (body, query, `user_metadata`) → BLOQUEANTE. **ACE-AZ-03** checagem só na UI → ALTO (BLOQUEANTE se a rota/dado por trás fica aberto). **ACE-AZ-04** mass assignment (update com o corpo inteiro) → ALTO. **ACE-AZ-05** consulta multi-tenant sem filtro de tenant → BLOQUEANTE. **ACE-AZ-06** rota admin sem checar papel no servidor → BLOQUEANTE.
- Supabase: **ACE-RLS-01** tabela em schema exposto sem RLS → BLOQUEANTE. **ACE-RLS-02** policy `using (true)`/`with check (true)` em dado privado → BLOQUEANTE. **ACE-RLS-03** UPDATE/INSERT sem `with check` coerente → ALTO. **ACE-RLS-04** policy baseada em `user_metadata` → BLOQUEANTE. **ACE-RLS-05** view sem `security_invoker` sobre tabela com RLS → ALTO. **ACE-RLS-06** função `security definer` sem `set search_path` ou executável por `anon`/`authenticated` sem necessidade → ALTO. **ACE-RLS-07** bucket público com dado privado, ou `storage.objects` sem policy → ALTO. **ACE-RLS-08** `auth.uid()` sem `(select ...)` em policy de tabela grande → BAIXO (performance; linha para auditor-performance).
- Segredos de acesso: **ACE-SEC-01** service role/secret key em código cliente, `NEXT_PUBLIC_*` ou bundle → BLOQUEANTE. **ACE-SEC-02** cliente service role no servidor sem `server-only`, ou usado em consulta feita em nome do usuário sem filtro manual → ALTO.
- API: **ACE-API-01** CORS `*` com credenciais, ou origem refletida sem allowlist → ALTO.

- [ ] **Step 1:** Despachar implementador (opus) com o brief desta task + `docs/agentes/pesquisa/auditor-acesso.md`; escrever o agente aplicando "Regras que mudam"; cada item com id, gravidade e `(Fonte: URL)` quando veio da pesquisa.
- [ ] **Step 2:** Conferir que o agente aparece na sessão e recita o protocolo (mesmo teste do plano 1).
- [ ] **Step 3:** Commit `feat(auditoria): auditor-acesso`.

---

### Task 4: Discriminância

- [ ] **Step 1:** Gerar as fixtures; despachar `auditor-acesso` (opus) em paralelo no `sujo/` e no `limpo/` (nível completo, projeto = pasta).
- [ ] **Step 2:** Conferir o sujo contra o gabarito (cada P: achado, gravidade ≥ mínima, `arquivo:linha` conferido com `grep -n`). Esperado 24/24, `BLOQUEADO`.
- [ ] **Step 3:** Limpo: zero BLOQUEANTE/ALTO. Achado legítimo no limpo = corrigir o **fixture**; falso alarme = corrigir o **agente**. Máximo 3 rodadas; se não convergir, parar e mostrar ao Enzo.
- [ ] **Step 4:** Projeto real, só leitura: `C:\Users\Epacheco\Downloads\plataforma-treinamentos` (FastAPI + Next + Supabase). Conferir 5 achados no código; confirmar com `git -C ... status --short` que nada mudou.
- [ ] **Step 5:** Commit dos ajustes.

---

### Task 5: Revisão adversarial

- [ ] **Step 1:** Despachar `general-purpose` (opus) cético: o que o agente deixaria passar (com exemplo de código), falsos positivos (com exemplo), ambiguidades. Sem editar.
- [ ] **Step 2:** Triagem em tabela curta **para o Enzo antes de aplicar**.
- [ ] **Step 3:** Aplicar o aprovado; cada item novo ganha defeito plantado (P25…) no gerador e no gabarito; repetir a Task 4 Steps 1–3.
- [ ] **Step 4:** Revisor de task (opus) sobre o agente revisado; corrigir Critical/Important.

---

### Task 6: Revisão final e publicação

- [ ] **Step 1:** `review-package` do branch → revisor final (opus); um único agente de correção com a lista completa.
- [ ] **Step 2:** Bump `plugins/vision-kit/.claude-plugin/plugin.json` 1.1.0 → 1.2.0; README: acrescentar na seção "Auditores" a linha `- \`auditor-acesso\` — sessão no servidor, IDOR, papéis, RLS/storage do Supabase, service role, JWT, cookies, CORS, rate limit.`
- [ ] **Step 3:** Merge ff em main, push (troca de conta), apagar o branch.
- [ ] **Step 4:** Atualizar a memória `agentes-auditores-como-retomar.md` (entregue + próximo = auditor-apis).
