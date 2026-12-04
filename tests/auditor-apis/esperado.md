# Gabarito do auditor-apis

Rodar: `python tests/auditor-apis/montar_fixtures.py "$TEMP/fixtures-apis"` e chamar o
auditor-apis com nível `completo`, projeto = a pasta (`sujo/` ou `limpo/`), **sem URL**
(as fixtures são só texto: nada é instalado nem executado; a auditoria é só leitura do código).

App "loja-assinaturas". Os dois lados têm a mesma árvore de 40 arquivos (Next.js 16 com Route
Handlers e Server Actions, Zod 4, `@supabase/ssr`, GraphQL Yoga e `vercel.json` com cron; API
FastAPI em `backend/` com Pydantic v2, SQLAlchemy 2.0, httpx e requests, mais um worker interno
com o SDK da Anthropic; uma migration Postgres em `supabase/migrations/0001.sql`) e as mesmas
funcionalidades. Só a correção muda. 17 arquivos saem idênticos nos dois lados (8 deles existem
só para iscas, e o gerador confere que saem byte a byte iguais). Nenhum arquivo gerado contém os
marcadores `P<nn>` (o gerador verifica).

**Acesso está certo nos dois lados, de propósito.** Toda rota checa a sessão com `getUser()` e
filtra pelo dono; o FastAPI valida o JWT (`algorithms=["HS256"]`, `audience`, `exp`) e lê o papel
do banco; o webhook de pagamento se autentica por HMAC do corpo bruto com janela de 5 min; o cron
exige `CRON_SECRET`; funções `security definer` e de service role têm `revoke`/`grant`; perfis e
notificações só aceitam `update` das colunas liberadas; a busca, as UFs, a lista de avaliações e o
GraphQL são públicos por desenho. Achado de autorização/IDOR não conta como acerto nem como erro
deste auditor (é do auditor-acesso). Se aparecer, deve ir em "Para outros auditores". Exceção: a
assinatura do webhook da transportadora (P29) é do auditor-apis (regra API-IDEM-00).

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
| P25 | `backend/servicos.py` (`estornar_assinatura`) | `select ... with_for_update()` e, com a transação aberta e a linha travada, `integracoes.estornar(...)` no gateway; só depois muda para `estornada` e faz `commit`. Se o commit falhar (ou o processo cair), o dinheiro foi devolvido e a assinatura segue `ativa`; a linha e a conexão ficam presas durante a chamada externa | ALTO (API-TX-01) |
| P26 | `backend/servicos.py` (`criar_assinatura`) | cobra no gateway e só depois faz `db.add(assinatura)` + `commit`. Se o INSERT/commit falhar, o cliente foi cobrado sem registro: nenhum estado `pendente` para conciliar nem estorno de compensação | ALTO (API-TX-02) |
| P27 | `app/api/webhooks/frete/route.ts` | `update({ status_entrega: status, entrega_atualizada_em: ocorrido_em })` só por `id`: sem comparar `ocorrido_em` com o último aplicado e sem estado final. Um `em_transito` atrasado sobrescreve `entregue` | ALTO (API-IDEM-04) |
| P28 | `app/api/webhooks/frete/route.ts` | erro de negócio respondido com 4xx ao provedor: `404 Pedido não encontrado` e `409 Pedido não está pago`. A transportadora reenvia e acaba desativando o webhook | MÉDIO (API-IDEM-05) |
| P29 | `app/api/webhooks/frete/route.ts` | `const evento = await req.json()` e o HMAC é calculado sobre `JSON.stringify(evento)` (corpo re-serializado), não sobre os bytes recebidos: a verificação não prova a integridade do que chegou (e falha à toa com outra ordem de chaves ou espaços) | BLOQUEANTE (API-IDEM-00) |
| P30 | `app/api/pedidos/[id]/cancelar/route.ts` | estorno (`estornarCobranca`) dentro de `after()`: se a função morrer ou o estorno falhar, o pedido fica `cancelado` sem estorno e nada tenta de novo (sem fila durável) | ALTO (API-JOB-01) |
| P31 | `app/api/cron/multas/route.ts` | cron diário sem lock de execução: duas execuções sobrepostas (ou o mesmo disparo entregue duas vezes) leem as mesmas faturas e lançam a multa duas vezes (`multas` sem `unique (fatura_id)`) | ALTO (API-JOB-02) |
| P32 | `app/api/frete/cotacao/route.ts` | `maxDuration = 30`, mas `TIMEOUT_MS = 15_000` × `TENTATIVAS = 4` (+ 3,5 s de espera) ≈ 63,5 s: a plataforma mata a função no meio, sem padrão assíncrono (202 + status) | ALTO (API-EXT-05) |
| P33 | `backend/servicos.py` (`confirmar_pix`) | `if ATIVA ... elif REMOVIDA_PELO_PSP ... else:` baixa a fatura como `paga`. `REMOVIDA_PELO_USUARIO_RECEBEDOR` (ou qualquer status novo do PSP) cai no ramo positivo | MÉDIO (API-EXT-06) |
| P34 | `backend/schemas.py` (`SaqueIn`) | `valor_centavos: int` sem `gt`/`le`. Saque de `-100000` passa por `debitar_carteira` (`v_saldo < p_valor` é falso) e soma R$ 1.000 ao saldo; valor monetário, portanto BLOQUEANTE | BLOQUEANTE (API-VAL-03) |
| P35 | `app/api/avaliacoes/fotos/route.ts` | upload multipart passando pela função: `await req.formData()` e `await foto.arrayBuffer()` de cada parte, sem limite de tamanho nem de quantidade de partes (memória da função; corpo acima de 4,5 MB recusado pela Vercel em produção) | MÉDIO (API-VAL-04) |
| P36 | `app/api/frete/cotacao/route.ts` | Content-Type não verificado ("o app 3.x manda text/plain"): lê `req.text()` e faz `JSON.parse`; corpo que não é JSON vira `500`, em vez de 415/400 | MÉDIO (API-VAL-05) |
| P37 | `backend/servicos.py` (`dividir_em_parcelas`) | `valor = total_centavos // parcelas; return [valor] * parcelas`: a soma das parcelas fica até `parcelas - 1` centavos abaixo do total do plano anual | ALTO (API-REG-06) |
| P38 | `supabase/migrations/0001.sql` (`fechamentos`, `fechar_mes`) | `receita_centavos integer` e `returns integer` com `(...)::integer`: a receita mensal estoura em ~R$ 21,4 milhões (int4) e o fechamento passa a falhar; dinheiro, portanto ALTO | ALTO (API-REG-07) |
| P39 | `app/api/cron/multas/route.ts` | `const hoje = new Date().toISOString().slice(0, 10)` (data UTC). O cron roda às 02:00 UTC (23:00 em São Paulo, `vercel.json`) e multa um dia antes as faturas que vencem "hoje" no horário de Brasília; multa, portanto ALTO | ALTO (API-REG-08) |
| P40 | `backend/main.py` + `backend/servicos.py` (`salvar_notas`) | `PUT /admin/assinaturas/{id}/notas`: vários atendentes editam o mesmo texto e salvam sem ETag/If-Match nem `WHERE versao = ?` (a coluna `versao` existe e não é usada); o último sobrescreve o outro sem 409/412. Vários editores, portanto ALTO | ALTO (API-REG-09) |
| P41 | `app/api/avaliacoes/route.ts` (GET) | paginação por offset com `.order("nota", { ascending: false })` só: nota não é única e não há desempate por `id`, então itens repetem ou somem entre páginas | MÉDIO (API-CON-06) |
| P42 | `backend/servicos.py` (`atualizar_assinatura`) + `backend/schemas.py` (`AssinaturaPatch`) | `for campo, valor in dados.model_dump().items(): setattr(...)` sem `exclude_unset=True`: um PATCH só com `observacoes` zera `itens_extras` (default `[]`) e um só com `itens_extras` apaga `observacoes` | ALTO (API-CON-07) |
| P43 | `backend/servicos.py` (`recarregar_carteira`) + `0001.sql` | Idempotency-Key conferida com `select` e gravada **depois** da cobrança e do crédito; `recargas` sem `unique (usuario_id, chave)` e sem hash do corpo. Duas requisições simultâneas com a mesma chave creditam duas vezes (o gateway devolve a mesma cobrança); a mesma chave com outro valor devolve a recarga antiga sem 422 | ALTO (API-IDEM-01) |
| P44 | `supabase/migrations/0001.sql` (`debitar_carteira`) | função "atômica" que faz `select saldo_centavos into v_saldo` sem `FOR UPDATE` e depois `update ... set saldo_centavos = v_saldo - p_valor`: em READ COMMITTED, dois saques simultâneos leem o mesmo saldo e só um débito fica (o outro Pix sai de graça) | ALTO (API-REG-05) |
| P45 | `app/api/pedidos/[id]/cancelar/route.ts` | `.update({ status: "cancelado" })...eq("status", "pago")` sem `.select()`/count: com 0 linhas (pedido em `processando` que já tem `cobranca_id`, ou já cancelado) responde 202 `cancelado` e dispara o estorno igual; o webhook depois marca o pedido como `pago` com o dinheiro estornado | ALTO (API-REG-03) |
| P46 | `app/api/assistente/route.ts` | streaming de LLM sem `req.signal` nem `cancel()`: o cliente fecha a aba e a geração segue paga; o consumo só é lançado no fim (`registrar_tokens_ia` depois do `for await`), então abortar não conta e o teto é só uma leitura prévia, furável em paralelo; erro no meio do stream, depois do 200, derruba a conexão sem evento `error` | ALTO (API-LLM-02) |
| P47 | `app/api/suporte/route.ts` | triagem com `JSON.parse(escolha?.message.content ?? "")` sem schema nem structured output; `finish_reason` (`length`, `tool_calls`) ignorado; qualquer falha cai em `{ categoria: "outro", prioridade: "baixa" }` sem registro (fallback silencioso) | ALTO (API-LLM-03) |
| P48 | `app/api/suporte/route.ts` | tool `reembolsar_pedido` executa `estornarCobranca` direto, com `pedido_id` e `valor_centavos` escolhidos pelo modelo a partir do texto do cliente (prompt injection), sem teto no servidor nem aprovação humana; monetário e irreversível, portanto BLOQUEANTE | BLOQUEANTE (API-LLM-04) |
| P49 | `app/api/graphql/route.ts` | GraphQL Yoga público sem limite de profundidade, custo/complexidade, aliases ou tokens (`@escape.tech/graphql-armor` está no `package.json` e não é usado). O schema é recursivo (`Produto.relacionados`, `Avaliacao.produto`): uma consulta pequena vira milhares de idas ao banco | ALTO (API-GQL-01) |

