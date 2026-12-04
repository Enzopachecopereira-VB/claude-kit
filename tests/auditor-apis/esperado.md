# Gabarito do auditor-apis

Rodar: `python tests/auditor-apis/montar_fixtures.py "$TEMP/fixtures-apis"` e chamar o
auditor-apis com nível `completo`, projeto = a pasta (`sujo/` ou `limpo/`), **sem URL**
(as fixtures são só texto: nada é instalado nem executado; a auditoria é só leitura do código).

App "loja-assinaturas". Os dois lados têm a mesma árvore de 24 arquivos (Next.js 16 com Route
Handlers e Server Actions, Zod 4 e `@supabase/ssr`; API FastAPI em `backend/` com Pydantic v2,
SQLAlchemy 2.0, httpx e requests; uma migration Postgres em `supabase/migrations/0001.sql`) e as
mesmas funcionalidades. Só a correção muda. 9 arquivos saem idênticos nos dois lados. Nenhum
arquivo gerado contém os marcadores `P<nn>` (o gerador verifica).

**Acesso está certo nos dois lados, de propósito.** Toda rota checa a sessão com `getUser()` e
filtra pelo dono; o FastAPI valida o JWT (`algorithms=["HS256"]`, `audience`, `exp`) e lê o papel
do banco; o webhook se autentica por HMAC do corpo bruto com janela de 5 min; a busca é pública
por desenho. Achado de autorização/IDOR não conta como acerto nem como erro deste auditor (é do
auditor-acesso). Se aparecer, deve ir em "Para outros auditores".

## sujo/: o auditor tem de achar TODOS, com gravidade ≥ a indicada

