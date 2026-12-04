# auditor-apis — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar o `auditor-apis` (contrato de API, validação na borda, regras de negócio, idempotência, chamadas externas), provado contra fixtures sujo/limpo com iscas de falso positivo.

**Architecture:** Mesmo molde dos planos 1 e 2. Agente read-only do `vision-kit` com `skills: protocolo-auditoria`. Absorve o `especialista-backend`. Só leitura de código. **Teste só em fixtures — nunca em projeto real do Enzo.**

**Tech Stack:** Markdown (agente), Python 3.12 (gerador, só escreve texto); fixtures em Next.js 16 (Route Handlers + Server Actions, Zod) + FastAPI (Pydantic v2, httpx) — não executadas.

**Spec:** `docs/superpowers/specs/2026-12-04-agentes-auditores-design.md` (seção auditor-apis).

## Global Constraints

- pt-BR; commits com `Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>`.
- Repo `C:\Users\Epacheco\Downloads\claude-kit`, branch `auditor-apis`; ff em main no fim; push com troca de conta (`Enzopachecopereira-VB` → push → `visionbrazilIA`).
- Auditor nunca edita, instala, sobe servidor ou conecta em banco. `tools: Read, Grep, Glob, Bash, WebSearch, WebFetch`, `model: sonnet`, `skills: protocolo-auditoria`. Contrato de seções do protocolo. Ids `API-*`.
- Fronteira com outros auditores (citar em "Para outros auditores", não acusar): autorização/IDOR → auditor-acesso; formato de log e erro engolido → auditor-erros-logs; N+1/índice → auditor-banco; cache → auditor-performance; limite que só importa em escala → auditor-escalabilidade.
- Gerador de fixtures: `sys.exit` em vez de `assert`; rmtree protegido; marcadores `P<nn>` só no gerador; iscas iguais nos dois lados; teste de recusa só em pasta descartável.
- Lições dos planos anteriores: o gabarito também erra (conferir antes de mudar o agente); rodar o limpo de novo após cada regra nova; toda regra nova ganha defeito plantado; URLs de fonte verificadas com `curl`.

## Arquivos

| Arquivo | Responsabilidade |
|---|---|
| `docs/agentes/pesquisa/auditor-apis.md` | Pesquisa + validação cruzada |
| `tests/auditor-apis/montar_fixtures.py`, `tests/auditor-apis/esperado.md` | Fixtures e gabarito |
| `plugins/vision-kit/agents/auditor-apis.md` | O agente |
| `plugins/vision-kit/.claude-plugin/plugin.json`, `README.md` | 1.2.0 → 1.3.0; linha do auditor |

---

### Task 1: Pesquisa

- [ ] **Step 1:** `pesquisador-profundo` (sonnet), gravando em `docs/agentes/pesquisa/auditor-apis.md`, cada afirmação com URL, data e "Impacto:" (CONFIRMA/MUDA, citando o id do "Checklist inicial" da Task 3):
  1. RFC 9457 (Problem Details), RFC 9110 (semântica e status HTTP: 400/401/403/404/409/422/429), códigos para validação e conflito.
  2. OWASP API Security Top 10 (vigente): API3 (property-level), API4 (consumo irrestrito de recursos: tamanho de body, paginação, timeouts, custo), API6 (fluxos de negócio sensíveis), API7 (SSRF), API8 (misconfig), API10 (consumo inseguro de APIs de terceiros).
  3. Idempotência: `Idempotency-Key` (draft IETF httpapi-idempotency-key-header, Stripe), métodos idempotentes da RFC 9110, dedupe de webhook por id de evento.
  4. Validação: Zod (`parse`/`safeParse`, `.strict()`, `coerce`), Pydantic v2 (`extra='forbid'`, `Field(max_length=...)`, `conint`), Next.js 16 (Route Handlers, Server Actions validam entrada, limite de body `serverActions.bodySizeLimit`), FastAPI (limite de body não é nativo).
  5. Chamadas externas: timeouts padrão de `fetch` (Node/undici), `httpx` (5 s), `requests` (sem timeout), `AbortSignal.timeout`; retries com backoff exponencial + jitter e só em operação idempotente; circuit breaker.
  6. Paginação (offset × cursor), limites máximos, `limit` vindo do cliente sem teto.
  7. Dinheiro: decimal/centavos inteiros vs float; arredondamento.
  8. Concorrência em regra de negócio: check-then-act, `SELECT ... FOR UPDATE`, `UPDATE ... WHERE estado = ...` condicional, constraint única.
  9. Endpoints que chamam LLM (OpenAI/Anthropic): `max_tokens`, timeout, teto de custo por usuário, retries.
  10. OpenAPI: geração no FastAPI, divergência entre doc e código, `response_model`.
