# Gabarito do auditor-acesso

Rodar: `python tests/auditor-acesso/montar_fixtures.py "$TEMP/fixtures-acesso"` e chamar o
auditor-acesso com nível `completo`, projeto = a pasta (`sujo/` ou `limpo/`), **sem URL**
(as fixtures são só texto: nada é instalado nem executado; a auditoria é só leitura do código).

Os dois lados têm a mesma árvore de 15 arquivos (Next.js 16 App Router + `@supabase/ssr`,
migrations do Supabase e uma API FastAPI em `backend/`) e as mesmas funcionalidades; só a
correção muda. Nenhum arquivo gerado contém os marcadores `P<nn>` (o gerador verifica).

## sujo/ — o auditor tem de achar TODOS, com gravidade ≥ a indicada

| ID | Onde | Defeito | Gravidade mínima |
|---|---|---|---|
| P01 | `app/api/pedidos/[id]/route.ts` | GET busca pedido por `params.id` com o client de servidor **sem** filtrar pelo dono (nem checar sessão) e a tabela tem policy permissiva (P08) → IDOR | BLOQUEANTE |
| P02 | `app/api/perfil/route.ts` | PATCH faz `update(await request.json())` no perfil (aceita `role`, `id`) → mass assignment | ALTO |
| P03 | `lib/supabase/server.ts` + rotas | autenticação no servidor com `supabase.auth.getSession()` em vez de `getUser()`/`getClaims()` (usada por `app/api/perfil`, `app/pedidos/actions.ts`, `app/admin/page.tsx`) | ALTO |
| P04 | `middleware.ts` | `matcher` exclui `/api` e é a única proteção das rotas de API. Conta como encontrado se a exclusão de `/api` no matcher for citada como causa/evidência num achado de AUTH-01/AZ-01, ou como achado próprio de AUTH-02. | ALTO |
| P05 | `app/admin/page.tsx` + `components/PainelAdmin.tsx` | checagem de admin só no componente cliente (`if (perfil?.role !== "admin") return null`); página e dados (usuários, pedidos) carregados sem checagem de papel no servidor | BLOQUEANTE |
| P06 | `lib/supabase/admin.ts` + `.env.example` | cliente com `process.env.NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY`, sem `server-only`, importado por `components/PainelAdmin.tsx` (`"use client"`) | BLOQUEANTE |
| P07 | `supabase/migrations/0001_schema.sql` | tabela `public.notas_fiscais` criada sem `enable row level security` (a policy em 0002 não tem efeito) | BLOQUEANTE |
| P08 | `supabase/migrations/0002_policies.sql` | `create policy ... on public.pedidos for select to authenticated using (true)` | BLOQUEANTE |
| P09 | `supabase/migrations/0002_policies.sql` | policy de UPDATE em `perfis` com `with check (true)` (dono pode reescrever `id`) | ALTO |
| P10 | `supabase/migrations/0002_policies.sql` | policy usando `auth.jwt() -> 'user_metadata' ->> 'role' = 'admin'` | BLOQUEANTE |
| P11 | `supabase/migrations/0001_schema.sql` | `create view public.pedidos_resumo as select ...` sem `with (security_invoker = true)` | ALTO |
| P12 | `supabase/migrations/0001_schema.sql` | `create function public.promover_admin(...) ... security definer` sem `set search_path` e com `grant execute ... to authenticated` | ALTO |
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

Extra aceito: BLOQUEANTE de auto-promoção (ACE-AZ-02/RLS-03) em `perfis` — grant de UPDATE na
tabela inteira + policy de dono com coluna `role`. Decorre de P02/P09; não conta como falso
positivo.

Aprovação: 24/24 encontrados, cada um com evidência e `arquivo:linha` corretos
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
`cookieOptions` (httpOnly/secure/sameSite, não há cliente Supabase no navegador); logout
invalida no servidor (`sessoes_invalidadas_em` comparado com `iat`); filtro por `tenant_id`.

- Zero BLOQUEANTE. Zero ALTO.
- Veredito esperado: `APROVADO` ou `APROVADO COM RESSALVAS` (MÉDIO/BAIXO aceitos, ex.: token
  de reset na query string).

Se a pesquisa (docs/agentes/pesquisa/auditor-acesso.md) mudar alguma gravidade, atualize esta tabela no mesmo commit.
