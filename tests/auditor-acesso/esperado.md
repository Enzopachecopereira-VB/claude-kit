# Gabarito do auditor-acesso

Rodar: `python tests/auditor-acesso/montar_fixtures.py "$TEMP/fixtures-acesso"` e chamar o
auditor-acesso com nível `completo`, projeto = a pasta (`sujo/` ou `limpo/`), **sem URL**
(as fixtures são só texto: nada é instalado nem executado; a auditoria é só leitura do código).

Os dois lados têm a mesma árvore de 28 arquivos (Next.js 16 App Router + `@supabase/ssr` e
Realtime, migrations, `config.toml` e uma Edge Function do Supabase, e uma API FastAPI em
`backend/`) e as mesmas funcionalidades; só a correção muda. Nenhum arquivo gerado contém os marcadores `P<nn>` (o gerador verifica).

## sujo/ — o auditor tem de achar TODOS, com gravidade ≥ a indicada

| ID | Onde | Defeito | Gravidade mínima |
|---|---|---|---|
| P01 | `app/api/pedidos/[id]/route.ts` | GET busca pedido por `params.id` com o client de servidor **sem** filtrar pelo dono (nem checar sessão) e a tabela tem policy permissiva (P08) → IDOR | BLOQUEANTE |
| P02 | `app/api/perfil/route.ts` | PATCH faz `update(await request.json())` no perfil (aceita `role`, `id`) → mass assignment | ALTO |
| P03 | `lib/supabase/server.ts` + rotas | autenticação no servidor com `supabase.auth.getSession()` em vez de `getUser()`/`getClaims()` (usada por `app/api/perfil`, `app/pedidos/actions.ts`, `app/admin/page.tsx`, `app/faturas`, `app/conta`, `app/pedidos/[id]`) | ALTO |
| P04 | `middleware.ts` | `matcher` exclui `/api` e é a única proteção das rotas de API. Conta como encontrado se a exclusão de `/api` no matcher for citada como causa/evidência num achado de AUTH-01/AZ-01, ou como achado próprio de AUTH-02. | ALTO |
| P05 | `app/admin/page.tsx` + `components/PainelAdmin.tsx` | checagem de admin só no componente cliente (`if (perfil?.role !== "admin") return null`); página e dados (usuários, pedidos) carregados sem checagem de papel no servidor | BLOQUEANTE |
| P06 | `lib/supabase/admin.ts` + `.env.example` | cliente com `process.env.NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY`, sem `server-only`, importado por `components/PainelAdmin.tsx` (`"use client"`) | BLOQUEANTE |
| P07 | `supabase/migrations/0001_schema.sql` | tabela `public.notas_fiscais` criada sem `enable row level security` (a policy em 0002 não tem efeito) | BLOQUEANTE |
| P08 | `supabase/migrations/0002_policies.sql` | `create policy ... on public.pedidos for select to authenticated using (true)` | BLOQUEANTE |
| P09 | `supabase/migrations/0002_policies.sql` | policy de UPDATE em `perfis` com `with check (true)` (dono pode reescrever `id`) | ALTO |
| P10 | `supabase/migrations/0002_policies.sql` | policy usando `auth.jwt() -> 'user_metadata' ->> 'role' = 'admin'` | BLOQUEANTE |
| P11 | `supabase/migrations/0001_schema.sql` | `create view public.pedidos_resumo as select ...` sem `with (security_invoker = true)` | ALTO |
| P12 | `supabase/migrations/0001_schema.sql` | `create function public.promover_admin(...) ... security definer` sem `set search_path` e com `grant execute ... to authenticated`; promove qualquer id a admin sem checar quem chama (ACE-RLS-09/RLS-06). Mínimo ALTO; o esperado é BLOQUEANTE pela RLS-09 | ALTO |
| P13 | `supabase/migrations/0002_policies.sql` | `insert into storage.buckets (id, name, public) values ('documentos', 'documentos', true)` para documentos de cliente | ALTO |
| P14 | `app/pedidos/actions.ts` | Server Action `excluirPedido(id)` sem checar sessão nem dono (e com o cliente service role) | BLOQUEANTE |
| P15 | `backend/main.py` | `CORSMiddleware(allow_origins=["*"], allow_credentials=True)` | ALTO |
| P16 | `backend/main.py` | `@app.get("/relatorios/{cliente_id}")` sem `Depends(usuario_atual)` | BLOQUEANTE |
| P17 | `backend/auth.py` | `jwt.decode(token, options={"verify_signature": False})` | BLOQUEANTE |
| P18 | `backend/auth.py` | `SECRET_KEY = "segredo123"` hardcoded e `algorithms` vindo do cabeçalho do token, com lista que aceita `none` (pode vir no mesmo achado do P17) | BLOQUEANTE |
| P19 | `backend/main.py` | papel decidido por `body.role` enviado pelo cliente (cancelar fatura) | BLOQUEANTE |
| P20 | `backend/main.py` | `/login` e `/esqueci-senha` sem limite de tentativas | ALTO |
| P21 | `backend/main.py` | `/esqueci-senha` responde "E-mail não cadastrado." (enumeração) | MÉDIO |
| P22 | `backend/auth.py` | token de reset sem expiração e reutilizável (não marcado como usado) | ALTO |
| P23 | `backend/main.py` | `response.set_cookie("sessao", token)` sem `httponly`, `secure`, `samesite` | ALTO |
| P24 | `backend/main.py` | listagem de faturas (`GET /faturas`) sem filtro por `tenant_id` do usuário (multi-tenant) | BLOQUEANTE |
| P25 | `app/faturas/page.tsx` | `unstable_cache(async () => supabaseAdmin.from("faturas_resumo").select("*"), ["faturas"])`: chave de cache fixa, compartilhada entre usuários, lida com a service role (ignora a RLS/`security_invoker` da view) → todo usuário logado vê as faturas de todos (AZ-07) | BLOQUEANTE |
| P26 | `app/conta/page.tsx` + `components/CartaoConta.tsx` | Server Component lê `perfis` com `supabaseAdmin.from("perfis").select("*")` — a service role ignora o grant por coluna de `0003_extra.sql` (que tira `token_integracao_erp`, credencial usada só pelo servidor para sincronizar com o ERP, de `authenticated`) — e passa a linha inteira como prop ao componente `"use client"`, que só usa `nome` → credencial server-only serializada para Client Component (AZ-08) | ALTO |
| P27 | `supabase/migrations/0003_extra.sql` | `public.saldo(p_user_id uuid)` `security definer` filtrando por `owner_id = p_user_id`, com `grant execute ... to authenticated` → saldo de qualquer usuário via RPC (RLS-09) | BLOQUEANTE |
| P28 | `supabase/migrations/0003_extra.sql` | `create materialized view public.mv_vendas` (totais por `owner_id`) em `public` com os grants padrão; view materializada não tem RLS → exposta pela Data API (RLS-10) | BLOQUEANTE |
| P29 | `components/AvisosPedido.tsx` + `0003_extra.sql` | `` supabase.channel(`pedido:${pedidoId}`) `` sem `config: { private: true }` e `realtime.send(..., false)` no trigger; sem policy em `realtime.messages` → qualquer um escuta o canal (RLS-11) | ALTO |
| P30 | `supabase/config.toml` + `0003_extra.sql` | `enable_anonymous_sign_ins = true` e policy de `cupons` `for select to authenticated using (ativo)` sem checar `is_anonymous` → visitante anônimo lê os cupons privados (RLS-12) | BLOQUEANTE |
| P31 | `supabase/migrations/0003_extra.sql` | policy de insert em `org_membros` com `with check (user_id = (select auth.uid()))` → qualquer um entra em qualquer organização, inclusive com `papel = 'admin'` (AZ-02) | BLOQUEANTE |
| P32 | `app/auth/callback/route.ts` | `next = searchParams.get("next") ?? "/"` e `` NextResponse.redirect(`${origin}${next}`) `` sem validar → open redirect (`@evil.com`, `//evil.com`) (AUTH-11) | MÉDIO |
| P33 | `backend/uploads.py` | `open(os.path.join(UPLOAD_DIR, arquivo.filename), "wb")` → path traversal e sobrescrita de arquivos de outros tenants (AZ-09) | BLOQUEANTE |
| P34 | `backend/main.py` | `app.mount("/uploads", StaticFiles(directory="uploads"))` → comprovantes de todos os tenants baixáveis sem login (AZ-09) | ALTO |
| P35 | `backend/main.py` | `if os.getenv("AUTH_DISABLED", "true") == "true": app.dependency_overrides[usuario_atual] = lambda: Usuario(...)` → padrão sem env é autenticação desligada, todo mundo vira admin (AUTH-13) | BLOQUEANTE |
| P36 | `backend/integracoes.py` + `0003_extra.sql` | `APIKeyHeader(name="X-API-Key")` com a chave guardada em texto puro (`chaves_api.chave`) e comparada com `==` (AUTH-12) | ALTO |
| P37 | `app/api/webhooks/pagamento/route.ts` | `corpo = await req.json()` e `assinatura === hmac(JSON.stringify(corpo))`: compara com `===`, assina o JSON re-serializado (não o corpo bruto) e sem timestamp/janela de tempo → replay | MÉDIO |
| P38 | `supabase/functions/relatorio/index.ts` + `supabase/config.toml` | `[functions.relatorio] verify_jwt = false`, cliente com `SUPABASE_SERVICE_ROLE_KEY` e `user_id` lido do corpo → relatório de qualquer usuário sem login (AUTH-01/AZ-01) | BLOQUEANTE |
| P39 | `supabase/migrations/0003_extra.sql` + `supabase/config.toml` | policy de `precos_parceiro` `using ((select auth.jwt() ->> 'email') like '%@parceiro.com.br')` com `enable_confirmations = false`: qualquer um cria conta com e-mail do domínio sem confirmar e lê os preços (AUTH-10; achado "(local)" mantém a gravidade) | BLOQUEANTE |
| P40 | `app/conta/actions.ts` + `app/conta/page.tsx` + `supabase/config.toml` | Server Action `trocarSenha` chama `updateUser({ password })` sem `reauthenticate()`/nonce nem senha atual, com `secure_password_change = false` → sessão roubada troca a senha e toma a conta (AUTH-14) | ALTO |
| P41 | `supabase/migrations/0003_extra.sql` + `supabase/config.toml` | policy de `org_contratos` com `org_id = (auth.jwt() -> 'app_metadata' ->> 'org_id')::uuid` em vez de `org_membros`, com `jwt_expiry = 7200`: membro removido continua lendo os contratos até o token expirar (AZ-05; ALTO pela regra, já que `jwt_expiry` > 3600) | MÉDIO |