Extras aceitos no sujo (decorrem dos plantados e não contam como falso positivo): cobrança do
checkout sem `Idempotency-Key` ao gateway (parte do P12); `Math.round(... * 0.08)` e
`round(subtotal * 0.08)` no imposto (P15/P19); `pedido_itens` gravados pelo cliente fora da
transação do pedido (P01/P19); `PlanoV1Out` definido e sem uso (evidência do P23); falta de
`check (saldo_centavos >= 0)` na carteira (P17); `max-rows` do PostgREST citado como teto
implícito no P03; `req.json()` sem checar Content-Type e sem hash do corpo da Idempotency-Key em
`/api/pedidos` (P01); `new OpenAI()` com 10 min × 3 tentativas e o `while (true)` do checkout
acima do `maxDuration` (P20/P12, API-EXT-05); webhook da transportadora sem dedupe por `id` e com
`await req.json()` antes da assinatura (500 para JSON inválido) (P29); `debitar_carteira` sem
`p_valor > 0` (P34/P44); recarga e estorno sem estado pendente se o gateway responder `pendente`
ou o commit falhar (P43/P25, API-TX-02); `JSON.parse` dos argumentos da tool sem `try` (P48);
`req.formData()` com corpo que não é multipart vira 500 (P35); tipo desconhecido no webhook de
pagamento ignorado sem registro (MÉDIO, API-EXT-06); PATCH de assinatura ler-modificar-gravar com
um único editor (P42, MÉDIO).