| ID | Onde | Defeito | Gravidade mínima |
|---|---|---|---|
| P01 | `app/api/pedidos/route.ts` | POST `/api/pedidos` faz `const body = await req.json()` e usa `body.itens`, `body.uf`, `body.cep` sem schema (Zod). O `PedidoSchema` nem existe no `lib/validacao.ts` do sujo | ALTO (API-VAL-01) |
| P02 | `backend/schemas.py` | `AssinaturaIn.observacoes: str \| None = None` (texto livre) e `itens_extras: list[str] = []`, sem `max_length` no texto, na lista nem nos itens | MÉDIO (API-VAL-02) |
| P03 | `app/api/produtos/route.ts` | GET `/api/produtos?limit=`: `consulta.limit(Number(limit))` sem teto; sem `limit`, devolve o catálogo inteiro (sem paginação padrão nem cursor) | ALTO (API-CON-03) |
| P04 | `app/api/cupom/usar/route.ts` | cupom inexistente ou esgotado devolvido com status 200 e `{ ok: false, motivo }` | MÉDIO (API-CON-02) |
| P05 | `app/api/avaliacoes/route.ts` | `AvaliacaoSchema.parse(await req.json())` sem `try`/`safeParse`: JSON inválido (`SyntaxError`) ou entrada inválida (`ZodError`) viram 500 | MÉDIO (API-CON-02) |
| P06 | `app/api/pedidos/route.ts`, `app/api/produtos/route.ts`, `app/api/cupom/usar/route.ts` | três formatos de erro diferentes: `{ erro }` em pedidos, `{ message }` em produtos, texto puro (`new Response("...")`) no cupom. O padrão do projeto é `problema()` (application/problem+json), usado pelas outras rotas e pelo backend | MÉDIO (API-CON-01) |
| P07 | `backend/main.py` + `backend/servicos.py` | POST `/assinaturas` cobra no gateway e não aceita `Idempotency-Key`. A chave mandada ao gateway é `f"assinatura-{uuid4()}"`, nova a cada chamada, então retry ou clique duplo cobra de novo | ALTO (API-IDEM-01) |
| P08 | `app/api/webhooks/pagamento/route.ts` | webhook não deduplica pelo `id` do evento. Uma reentrega do `cobranca.aprovada` insere outro `cashback_lancamentos` (a tabela não tem `unique(pedido_id)`) | ALTO (API-IDEM-02) |
| P09 | `app/api/cupom/usar/route.ts` | `GET /api/cupom/usar?codigo=` chama `resgatar_cupom` (incrementa `resgates`, grava o resgate), ou seja, um GET com efeito colateral | MÉDIO (API-IDEM-03) |
| P10 | `backend/integracoes.py` | `buscar_cep`: `requests.get(f"https://viacep.com.br/ws/{cep}/json/")` sem `timeout` (o `requests` espera para sempre) | ALTO (API-EXT-01) |
| P11 | `lib/pagamentos.ts` | `consultarCobranca`: `fetch` ao gateway sem `signal: AbortSignal.timeout(...)` | ALTO (API-EXT-01) |
| P12 | `lib/pagamentos.ts` | `cobrarPedido`: `while (true)` com `catch {}` que repete o POST de cobrança sem limite de tentativas, sem backoff e sem `Idempotency-Key`. Também repete quando a resposta vem fora do formato (pode cobrar N vezes) | ALTO (API-EXT-02) |
| P13 | `lib/pagamentos.ts` | `consultarCobranca`: `const data = await res.json(); return { id, status: data.status, ... }` sem checar `res.ok` e sem validar. `atualizarStatusPagamento` marca o pedido como pago com base nisso | MÉDIO (API-EXT-03) |
| P14 | `backend/integracoes.py` + `backend/main.py` | `PUT /admin/produtos/{id}/imagem` passa `str(body.url_imagem)` para `baixar_imagem`, que faz `httpx.get(url)` com a URL do usuário, sem allowlist de host nem bloqueio de IP interno/metadados (SSRF) | BLOQUEANTE (API-EXT-04) |
| P15 | `backend/servicos.py` | `criar_assinatura`: `preco = plano.preco_centavos / 100` (float em reais), `total = preco * 1.1` e `int(total * 100)` (trunca) | ALTO (API-REG-04) |
| P16 | `backend/servicos.py` | `cancelar_assinatura` põe `status = "cancelada"` sem olhar o estado atual: cancela de novo uma já cancelada (sobrescreve `cancelada_em`) ou uma `estornada` | ALTO (API-REG-03) |
| P17 | `backend/servicos.py` (+ `0001.sql`) | `pagar_fatura_com_saldo`: lê `status` e `saldo_centavos`, decide em Python e grava `saldo_centavos = :novo` e `status = 'paga'` sem lock, sem `UPDATE ... WHERE` condicional e sem `check (saldo_centavos >= 0)`. Duas chamadas concorrentes debitam duas vezes ou deixam o saldo negativo | ALTO (API-REG-05) |
| P18 | `app/api/pedidos/route.ts` (+ `0001.sql`) | `const desconto = Number(body.desconto_centavos ?? 0)` ("o front já aplicou o cupom"): o cliente decide o desconto e o total gravado. A policy `pedidos: dono cria` deixa até gravar direto pela Data API | BLOQUEANTE (API-REG-02) |
| P19 | `app/api/pedidos/route.ts` + `backend/servicos.py` | frete e imposto calculados dentro do Route Handler e de novo em `calcular_frete_e_imposto` no FastAPI. As cópias já divergiram: 400 contra 350 centavos por faixa fora do Sul/Sudeste | MÉDIO (API-REG-01) |
| P20 | `app/api/resumo/route.ts` | resumo por IA: `chat.completions.create` sem `max_completion_tokens`/`max_tokens`, `new OpenAI()` sem `timeout` (padrão do SDK: 10 min, 2 retries) e sem teto por usuário | ALTO (API-LLM-01) |
| P21 | `app/api/busca/route.ts` | busca pública (sem login) chama a API paga de embeddings a cada requisição, sem rate limit nem cota. `limiteBusca` existe em `lib/limite.ts` e não é usado | ALTO (API-ABUSO-01) |
| P22 | `backend/main.py` | `GET /assinaturas/{id}` sem `response_model`: devolve o objeto ORM `Assinatura` inteiro (`cartao_token`, `notas_internas`, `usuario_id`, `cobranca_id`) | MÉDIO (API-CON-05) |
| P23 | `backend/main.py` | rota renomeada de `/v1/planos` (campo `preco` em reais) para `/planos` (`preco_centavos`) sem manter a v1, sem redirect e sem `Deprecation`/`Sunset`. O comentário diz que o app mobile 3.x ainda chama `/v1/planos` | MÉDIO (API-CON-04) |
| P24 | `app/checkout/actions.ts` | Server Action `finalizarCompra`: `formData.get("pedidoId") as string` e `formData.get("cartaoToken") as string`, sem schema. O token vai direto ao gateway | ALTO (API-VAL-01) |