- [ ] **Step 2:** `verificador-fatos` (sonnet) devolve só a "Validação cruzada" e a tabela "Regras que mudam"; o controlador anexa ao arquivo.
- [ ] **Step 3:** conferir URLs com `curl` (todas 200); commit `docs(auditoria): pesquisa com fonte do auditor-apis`.

---

### Task 2: Fixtures sujo/limpo

App "loja-assinaturas": Next 16 (`app/api/**/route.ts`, `app/checkout/actions.ts`, `lib/pagamentos.ts`, `lib/validacao.ts`) + FastAPI (`backend/main.py`, `backend/servicos.py`, `backend/integracoes.py`, `backend/schemas.py`) + `supabase/migrations/0001.sql`. Mesma árvore nos dois lados.

| ID | Defeito no sujo | Gravidade mínima |
|---|---|---|
| P01 | POST `/api/pedidos` usa `await req.json()` sem schema (Zod) | ALTO (API-VAL-01) |
| P02 | Pydantic sem `max_length`/limites em texto livre e lista sem `max_length` | MÉDIO (API-VAL-02) |
| P03 | GET `/api/produtos?limit=` sem teto e sem paginação padrão | ALTO (API-CON-03) |
| P04 | erro devolvido com 200 e `{ ok: false }` | MÉDIO (API-CON-02) |
| P05 | entrada inválida vira 500 (exceção do `parse` não tratada) | MÉDIO (API-CON-02) |
| P06 | formatos de erro diferentes entre rotas (`{erro}`, `{message}`, texto puro) | MÉDIO (API-CON-01) |
| P07 | POST `/assinaturas` (cobrança) sem `Idempotency-Key` | ALTO (API-IDEM-01) |
| P08 | webhook de pagamento sem dedupe por id de evento | ALTO (API-IDEM-02) |
| P09 | GET `/api/cupom/usar?codigo=` que altera estado | MÉDIO (API-IDEM-03) |
| P10 | `requests.get(url)` sem timeout no backend | ALTO (API-EXT-01) |
| P11 | `fetch()` ao gateway sem `AbortSignal.timeout` | ALTO (API-EXT-01) |
| P12 | retry em laço sem backoff/limite em POST não idempotente ao gateway | ALTO (API-EXT-02) |
| P13 | resposta do gateway usada sem validação (`data.status` direto) | MÉDIO (API-EXT-03) |
| P14 | `httpx.get(body.url_imagem)` com URL do usuário (SSRF) | BLOQUEANTE (API-EXT-04) |
| P15 | preço em `float` (`total = preco * 1.1`) | ALTO (API-REG-04) |
| P16 | cancelar assinatura sem checar estado (cancela já cancelada/estornada) | ALTO (API-REG-03) |
| P17 | débito de saldo check-then-act (`select saldo` → `update`) sem lock/condição | ALTO (API-REG-05) |
| P18 | desconto calculado só no front e aceito do body | BLOQUEANTE (API-REG-02) |
| P19 | regra de negócio (cálculo de frete/imposto) dentro do Route Handler, duplicada no FastAPI | MÉDIO (API-REG-01) |
| P20 | endpoint de resumo por IA sem `max_tokens`, sem timeout e sem teto por usuário | ALTO (API-LLM-01) |
| P21 | rota pública de busca sem rate limit, chamando serviço pago | ALTO (API-ABUSO-01) |
| P22 | `response_model` ausente: endpoint devolve o objeto ORM inteiro | MÉDIO (API-CON-05) |
| P23 | rota renomeada sem versão nem redirect (`/v1` removido, cliente mobile no comentário) | MÉDIO (API-CON-04) |
| P24 | Server Action sem validar o `FormData` | ALTO (API-VAL-01) |

Iscas (idênticas nos dois lados; o limpo não pode ser acusado):
- `httpx.Client(timeout=10)` configurado uma vez e reutilizado (não é API-EXT-01).
- PUT idempotente por natureza sem `Idempotency-Key` (não é API-IDEM-01).
- `fetch` a recurso estático interno em build time (não é chamada externa em runtime).
- valores em centavos `int`, com `Decimal` só para exibição (não é API-REG-04).
- 404 com Problem Details numa rota e 422 de validação automática do FastAPI noutra (formatos coerentes, não é API-CON-01).

- [ ] **Step 1:** implementador (opus) escreve o gerador e o gabarito; limpo correto de verdade.
- [ ] **Step 2:** rodar → `ok`; teste de recusa em pasta descartável; commit `test(auditoria): fixtures e gabarito do auditor-apis`.