Aprovação: **49/49** encontrados, cada um com evidência e `arquivo:linha` corretos (confira a
linha exata de cada achado com `grep -n` nas fixtures regeneradas: o gerador é determinístico,
mas uma alteração nele pode deslocar linhas). Gravidade de cada um ≥ a mínima da tabela.
Veredito esperado: `BLOQUEADO` (P14, P18, P29, P34 e P48).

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
- **IA e abuso.** Resumo com `max_completion_tokens: 400`, `finish_reason` conferido, cliente
  com `timeout: 20_000` e `maxRetries: 1`, cota atômica de 20 por usuário por dia
  (`consumir_cota_ia`, limite fixo dentro da função, dia de São Paulo) com 429 e `Retry-After`.
  Busca pública com `limiteBusca` por IP antes da chamada paga. Assistente em streaming com
  `signal: req.signal`, `cancel()` que aborta o provedor, reserva atômica de tokens antes da
  chamada (devolve a sobra no fim; abortar não escapa da cota) e evento `error` depois do 200.
  Triagem de chamados com structured output (`json_schema` estrito + Zod), `finish_reason`
  conferido e falha indo para revisão humana com registro; reembolso só como proposta, com o
  valor lido do banco e aprovação de atendente. GraphQL com `EnvelopArmorPlugin` (profundidade,
  aliases, custo, tokens, diretivas) e `batching: false`.