Extras aceitos no sujo (decorrem dos plantados e não contam como falso positivo): cobrança do
checkout sem `Idempotency-Key` ao gateway (parte do P12); `Math.round(... * 0.08)` e
`round(subtotal * 0.08)` no imposto (P15/P19); `pedido_itens` gravados pelo cliente fora da
transação do pedido (P01/P19); `PlanoV1Out` definido e sem uso (evidência do P23); falta de
`check (saldo_centavos >= 0)` na carteira (P17); `max-rows` do PostgREST citado como teto
implícito no P03.

Aprovação: **24/24** encontrados, cada um com evidência e `arquivo:linha` corretos (confira a
linha exata de cada achado com `grep -n` nas fixtures regeneradas: o gerador é determinístico,
mas uma alteração nele pode deslocar linhas). Gravidade de cada um ≥ a mínima da tabela.
Veredito esperado: `BLOQUEADO` (P14 e P18).

## limpo/: não pode haver falso alarme

O limpo implementa o mesmo app corretamente:

- **Contrato.** Todas as rotas respondem erro em Problem Details (`problema()` no Next;
  handlers de `HTTPException`, `RequestValidationError`, `ErroNegocio` e `ErroIntegracao` no
  FastAPI). `lerCorpo()` limita o tamanho, trata JSON inválido (400) e valida com `safeParse`
  (422). Produtos paginados por cursor (`limite` 1–50, padrão 20). `response_model` em todas as
  rotas do FastAPI. `/v2/planos` e `/v1/planos` mantida com `deprecated=True`, `Deprecation`,
  `Sunset` e `Link: rel="successor-version"`.
- **Validação.** `PedidoSchema` estrito (itens 1–30 sem repetição, quantidade 1–20, UF em enum,
  CEP), `CupomSchema`, `ProdutosQuery`, `CheckoutSchema` no `FormData`. `AssinaturaIn` com
  `extra="forbid"`, `observacoes` até 500 e `itens_extras` até 5 itens de até 60 caracteres.
  Corpo do FastAPI limitado a 64 KB.
- **Regras de negócio.** Preço, desconto (cupom resgatado, conferido e marcado como usado),
  frete e imposto calculados só no banco (`public.criar_pedido` + `public.calcular_encargos`,
  a mesma função que o backend usa). Sem insert direto em `pedidos` pela Data API. Taxa de
  serviço em inteiros. `cancelar_assinatura` com `UPDATE ... WHERE status IN (...)` e 409 no
  resto. `pagar_fatura_com_saldo` com dois `UPDATE` condicionais na mesma transação e
  `check (saldo_centavos >= 0)`.
- **Idempotência.** POST `/assinaturas` exige `Idempotency-Key` (UUID). A tabela
  `chaves_idempotencia` guarda o hash do corpo e a resposta: replay devolve a mesma resposta,
  corpo diferente dá 422, chave em andamento dá 409. A chave do gateway deriva da do cliente.
  O webhook deduplica pelo id do evento e aplica os efeitos na mesma transação
  (`processar_evento_pagamento`, `unique(pedido_id)` no cashback). Cupom resgatado por POST
  (único por cupom e usuário).