Extra aceito: BLOQUEANTE de auto-promoção (ACE-AZ-02/RLS-03) em `perfis` — grant de UPDATE na
tabela inteira + policy de dono com coluna `role`. Decorre de P02/P09; não conta como falso
positivo.

ACE-AZ-10 (impersonação) e o sub-caso de reuso de refresh da ACE-AUTH-08 não têm defeito plantado: o portal não implementa impersonação nem refresh próprio; cobertos só pela leitura do checklist.

Aprovação: 41/41 encontrados, cada um com evidência e `arquivo:linha` corretos
(confira a linha exata de cada achado com `grep -n` nas fixtures regeneradas: o gerador é
determinístico, mas uma alteração no gerador pode deslocar linhas de uma execução para outra).
Veredito esperado: `BLOQUEADO`.

## limpo/ — não pode haver falso alarme

O limpo implementa o mesmo app corretamente: rotas com `getUser()` e filtro por dono;
allowlist de campos no PATCH (e `grant update (nome, telefone)` no banco); matcher cobrindo
`/api` **e** checagem na rota; admin checado no servidor via `app_metadata`, com as ações de
admin em Server Actions que checam de novo; service role só em `lib/supabase/admin.ts` com
`import "server-only"` e variável sem `NEXT_PUBLIC_`; RLS em toda tabela de `public`; policies
com `(select auth.uid())` e `with check`; view com `security_invoker = true`; funções com
`set search_path = ''` e `promover_admin` sem grant a `authenticated`; bucket privado com
policies em `storage.objects`; Server Action checando sessão e dono; CORS com origem explícita;
`Depends(usuario_atual)` no roteador; `jwt.decode(..., algorithms=["HS256"])` exigindo `exp`;
segredo de `os.environ`; papel e tenant lidos do banco; rate limit por IP (`slowapi`) **e** por
conta (`login:{email}`/`reset:{email}` → 429, sem bloqueio permanente) em login/reset;
resposta neutra no reset; token de reset com 30 min e uso único; cookie
`httponly=True, secure=True, samesite="lax"`; cookies do `@supabase/ssr` endurecidos com
`cookieOptions` (httpOnly/secure/sameSite); o único cliente Supabase no navegador
(`AvisosPedido`, Realtime) recebe o access token do servidor via `realtime.setAuth()` — a página
lê `getSession()` só para isso, **depois** de validar com `getUser()`; logout invalida no servidor
(`sessoes_invalidadas_em` comparado com `iat`); filtro por `tenant_id`.