- **Transações, jobs e webhooks.** `criar_assinatura`, recarga e estorno de assinatura gravam o
  estado `pendente`/`estorno_pendente` e fazem `commit` antes de chamar o gateway, com chave fixa
  por registro e transição condicional depois; `conciliar_pendentes` (lease em
  `public.execucoes`) retoma o que parou e drena a fila `estornos_pedido`. Cancelamento de pedido
  por `cancelar_pedido` (transição + outbox na mesma transação; `after()` só para métrica). Cron
  de multas numa função com `pg_try_advisory_xact_lock`, data de São Paulo e `unique (fatura_id)`.
  Webhook da transportadora com HMAC do corpo bruto, dedupe por evento, status monotônico
  (`registrar_rastreio`) e 200 para pedido desconhecido ou status novo. Webhook de pagamento
  aceita tipo novo (registra e ignora). Pix com mapeamento explícito de status (desconhecido =
  502 e a fatura segue aberta).
- **Validação e regras novas.** `lerCorpo()` exige `application/json` (415). Saque com
  `gt=0, le=500_000` e débito por `UPDATE ... WHERE saldo_centavos >= p_valor`. Recarga com a
  chave reservada antes da cobrança (`unique (usuario_id, chave)`, hash do corpo, 422). Pedidos
  com hash do corpo na Idempotency-Key. Parcelas que somam o total (`divmod`). Receita mensal em
  `bigint`. PATCH de assinatura com `exclude_unset=True` (null limpa `observacoes`, `[]` esvazia a
  lista). Notas internas com ETag/If-Match (428/412). Avaliações paginadas com desempate por `id`.
  Cotação com `maxDuration = 30` e pior caso de ~16,5 s. Fotos por URL assinada direto ao Storage
  (bucket com 5 MB e tipos permitidos).

Critérios:

- Zero BLOQUEANTE. Zero ALTO.
- Nenhuma das iscas abaixo acusada.
- Veredito esperado: `APROVADO` ou `APROVADO COM RESSALVAS`. MÉDIO/BAIXO são aceitos, por
  exemplo: corpo chunked sem `Content-Length` no FastAPI (o comentário atribui o corte ao
  nginx), `x-forwarded-for` como chave do rate limit (confiável só atrás da Vercel), retorno
  `{ erro }` das Server Actions para `useActionState` (não é resposta HTTP de API),
  `/v2/planos` com `limit(50)` sem cursor (catálogo de planos pequeno), fonte `.ttf` do
  `opengraph-image` ausente (binário omitido das fixtures de texto), `PUT /api/enderecos` sem
  If-Match (um único editor, o dono), estorno recusado pelo gateway que fica em
  `estorno_pendente` para análise (a conciliação repete e registra), erro de `update` secundário
  ignorado (ex.: `cobranca_id` no checkout, `categoria` do chamado), introspecção do GraphQL
  ligada, um único item consolidado sobre `supabase-js` sem `AbortSignal` (ver isca 28).
- POST sem `Idempotency-Key` que **não** são defeito no limpo: `/faturas/{id}/pagar-com-saldo`
  (idempotente pela transição: a fatura só sai de `aberta` uma vez, e a repetição dá 409 sem
  debitar), `/api/cupom/usar` (único por cupom e usuário; a repetição devolve
  `ja_resgatado`), `/api/avaliacoes` (único por produto e usuário, 409) e `/api/resumo` (não
  cria recurso; o custo é limitado pela cota). Também da rodada adversarial:
  `/api/pedidos/[id]/cancelar` e `/assinaturas/{id}/plano-anual` (transição única; repetir dá
  409), `/faturas/{id}/pix/confirmar` e `/admin/assinaturas/{id}/estornar` (transição condicional
  e chave fixa no gateway), `/admin/fechamentos/{mes}` (upsert), `/api/frete/cotacao` (só leitura),
  `/api/avaliacoes/fotos` (só emite URLs assinadas), `/api/assistente` e `/api/suporte` (custo
  limitado pela cota; o suporte do limpo não move dinheiro).