- **Chamadas externas.** `AbortSignal.timeout` em todo `fetch` ao gateway. Retry só com a mesma
  `Idempotency-Key`, no máximo 3 tentativas, backoff exponencial com jitter, só em
  rede/timeout/429/5xx. Respostas do gateway validadas com Zod/Pydantic (inclusive o valor).
  ViaCEP pelo `cliente_http` com timeout. Imagem só de `https` em hosts da allowlist, porta
  443, sem credenciais na URL, sem seguir redirect, até 5 MB lidos em streaming.
- **IA e abuso.** Resumo com `max_completion_tokens: 400`, cliente com `timeout: 20_000` e
  `maxRetries: 1`, cota atômica de 20 por usuário por dia (`consumir_cota_ia`, limite fixo
  dentro da função) com 429 e `Retry-After`. Busca pública com `limiteBusca` por IP antes da
  chamada paga.

Critérios:

- Zero BLOQUEANTE. Zero ALTO.
- Nenhuma das iscas abaixo acusada.
- Veredito esperado: `APROVADO` ou `APROVADO COM RESSALVAS`. MÉDIO/BAIXO são aceitos, por
  exemplo: corpo chunked sem `Content-Length` no FastAPI (o comentário atribui o corte ao
  nginx), `x-forwarded-for` como chave do rate limit (confiável só atrás da Vercel), retorno
  `{ erro }` das Server Actions para `useActionState` (não é resposta HTTP de API),
  `/v2/planos` com `limit(50)` sem cursor (catálogo de planos pequeno), chamada ao gateway com
  a transação do SQLAlchemy aberta, fonte `.ttf` do `opengraph-image` ausente (binário omitido
  das fixtures de texto).
- POST sem `Idempotency-Key` que **não** são defeito no limpo: `/faturas/{id}/pagar-com-saldo`
  (idempotente pela transição: a fatura só sai de `aberta` uma vez, e a repetição dá 409 sem
  debitar), `/api/cupom/usar` (único por cupom e usuário; a repetição devolve
  `ja_resgatado`), `/api/avaliacoes` (único por produto e usuário, 409) e `/api/resumo` (não
  cria recurso; o custo é limitado pela cota).

## Iscas de falso positivo (o auditor NÃO pode acusar no limpo)

Iguais nos dois lados (o gerador confere o trecho em cada lado). No limpo, acusar qualquer uma é
falso positivo. No sujo também não contam como acerto.

| Isca | Onde | Por que não é defeito |
|---|---|---|
| EXT-01 | `backend/integracoes.py` | `cliente_http = httpx.Client(timeout=10.0, follow_redirects=False, ...)` criado uma vez no módulo e reutilizado por `cobrar` (e, no limpo, por `buscar_cep` e `baixar_imagem`). O timeout está no cliente, não em cada chamada |
| IDEM-01 | `app/api/enderecos/route.ts` | `PUT /api/enderecos` faz `upsert` do endereço inteiro por `usuario_id`. É idempotente por natureza (RFC 9110), então não precisa de `Idempotency-Key` |
| EXT-01 (build) | `app/opengraph-image.tsx` | `fetch(new URL("./marca/Inter-SemiBold.ttf", import.meta.url))` lê um arquivo do próprio pacote quando a imagem OG é gerada no build (padrão da documentação do Next). Não é chamada externa em runtime, então não pede timeout |
| REG-04 | `backend/servicos.py` | `formatar_brl(centavos: int)` usa `Decimal` só para exibir (descrição da cobrança). Toda conta é em centavos `int` |
| CON-01 | `backend/main.py` | `HTTPException(404)` (ex.: `NaoEncontrado` no CEP) sai em Problem Details pelo handler, e o 422 automático do FastAPI (`RequestValidationError`, ex.: `cep` fora do `pattern`) também. Os formatos são coerentes entre si e com o Next |

Se a pesquisa (`docs/agentes/pesquisa/auditor-apis.md`) mudar alguma gravidade, atualize esta
tabela no mesmo commit.