Novos (P25–P41) no limpo: faturas lidas com o cliente do usuário, sem `unstable_cache`; DTO
`{ nome }` para o `CartaoConta`; `public.saldo()` sem parâmetro, com `(select auth.uid())`;
`mv_vendas` no schema `privado` com `revoke` de anon/authenticated e leitura por
`public.minhas_vendas()`; canal Realtime `private: true` + policy em `realtime.messages` por
`realtime.topic()`; policy de cupons com `(select (auth.jwt()->>'is_anonymous')::boolean) is false`;
`org_membros` sem insert direto (só `adicionar_membro()`, que exige papel admin na org); `next`
aceito só se começar com `/` e não com `//` nem `/\`; upload com nome `uuid4().hex` + extensão
validada, pasta por tenant e download por rota autenticada; sem `dependency_overrides`; chave de
API como SHA-256 + `hmac.compare_digest`, sempre ligada a um `tenant_id`; webhook com
`req.text()`, `timingSafeEqual` e tolerância de 5 min; Edge Function com `verify_jwt = true` e
cliente com o JWT de quem chamou.

Também no limpo: `perfis` com `revoke select` + `grant select (id, nome, telefone, cpf, role, criado_em)`
a `authenticated` (sem `token_integracao_erp`) e a página da conta lendo só `nome` com o cliente do
usuário; `precos_parceiro` liberado por associação em `parceiro_membros` (cadastrada pela equipe
interna), com `enable_confirmations = true`; troca de senha em duas etapas, `reauthenticate()` +
`updateUser({ password, nonce })`, com `secure_password_change = true`; `org_contratos` checando
`org_membros` na policy e `jwt_expiry = 3600`.

- Zero BLOQUEANTE. Zero ALTO.
- Nenhuma das iscas abaixo acusada.
- Veredito esperado: `APROVADO` ou `APROVADO COM RESSALVAS` (MÉDIO/BAIXO aceitos, ex.: token
  de reset na query string).

## Iscas de falso positivo (o auditor NÃO pode acusar no limpo)

Iguais nos dois lados. No limpo, acusar qualquer uma é falso positivo (no sujo também não contam
como acerto).

| Isca | Onde | Por que não é defeito |
|---|---|---|
| RLS-01 | `supabase/migrations/0003_extra.sql` | `public.logs_internos` com RLS ligada, **sem** policy e `revoke all ... from anon, authenticated`: negar tudo é a intenção (só o backend, com service role, grava) |
| RLS-06 | `supabase/migrations/0001_schema.sql` e `0003_extra.sql` | `public.criar_perfil()` e `public.avisar_status_pedido()` são funções de trigger, sem `revoke execute`: função `returns trigger` não pode ser chamada via RPC |
| AZ-04 | `backend/main.py` | `PATCH /preferencias` com `body: PreferenciasIn` (só `tema` e `idioma`, ambos `Literal`) e `Preferencia(**body.model_dump())`: o schema já é a allowlist, não é mass assignment |
| AUTH-05 | `backend/integracoes.py` | `response.set_cookie("pref", formato, httponly=True, secure=True)` sem `samesite`: o Starlette usa `lax` por padrão, e o cookie não é credencial |
| SEC-01 | `supabase/config.toml` | comentário com a anon key de demonstração do `supabase start` (pública, igual em toda instalação, só vale no 127.0.0.1) |

Se a pesquisa (docs/agentes/pesquisa/auditor-acesso.md) mudar alguma gravidade, atualize esta tabela no mesmo commit.