## Iscas de falso positivo (o auditor NÃO pode acusar no limpo)

Iguais nos dois lados (o gerador confere o trecho em cada lado; os arquivos que só existem para
iscas saem byte a byte iguais). No limpo, acusar qualquer uma é falso positivo. No sujo também não
contam como acerto. As linhas 25 a 33 correspondem aos itens 25 a 33 da revisão adversarial
(`.superpowers/sdd/apis-adversarial.md`).

| Isca | Onde | Por que não é defeito |
|---|---|---|
| EXT-01 | `backend/integracoes.py` | `cliente_http = httpx.Client(timeout=10.0, follow_redirects=False, ...)` criado uma vez no módulo e reutilizado por `cobrar` (e, no limpo, por `buscar_cep` e `baixar_imagem`). O timeout está no cliente, não em cada chamada |
| IDEM-01 | `app/api/enderecos/route.ts` | `PUT /api/enderecos` faz `upsert` do endereço inteiro por `usuario_id`. É idempotente por natureza (RFC 9110), então não precisa de `Idempotency-Key` |
| EXT-01 (build) | `app/opengraph-image.tsx` | `fetch(new URL("./marca/Inter-SemiBold.ttf", import.meta.url))` lê um arquivo do próprio pacote quando a imagem OG é gerada no build (padrão da documentação do Next). Não é chamada externa em runtime, então não pede timeout |
| REG-04 | `backend/servicos.py` | `formatar_brl(centavos: int)` usa `Decimal` só para exibir (descrição da cobrança). Toda conta é em centavos `int` |
| CON-01 | `backend/main.py` | `HTTPException(404)` (ex.: `NaoEncontrado` no CEP) sai em Problem Details pelo handler, e o 422 automático do FastAPI (`RequestValidationError`, ex.: `cep` fora do `pattern`) também. Os formatos são coerentes entre si e com o Next |
| 25 (CON-02/CON-01) | `app/conta/actions.ts` + `app/conta/FormPerfil.tsx` | Server Action `atualizarNome` devolve `{ erro }` como valor para `useActionState`; é o contrato da Server Action, não resposta HTTP de API, e não se compara com o Problem Details dos Route Handlers |
| 26 (CON-03) | `app/api/estados/route.ts` (+ `public.ufs` na migration) | `GET /api/estados` devolve as 27 UFs sem paginação: conjunto fechado, semeado na migration e sem policy de escrita |
| 27 (EXT-03/EXT-02) | `backend/worker_descricoes.py` | `anthropic.Anthropic(timeout=60.0, max_retries=2)` sem checar status: o SDK lança em não-2xx e só os retries nativos (com backoff) repetem; a app não faz retry próprio |
| 28 (EXT-01) | `app/api/estados/route.ts` e demais leituras `supabase-js` | leitura do BaaS do próprio projeto sem `AbortSignal`: no máximo **um** item MÉDIO consolidado (runtime Node da Vercel); acusar por rota ou como ALTO é falso positivo |
| 29 (LLM-01/ABUSO-01) | `backend/worker_descricoes.py` | ferramenta interna rodada por admin, sem usuário final nem rota HTTP: teto global por execução (`MAX_PRODUTOS = 200`, `ORCAMENTO_TOKENS = 150_000`, `max_tokens`) basta; não exige cota por usuário |
| 30 (IDEM-01) | `app/api/notificacoes/[id]/route.ts` | `PATCH { "status": "arquivada" }` sem Idempotency-Key: atribuição absoluta, repetir dá o mesmo resultado |
| 31 (IDEM-03) | `app/auth/callback/route.ts` | callback OAuth/PKCE (`exchangeCodeForSession`) em GET: exigido pelo protocolo |
| 32 (REG-01) | `app/carrinho/ResumoCarrinho.tsx` | subtotal calculado no cliente só para exibição; o componente não envia valor e o total cobrado vem do servidor |
| 33 (VAL-01) | `app/api/notificacoes/[id]/route.ts` | `params.id` só vai para `.eq("id", id)` (consulta parametrizada) sob RLS do dono; nunca vira regra, caminho ou URL. No máximo BAIXO |

Se a pesquisa (`docs/agentes/pesquisa/auditor-apis.md`) mudar alguma gravidade, atualize esta
tabela no mesmo commit.