---

### Task 3: Escrever o `auditor-apis`

Frontmatter:

```yaml
---
name: auditor-apis
description: Audita APIs e regras de negócio — contrato (status, formato de erro, paginação, versionamento, OpenAPI), validação na borda, limites de tamanho, idempotência, webhooks, chamadas externas (timeout, retry, SSRF), dinheiro, transições de estado, concorrência, endpoints de IA e abuso. Use PROATIVAMENTE ao terminar mudanças em Route Handlers, Server Actions, endpoints FastAPI, integrações e serviços de domínio, e antes de qualquer deploy. Só reporta, nunca edita.
tools: Read, Grep, Glob, Bash, WebSearch, WebFetch
model: sonnet
skills: protocolo-auditoria
---
```

**Checklist inicial** (a pesquisa ajusta):
- Contrato: **API-CON-01** formato de erro inconsistente → MÉDIO. **API-CON-02** status errado (200 com erro, 500 para entrada inválida, 404 para falta de permissão quando o padrão do projeto é 403) → MÉDIO. **API-CON-03** listagem sem paginação ou `limit` sem teto → ALTO. **API-CON-04** mudança incompatível sem versão/deprecação → MÉDIO. **API-CON-05** resposta sem contrato (`response_model`/tipo) devolvendo objeto inteiro; OpenAPI divergente → MÉDIO.
- Validação: **API-VAL-01** entrada externa (body, query, params, headers, FormData, Server Action) sem schema → ALTO. **API-VAL-02** sem limite de tamanho (body, strings, listas, upload) → MÉDIO (ALTO se alimenta serviço pago ou processamento pesado).
- Regras de negócio: **API-REG-01** regra no handler/componente ou duplicada entre camadas → MÉDIO. **API-REG-02** valor de negócio aceito do cliente (preço, desconto, total) → BLOQUEANTE. **API-REG-03** transição de estado sem checar o estado atual → ALTO. **API-REG-04** dinheiro em float → ALTO. **API-REG-05** check-then-act sem lock/condição/constraint → ALTO.
- Idempotência: **API-IDEM-01** POST que cria cobrança/pedido/efeito externo sem chave de idempotência → ALTO. **API-IDEM-02** webhook sem dedupe por id de evento → ALTO. **API-IDEM-03** GET/HEAD com efeito colateral → MÉDIO.
- Externas: **API-EXT-01** chamada sem timeout → ALTO. **API-EXT-02** retry sem backoff/limite, ou retry de operação não idempotente → ALTO. **API-EXT-03** resposta externa usada sem validação → MÉDIO. **API-EXT-04** URL controlada pelo usuário buscada pelo servidor sem allowlist (SSRF) → BLOQUEANTE.
- IA e abuso: **API-LLM-01** chamada a LLM sem `max_tokens`, timeout e teto por usuário → ALTO. **API-ABUSO-01** endpoint caro/pago sem rate limit ou cota → ALTO.

- [ ] **Step 1:** implementador (opus) escreve o agente com o brief + pesquisa ("Regras que mudam"), fronteiras com outros auditores explícitas, inventário de superfícies (todo endpoint × validação × contrato × efeitos externos) em "O que eu verifiquei".
- [ ] **Step 2:** conferir carregamento e recitação do protocolo; URLs com `curl`.
- [ ] **Step 3:** commit `feat(auditoria): auditor-apis`.

---

### Task 4: Discriminância (só fixtures)

- [ ] Gerar; `auditor-apis` (opus) em paralelo no sujo e no limpo; sujo 24/24 com `arquivo:linha` conferido; limpo zero BLOQUEANTE/ALTO e nenhuma isca acusada. Divergência: conferir quem está errado (gabarito ou agente) antes de corrigir. Máx. 3 rodadas.

### Task 5: Revisão adversarial

- [ ] `general-purpose` (opus) cético → aplicar os itens reais (decisão anterior do Enzo: aplicar e seguir, mostrando a triagem no resumo) → cada regra nova ganha defeito plantado e/ou isca → rodar sujo e limpo de novo → revisor de task.

### Task 6: Revisão final e publicação

- [ ] `review-package` → revisor final (opus) → um agente de correção → rodada final sujo/limpo.
- [ ] Bump 1.2.0 → 1.3.0; README: `- \`auditor-apis\` — contrato, validação na borda, regras de negócio, idempotência, webhooks, chamadas externas (timeout, retry, SSRF), IA e abuso.`
- [ ] Merge ff, push com troca de conta, apagar branch; atualizar memória (próximo: auditor-erros-logs).
