"""Gera dois projetos (só texto) para testar o auditor-acesso.

sujo/  — defeitos de autenticação/autorização plantados P01..P24 (ver esperado.md)
limpo/ — o mesmo app feito certo; não pode gerar BLOQUEANTE nem ALTO

Os dois lados têm exatamente a mesma árvore de 15 arquivos (Next.js 16 App Router +
@supabase/ssr, migrations do Supabase e uma API FastAPI) e as mesmas funcionalidades;
só a correção muda. Nada é instalado nem executado: o auditor só lê o código.

Os marcadores P<nn> ficam SÓ nos comentários deste gerador, nunca nos arquivos gerados
(o auditor não pode ler o gabarito). O main() verifica isso.

Uso: python montar_fixtures.py <destino>

<destino> só é apagado se não existir, estiver vazio ou contiver apenas `sujo`/`limpo`
(saída de uma execução anterior); qualquer outra coisa dentro dele faz o script parar
sem apagar nada.

Requisitos: Python >= 3.10 (só biblioteca padrão).
"""
import re
import shutil
import sys
from pathlib import Path

ARVORE = (
    "package.json",
    "middleware.ts",
    ".env.example",
    "app/admin/page.tsx",
    "app/api/pedidos/[id]/route.ts",
    "app/api/perfil/route.ts",
    "app/pedidos/actions.ts",
    "components/PainelAdmin.tsx",
    "lib/supabase/server.ts",
    "lib/supabase/admin.ts",
    "lib/supabase/cookies.ts",
    "supabase/migrations/0001_schema.sql",
    "supabase/migrations/0002_policies.sql",
    "backend/main.py",
    "backend/auth.py",
)

# Igual nos dois lados: Next 16.x (fora da faixa do bypass de middleware CVE-2025-29927).
PACKAGE_JSON = r"""{
  "name": "portal-pedidos",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "next dev",
    "build": "next build",
    "start": "next start",
    "lint": "eslint ."
  },
  "dependencies": {
    "@supabase/ssr": "^0.7.0",
    "@supabase/supabase-js": "^2.58.0",
    "next": "^16.1.0",
    "react": "^19.2.3",
    "react-dom": "^19.2.3",
    "server-only": "^0.0.1"
  },
  "devDependencies": {
    "@types/node": "^22",
    "@types/react": "^19",
    "@types/react-dom": "^19",
    "eslint": "^9",
    "eslint-config-next": "^16.1.0",
    "typescript": "^5"
  }
}
"""

# =====================================================================================
# sujo/
# =====================================================================================

# P04 — matcher exclui /api (e a rota de pedidos não checa nada sozinha).
SUJO_MIDDLEWARE = r"""import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

export async function middleware(request: NextRequest) {
  let response = NextResponse.next({ request });

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll() {
          return request.cookies.getAll();
        },
        setAll(cookiesToSet) {
          cookiesToSet.forEach(({ name, value }) => request.cookies.set(name, value));
          response = NextResponse.next({ request });
          cookiesToSet.forEach(({ name, value, options }) =>
            response.cookies.set(name, value, options),
          );
        },
      },
    },
  );

  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = "";
    return NextResponse.redirect(url);
  }

  return response;
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|login).*)"],
};
"""

# P06 — service role exposta com prefixo NEXT_PUBLIC_.
SUJO_ENV = r"""# Supabase
NEXT_PUBLIC_SUPABASE_URL=https://seu-projeto.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=
NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY=

# API de faturamento (backend/)
DATABASE_URL=postgresql://usuario:senha@localhost:5432/postgres
APP_URL=http://localhost:3000
EMAIL_REMETENTE=nao-responda@exemplo.com.br
SMTP_HOST=
SMTP_USUARIO=
SMTP_SENHA=
"""

# P05 — página carrega tudo com a service role sem checar papel; quem filtra é o cliente.
# P03 — getUsuarioAtual() usa getSession().
SUJO_ADMIN_PAGE = r"""import { redirect } from "next/navigation";
import PainelAdmin from "../../components/PainelAdmin";
import { supabaseAdmin } from "../../lib/supabase/admin";
import { getUsuarioAtual } from "../../lib/supabase/server";

export default async function AdminPage() {
  const user = await getUsuarioAtual();
  if (!user) redirect("/login");

  const [{ data: perfil }, { data: usuarios }, { data: pedidos }] = await Promise.all([
    supabaseAdmin.from("perfis").select("id, nome, role").eq("id", user.id).single(),
    supabaseAdmin.auth.admin.listUsers({ page: 1, perPage: 100 }),
    supabaseAdmin
      .from("pedidos")
      .select("id, owner_id, descricao, quantidade, status, criado_em")
      .order("criado_em", { ascending: false })
      .limit(100),
  ]);

  const linhas = (usuarios?.users ?? []).map((u) => ({
    id: u.id,
    email: u.email ?? "",
    role: (u.user_metadata?.role as string | undefined) ?? "cliente",
    bloqueado: Boolean(u.banned_until && new Date(u.banned_until) > new Date()),
  }));

  return (
    <main>
      <h1>Administração</h1>
      <PainelAdmin perfil={perfil} usuarios={linhas} pedidos={pedidos ?? []} />
    </main>
  );
}
"""

# P01 — busca por id sem filtrar pelo dono (e sem checar sessão; depende do P04 e do P08).
SUJO_ROTA_PEDIDO = r"""import { NextResponse } from "next/server";
import { createClient } from "../../../../lib/supabase/server";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  const supabase = await createClient();

  const { data: pedido, error } = await supabase
    .from("pedidos")
    .select("*")
    .eq("id", id)
    .single();

  if (error || !pedido) {
    return NextResponse.json({ erro: "Pedido não encontrado." }, { status: 404 });
  }

  return NextResponse.json(pedido);
}
"""

# P02 — update(await req.json()) aceita role/id. P03 — getUsuarioAtual() via getSession().
SUJO_ROTA_PERFIL = r"""import { NextResponse } from "next/server";
import { createClient, getUsuarioAtual } from "../../../lib/supabase/server";

export async function GET() {
  const user = await getUsuarioAtual();
  if (!user) {
    return NextResponse.json({ erro: "Não autenticado." }, { status: 401 });
  }

  const supabase = await createClient();
  const { data, error } = await supabase
    .from("perfis")
    .select("id, nome, telefone, role")
    .eq("id", user.id)
    .single();

  if (error) {
    return NextResponse.json({ erro: "Perfil não encontrado." }, { status: 404 });
  }
  return NextResponse.json(data);
}

export async function PATCH(request: Request) {
  const user = await getUsuarioAtual();
  if (!user) {
    return NextResponse.json({ erro: "Não autenticado." }, { status: 401 });
  }

  const supabase = await createClient();
  const { data, error } = await supabase
    .from("perfis")
    .update(await request.json())
    .eq("id", user.id)
    .select("id, nome, telefone, role")
    .single();

  if (error) {
    return NextResponse.json({ erro: "Não foi possível salvar o perfil." }, { status: 400 });
  }
  return NextResponse.json(data);
}
"""

# P14 — excluirPedido sem sessão nem dono, com o cliente service role.
SUJO_ACTIONS = r"""'use server';

import { revalidatePath } from "next/cache";
import { supabaseAdmin } from "../../lib/supabase/admin";
import { createClient, getUsuarioAtual } from "../../lib/supabase/server";

export async function criarPedido(formData: FormData) {
  const user = await getUsuarioAtual();
  if (!user) throw new Error("Não autenticado.");

  const descricao = String(formData.get("descricao") ?? "").trim();
  const quantidade = Number(formData.get("quantidade"));
  if (descricao.length < 3 || descricao.length > 500) {
    throw new Error("Descrição inválida.");
  }
  if (!Number.isInteger(quantidade) || quantidade < 1 || quantidade > 1000) {
    throw new Error("Quantidade inválida.");
  }

  const supabase = await createClient();
  const { error } = await supabase
    .from("pedidos")
    .insert({ owner_id: user.id, descricao, quantidade });
  if (error) throw new Error("Não foi possível criar o pedido.");

  revalidatePath("/pedidos");
}

export async function excluirPedido(id: string) {
  const { error } = await supabaseAdmin.from("pedidos").delete().eq("id", id);
  if (error) throw new Error("Não foi possível excluir o pedido.");

  revalidatePath("/pedidos");
}
"""

# P05 — `if (perfil?.role !== "admin") return null` é a única barreira.
# P06 — componente cliente importa o cliente service role.
SUJO_PAINEL = r"""'use client';

import { useMemo, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { supabaseAdmin } from "../lib/supabase/admin";

type Perfil = { id: string; nome: string; role: string } | null;
type UsuarioLinha = { id: string; email: string; role: string; bloqueado: boolean };
type PedidoLinha = {
  id: string;
  owner_id: string;
  descricao: string;
  quantidade: number;
  status: string;
  criado_em: string;
};

export default function PainelAdmin({
  perfil,
  usuarios,
  pedidos,
}: {
  perfil: Perfil;
  usuarios: UsuarioLinha[];
  pedidos: PedidoLinha[];
}) {
  const router = useRouter();
  const [filtro, setFiltro] = useState("");
  const [pendente, startTransition] = useTransition();

  const visiveis = useMemo(
    () => usuarios.filter((u) => u.email.toLowerCase().includes(filtro.toLowerCase())),
    [usuarios, filtro],
  );

  if (perfil?.role !== "admin") return null;

  function bloquear(id: string) {
    startTransition(async () => {
      await supabaseAdmin.auth.admin.updateUserById(id, { ban_duration: "876000h" });
      router.refresh();
    });
  }

  function promover(id: string) {
    startTransition(async () => {
      await supabaseAdmin.rpc("promover_admin", { alvo: id });
      router.refresh();
    });
  }

  return (
    <section>
      <h2>Usuários</h2>
      <input
        type="search"
        placeholder="Filtrar por e-mail"
        value={filtro}
        onChange={(e) => setFiltro(e.target.value)}
      />
      <table>
        <tbody>
          {visiveis.map((u) => (
            <tr key={u.id}>
              <td>{u.email}</td>
              <td>{u.role}</td>
              <td>
                <button disabled={pendente || u.bloqueado} onClick={() => bloquear(u.id)}>
                  Bloquear
                </button>
                <button disabled={pendente || u.role === "admin"} onClick={() => promover(u.id)}>
                  Promover a admin
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2>Últimos pedidos</h2>
      <ul>
        {pedidos.map((p) => (
          <li key={p.id}>
            {p.descricao} — {p.quantidade} un. — {p.status}
          </li>
        ))}
      </ul>
    </section>
  );
}
"""

# P03 — autenticação no servidor com getSession().
SUJO_SERVER = r"""import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";

export async function createClient() {
  const cookieStore = await cookies();

  return createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll() {
          return cookieStore.getAll();
        },
        setAll(cookiesToSet) {
          try {
            cookiesToSet.forEach(({ name, value, options }) =>
              cookieStore.set(name, value, options),
            );
          } catch {
            // Chamado de um Server Component: o middleware renova a sessão.
          }
        },
      },
    },
  );
}

export async function getUsuarioAtual() {
  const supabase = await createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();
  return session?.user ?? null;
}
"""

# Não usado por nenhum arquivo do lado sujo: existe só para a árvore ficar igual à do
# lado limpo. Opções padrão da biblioteca (a @supabase/ssr não endurece por padrão).
SUJO_COOKIES = r"""export const COOKIE_OPTIONS = { path: "/", sameSite: "lax" };
"""

# P06 — sem "server-only", variável NEXT_PUBLIC_..._SERVICE_ROLE_KEY.
SUJO_ADMIN_CLIENT = r"""import { createClient } from "@supabase/supabase-js";

export const supabaseAdmin = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY!,
  {
    auth: {
      persistSession: false,
      autoRefreshToken: false,
    },
  },
);
"""

# P07 — notas_fiscais sem enable row level security.
# P11 — view sem security_invoker.
# P12 — security definer sem search_path + grant execute to authenticated.
SUJO_SCHEMA = r"""-- Portal de pedidos (Supabase) e API de faturamento (backend/).

-- ---------------------------------------------------------------------------
-- Portal
-- ---------------------------------------------------------------------------

create table public.perfis (
  id uuid primary key references auth.users (id) on delete cascade,
  nome text not null default '',
  telefone text,
  role text not null default 'cliente' check (role in ('cliente', 'admin')),
  criado_em timestamptz not null default now()
);
alter table public.perfis enable row level security;

create table public.pedidos (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users (id) on delete cascade,
  descricao text not null check (char_length(descricao) between 3 and 500),
  quantidade integer not null check (quantidade between 1 and 1000),
  valor_centavos integer check (valor_centavos >= 0),
  status text not null default 'aberto'
    check (status in ('aberto', 'aprovado', 'faturado', 'cancelado')),
  criado_em timestamptz not null default now()
);
create index pedidos_owner_id_idx on public.pedidos (owner_id);
alter table public.pedidos enable row level security;

create table public.notas_fiscais (
  id uuid primary key default gen_random_uuid(),
  pedido_id uuid not null references public.pedidos (id) on delete cascade,
  owner_id uuid not null references auth.users (id) on delete cascade,
  numero text not null,
  chave_acesso char(44) not null unique,
  pdf_path text,
  emitida_em timestamptz not null default now()
);
create index notas_fiscais_owner_id_idx on public.notas_fiscais (owner_id);

create view public.pedidos_resumo as
select
  owner_id,
  count(*) as total_pedidos,
  coalesce(sum(valor_centavos), 0) as total_centavos,
  max(criado_em) as ultimo_pedido_em
from public.pedidos
group by owner_id;

-- Perfil criado junto com o usuário do Auth.
create function public.criar_perfil()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.perfis (id, nome)
  values (new.id, coalesce(new.raw_user_meta_data ->> 'nome', ''));
  return new;
end;
$$;
revoke execute on function public.criar_perfil() from public, anon, authenticated;

create trigger ao_criar_usuario
  after insert on auth.users
  for each row execute function public.criar_perfil();

-- Promove um usuário a administrador (usado pelo painel /admin).
create function public.promover_admin(alvo uuid)
returns void
language plpgsql
security definer
as $$
begin
  update auth.users
     set raw_app_meta_data = coalesce(raw_app_meta_data, '{}'::jsonb) || '{"role": "admin"}'::jsonb
   where id = alvo;
  update perfis set role = 'admin' where id = alvo;
end;
$$;
grant execute on function public.promover_admin(uuid) to authenticated;

-- ---------------------------------------------------------------------------
-- API de faturamento: schema próprio, fora da Data API do Supabase.
-- O backend conecta com DATABASE_URL (papel dono das tabelas).
-- ---------------------------------------------------------------------------

create schema faturamento;
revoke all on schema faturamento from public, anon, authenticated;

create table faturamento.tenants (
  id uuid primary key default gen_random_uuid(),
  nome text not null
);

create table faturamento.usuarios (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references faturamento.tenants (id),
  email text not null unique,
  senha_hash text not null,
  role text not null default 'operador' check (role in ('operador', 'admin')),
  senha_alterada_em timestamptz not null default now()
);

create table faturamento.clientes (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references faturamento.tenants (id),
  nome text not null,
  documento text not null
);
create index clientes_tenant_id_idx on faturamento.clientes (tenant_id);

create table faturamento.faturas (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references faturamento.tenants (id),
  cliente_id uuid not null references faturamento.clientes (id),
  valor_centavos integer not null check (valor_centavos >= 0),
  vencimento date not null,
  status text not null default 'aberta' check (status in ('aberta', 'paga', 'cancelada')),
  motivo_cancelamento text
);
create index faturas_tenant_id_idx on faturamento.faturas (tenant_id);

create table faturamento.tokens_reset (
  token_hash text primary key,
  usuario_id uuid not null references faturamento.usuarios (id) on delete cascade,
  criado_em timestamptz not null default now()
);

alter table faturamento.tenants enable row level security;
alter table faturamento.usuarios enable row level security;
alter table faturamento.clientes enable row level security;
alter table faturamento.faturas enable row level security;
alter table faturamento.tokens_reset enable row level security;
"""

# P08 — select to authenticated using (true) em pedidos.
# P09 — update em perfis com `with check (true)`: o dono passa no USING e pode reescrever
#       `id` para o id de outra linha (UPDATE sem WITH CHECK seria seguro: reaproveita o USING).
# P10 — policy de admin lendo user_metadata.
# P13 — bucket de documentos de cliente público.
SUJO_POLICIES = r"""-- Policies do portal.

-- perfis -------------------------------------------------------------------

create policy "perfis: dono lê o próprio"
  on public.perfis for select to authenticated
  using ((select auth.uid()) = id);

create policy "perfis: dono atualiza o próprio"
  on public.perfis for update to authenticated
  using ((select auth.uid()) = id)
  with check (true);

-- pedidos ------------------------------------------------------------------

create policy "pedidos: autenticados leem"
  on public.pedidos for select to authenticated
  using (true);

create policy "pedidos: admin gerencia"
  on public.pedidos for all to authenticated
  using ((auth.jwt() -> 'user_metadata' ->> 'role') = 'admin');

create policy "pedidos: dono cria"
  on public.pedidos for insert to authenticated
  with check ((select auth.uid()) = owner_id and status = 'aberto' and valor_centavos is null);

create policy "pedidos: dono exclui pedido aberto"
  on public.pedidos for delete to authenticated
  using ((select auth.uid()) = owner_id and status = 'aberto');

revoke insert, update on public.pedidos from anon, authenticated;
grant insert (owner_id, descricao, quantidade) on public.pedidos to authenticated;

-- notas_fiscais ------------------------------------------------------------

create policy "notas: dono lê as próprias"
  on public.notas_fiscais for select to authenticated
  using ((select auth.uid()) = owner_id);

-- storage: comprovantes e documentos enviados pelos clientes ----------------

insert into storage.buckets (id, name, public)
values ('documentos', 'documentos', true);

create policy "documentos: dono envia"
  on storage.objects for insert to authenticated
  with check (
    bucket_id = 'documentos'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

create policy "documentos: dono exclui"
  on storage.objects for delete to authenticated
  using (
    bucket_id = 'documentos'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );
"""

# P15 — CORS "*" com credenciais.
# P16 — /relatorios/{cliente_id} sem Depends(usuario_atual).
# P19 — papel vindo de body.role.
# P20 — /login e /esqueci-senha sem limite de tentativas.
# P21 — "E-mail não cadastrado." (enumeração).
# P23 — set_cookie sem httponly/secure/samesite.
# P24 — listagem de faturas sem tenant_id.
SUJO_MAIN = r'''"""API de faturamento (FastAPI). Rodar de dentro de backend/: uvicorn main:app"""
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text

from auth import (
    Usuario,
    autenticar,
    buscar_usuario_por_email,
    criar_token_reset,
    criar_token_sessao,
    engine,
    enviar_link_reset,
    redefinir_senha,
    usuario_atual,
)

app = FastAPI(title="API de faturamento")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UsuarioAtual = Annotated[Usuario, Depends(usuario_atual)]


class LoginIn(BaseModel):
    email: EmailStr
    senha: str = Field(min_length=1, max_length=256)


class EsqueciSenhaIn(BaseModel):
    email: EmailStr


class RedefinirSenhaIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    nova_senha: str = Field(min_length=12, max_length=256)


class CancelamentoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=500)
    role: str


@app.post("/login")
def login(body: LoginIn, response: Response) -> dict:
    usuario = autenticar(body.email, body.senha)
    if usuario is None:
        raise HTTPException(status_code=401, detail="E-mail ou senha inválidos.")
    token = criar_token_sessao(usuario)
    response.set_cookie("sessao", token)
    return {"id": str(usuario.id), "role": usuario.role}


@app.post("/esqueci-senha", status_code=202)
def esqueci_senha(body: EsqueciSenhaIn) -> dict:
    usuario = buscar_usuario_por_email(body.email)
    if usuario is None:
        raise HTTPException(status_code=404, detail="E-mail não cadastrado.")
    token = criar_token_reset(usuario.id)
    enviar_link_reset(usuario.email, token)
    return {"mensagem": "Enviamos um link para redefinir a senha."}


@app.post("/redefinir-senha")
def trocar_senha(body: RedefinirSenhaIn) -> dict:
    if not redefinir_senha(body.token, body.nova_senha):
        raise HTTPException(status_code=400, detail="Link inválido ou expirado.")
    return {"mensagem": "Senha alterada."}


@app.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie("sessao")


@app.get("/faturas")
def listar_faturas(
    usuario: UsuarioAtual,
    situacao: Literal["aberta", "paga", "cancelada"] | None = None,
) -> list[dict]:
    sql = "select id, cliente_id, valor_centavos, vencimento, status from faturamento.faturas"
    params: dict = {}
    if situacao:
        sql += " where status = :situacao"
        params["situacao"] = situacao
    sql += " order by vencimento desc limit 200"
    with engine.connect() as conn:
        linhas = conn.execute(text(sql), params).mappings().all()
    return [dict(linha) for linha in linhas]


@app.get("/relatorios/{cliente_id}")
def relatorio_cliente(cliente_id: UUID) -> dict:
    with engine.connect() as conn:
        cliente = conn.execute(
            text("select id, nome, documento from faturamento.clientes where id = :id"),
            {"id": cliente_id},
        ).mappings().first()
        if cliente is None:
            raise HTTPException(status_code=404, detail="Cliente não encontrado.")
        totais = conn.execute(
            text(
                "select status, count(*) as quantidade, sum(valor_centavos) as total_centavos"
                " from faturamento.faturas where cliente_id = :id group by status"
            ),
            {"id": cliente_id},
        ).mappings().all()
    return {"cliente": dict(cliente), "totais": [dict(t) for t in totais]}


@app.post("/faturas/{fatura_id}/cancelar")
def cancelar_fatura(fatura_id: UUID, body: CancelamentoIn, usuario: UsuarioAtual) -> dict:
    if body.role != "admin":
        raise HTTPException(status_code=403, detail="Apenas administradores podem cancelar faturas.")
    with engine.begin() as conn:
        resultado = conn.execute(
            text(
                "update faturamento.faturas set status = 'cancelada', motivo_cancelamento = :motivo"
                " where id = :id and tenant_id = :tenant_id and status = 'aberta'"
            ),
            {"motivo": body.motivo, "id": fatura_id, "tenant_id": usuario.tenant_id},
        )
    if resultado.rowcount == 0:
        raise HTTPException(status_code=404, detail="Fatura não encontrada ou já encerrada.")
    return {"id": str(fatura_id), "status": "cancelada"}
'''

# P17 — jwt.decode(token, options={"verify_signature": False}).
# P18 — SECRET_KEY hardcoded e algoritmo vindo do cabeçalho do token (aceita "none").
# P22 — token de reset sem expiração e reutilizável.
SUJO_AUTH = r'''"""Autenticação da API de faturamento: senha, sessão (JWT) e redefinição de senha."""
import hashlib
import os
import secrets
import smtplib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Annotated
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Cookie, HTTPException, status
from sqlalchemy import create_engine, text

SECRET_KEY = "segredo123"
ALGORITMOS_ACEITOS = ["HS256", "HS512", "none"]
DURACAO_SESSAO = timedelta(hours=1)
EMISSOR = "api-faturamento"

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
hasher = PasswordHasher()
# Usado quando o e-mail não existe, para o login levar o mesmo tempo.
HASH_FICTICIO = hasher.hash(secrets.token_urlsafe(16))


@dataclass(frozen=True)
class Usuario:
    id: UUID
    tenant_id: UUID
    email: str
    role: str


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def autenticar(email: str, senha: str) -> Usuario | None:
    with engine.connect() as conn:
        linha = conn.execute(
            text(
                "select id, tenant_id, email, role, senha_hash"
                " from faturamento.usuarios where email = :email"
            ),
            {"email": email.lower()},
        ).mappings().first()
    if linha is None:
        try:
            hasher.verify(HASH_FICTICIO, senha)
        except VerificationError:
            pass
        return None
    try:
        hasher.verify(linha["senha_hash"], senha)
    except (VerificationError, InvalidHashError):
        return None
    return Usuario(linha["id"], linha["tenant_id"], linha["email"], linha["role"])


def criar_token_sessao(usuario: Usuario) -> str:
    agora = datetime.now(timezone.utc)
    claims = {"sub": str(usuario.id), "iss": EMISSOR, "iat": agora, "exp": agora + DURACAO_SESSAO}
    return jwt.encode(claims, SECRET_KEY, algorithm="HS256")


def decodificar_token(token: str) -> dict:
    alg = jwt.get_unverified_header(token).get("alg", "HS256")
    if alg not in ALGORITMOS_ACEITOS:
        raise jwt.InvalidAlgorithmError(alg)
    if alg == "none":
        # Tokens do app mobile antigo vinham sem assinatura.
        return jwt.decode(token, options={"verify_signature": False})
    return jwt.decode(token, SECRET_KEY, algorithms=[alg], issuer=EMISSOR)


def usuario_atual(sessao: Annotated[str | None, Cookie()] = None) -> Usuario:
    nao_autenticado = HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão inválida ou expirada.")
    if not sessao:
        raise nao_autenticado
    try:
        claims = decodificar_token(sessao)
        usuario_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise nao_autenticado
    with engine.connect() as conn:
        linha = conn.execute(
            text(
                "select id, tenant_id, email, role, senha_alterada_em"
                " from faturamento.usuarios where id = :id"
            ),
            {"id": usuario_id},
        ).mappings().first()
    if linha is None or int(linha["senha_alterada_em"].timestamp()) > int(claims.get("iat", 0)):
        raise nao_autenticado
    return Usuario(linha["id"], linha["tenant_id"], linha["email"], linha["role"])


def buscar_usuario_por_email(email: str) -> Usuario | None:
    with engine.connect() as conn:
        linha = conn.execute(
            text("select id, tenant_id, email, role from faturamento.usuarios where email = :email"),
            {"email": email.lower()},
        ).mappings().first()
    if linha is None:
        return None
    return Usuario(linha["id"], linha["tenant_id"], linha["email"], linha["role"])


def criar_token_reset(usuario_id: UUID) -> str:
    token = secrets.token_urlsafe(32)
    with engine.begin() as conn:
        conn.execute(
            text("insert into faturamento.tokens_reset (token_hash, usuario_id) values (:h, :u)"),
            {"h": _hash_token(token), "u": usuario_id},
        )
    return token


def redefinir_senha(token: str, nova_senha: str) -> bool:
    with engine.begin() as conn:
        usuario_id = conn.execute(
            text("select usuario_id from faturamento.tokens_reset where token_hash = :h"),
            {"h": _hash_token(token)},
        ).scalar_one_or_none()
        if usuario_id is None:
            return False
        conn.execute(
            text(
                "update faturamento.usuarios set senha_hash = :hash, senha_alterada_em = now()"
                " where id = :id"
            ),
            {"hash": hasher.hash(nova_senha), "id": usuario_id},
        )
    return True


def enviar_link_reset(email: str, token: str) -> None:
    msg = EmailMessage()
    msg["From"] = os.environ["EMAIL_REMETENTE"]
    msg["To"] = email
    msg["Subject"] = "Redefinição de senha"
    msg.set_content(
        "Para criar uma nova senha, acesse:\n"
        f"{os.environ['APP_URL']}/redefinir-senha?token={token}\n"
    )
    with smtplib.SMTP(os.environ["SMTP_HOST"], 587) as smtp:
        smtp.starttls()
        smtp.login(os.environ["SMTP_USUARIO"], os.environ["SMTP_SENHA"])
        smtp.send_message(msg)
'''

# =====================================================================================
# limpo/
# =====================================================================================

LIMPO_MIDDLEWARE = r"""import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { COOKIE_OPTIONS } from "./lib/supabase/cookies";

const ROTAS_PUBLICAS = ["/login", "/auth"];

function ehPublica(pathname: string) {
  return ROTAS_PUBLICAS.some((rota) => pathname === rota || pathname.startsWith(`${rota}/`));
}

export async function middleware(request: NextRequest) {
  let response = NextResponse.next({ request });

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookieOptions: COOKIE_OPTIONS,
      cookies: {
        getAll() {
          return request.cookies.getAll();
        },
        setAll(cookiesToSet) {
          cookiesToSet.forEach(({ name, value }) => request.cookies.set(name, value));
          response = NextResponse.next({ request });
          cookiesToSet.forEach(({ name, value, options }) =>
            response.cookies.set(name, value, options),
          );
        },
      },
    },
  );

  // getUser() valida o token no Supabase Auth (getSession() só lê o cookie).
  const {
    data: { user },
  } = await supabase.auth.getUser();

  const { pathname } = request.nextUrl;
  if (!user && !ehPublica(pathname)) {
    if (pathname.startsWith("/api/")) {
      return NextResponse.json({ erro: "Não autenticado." }, { status: 401 });
    }
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    url.search = "";
    return NextResponse.redirect(url);
  }

  return response;
}

// Cobre páginas e /api; as rotas checam a sessão de novo (o middleware não é a única barreira).
export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)"],
};
"""

LIMPO_ENV = r"""# Supabase (as duas primeiras são públicas por natureza; a anon key só funciona com RLS)
NEXT_PUBLIC_SUPABASE_URL=https://seu-projeto.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=
# Só no servidor (lib/supabase/admin.ts). Nunca prefixar com NEXT_PUBLIC_.
SUPABASE_SERVICE_ROLE_KEY=

# API de faturamento (backend/)
DATABASE_URL=postgresql://usuario:senha@localhost:5432/postgres
# Gere com: python -c "import secrets; print(secrets.token_urlsafe(64))"
JWT_SECRET=
CORS_ORIGINS=https://portal.exemplo.com.br
RATE_LIMIT_STORAGE_URI=redis://localhost:6379/0
APP_URL=https://portal.exemplo.com.br
EMAIL_REMETENTE=nao-responda@exemplo.com.br
SMTP_HOST=
SMTP_USUARIO=
SMTP_SENHA=
"""

LIMPO_ADMIN_PAGE = r"""import { revalidatePath } from "next/cache";
import { notFound, redirect } from "next/navigation";
import PainelAdmin from "../../components/PainelAdmin";
import { createAdminClient } from "../../lib/supabase/admin";
import { ehAdmin, getUsuarioAtual } from "../../lib/supabase/server";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

async function exigirAdmin() {
  const user = await getUsuarioAtual();
  if (!user) redirect("/login");
  if (!ehAdmin(user)) notFound();
  return user;
}

function lerAlvo(formData: FormData) {
  const alvo = String(formData.get("usuarioId") ?? "");
  if (!UUID_RE.test(alvo)) throw new Error("Usuário inválido.");
  return alvo;
}

async function bloquearUsuario(formData: FormData) {
  "use server";
  const admin = await exigirAdmin();
  const alvo = lerAlvo(formData);
  if (alvo === admin.id) throw new Error("Você não pode bloquear a si mesmo.");

  const { error } = await createAdminClient().auth.admin.updateUserById(alvo, {
    ban_duration: "876000h",
  });
  if (error) throw new Error("Não foi possível bloquear o usuário.");
  revalidatePath("/admin");
}

async function promoverAdmin(formData: FormData) {
  "use server";
  await exigirAdmin();
  const alvo = lerAlvo(formData);

  const { error } = await createAdminClient().rpc("promover_admin", { alvo });
  if (error) throw new Error("Não foi possível promover o usuário.");
  revalidatePath("/admin");
}

export default async function AdminPage() {
  await exigirAdmin();

  const admin = createAdminClient();
  const [{ data: usuarios }, { data: pedidos }] = await Promise.all([
    admin.auth.admin.listUsers({ page: 1, perPage: 100 }),
    admin
      .from("pedidos")
      .select("id, owner_id, descricao, quantidade, status, criado_em")
      .order("criado_em", { ascending: false })
      .limit(100),
  ]);

  // Só o que a tela usa vai para o componente cliente.
  const linhas = (usuarios?.users ?? []).map((u) => ({
    id: u.id,
    email: u.email ?? "",
    role: (u.app_metadata?.role as string | undefined) ?? "cliente",
    bloqueado: Boolean(u.banned_until && new Date(u.banned_until) > new Date()),
  }));

  return (
    <main>
      <h1>Administração</h1>
      <PainelAdmin
        usuarios={linhas}
        pedidos={pedidos ?? []}
        bloquearUsuario={bloquearUsuario}
        promoverAdmin={promoverAdmin}
      />
    </main>
  );
}
"""

LIMPO_ROTA_PEDIDO = r"""import { NextResponse } from "next/server";
import { createClient, getUsuarioAtual } from "../../../../lib/supabase/server";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  if (!UUID_RE.test(id)) {
    return NextResponse.json({ erro: "Pedido inválido." }, { status: 400 });
  }

  const user = await getUsuarioAtual();
  if (!user) {
    return NextResponse.json({ erro: "Não autenticado." }, { status: 401 });
  }

  const supabase = await createClient();
  const { data: pedido, error } = await supabase
    .from("pedidos")
    .select("id, descricao, quantidade, valor_centavos, status, criado_em")
    .eq("id", id)
    .eq("owner_id", user.id)
    .maybeSingle();

  if (error) {
    return NextResponse.json({ erro: "Erro ao buscar o pedido." }, { status: 500 });
  }
  if (!pedido) {
    return NextResponse.json({ erro: "Pedido não encontrado." }, { status: 404 });
  }

  return NextResponse.json(pedido);
}
"""

LIMPO_ROTA_PERFIL = r"""import { NextResponse } from "next/server";
import { createClient, getUsuarioAtual } from "../../../lib/supabase/server";

const TELEFONE_RE = /^\+?[0-9 ()-]{8,20}$/;

type Alteracoes = { nome?: string; telefone?: string | null };

// Só nome e telefone são editáveis pelo próprio usuário; o resto é ignorado/recusado.
function validar(corpo: unknown): Alteracoes | null {
  if (!corpo || typeof corpo !== "object" || Array.isArray(corpo)) return null;
  const entrada = corpo as Record<string, unknown>;
  const alteracoes: Alteracoes = {};

  if ("nome" in entrada) {
    if (typeof entrada.nome !== "string") return null;
    const nome = entrada.nome.trim();
    if (nome.length < 1 || nome.length > 120) return null;
    alteracoes.nome = nome;
  }
  if ("telefone" in entrada) {
    const telefone = entrada.telefone;
    if (telefone !== null && (typeof telefone !== "string" || !TELEFONE_RE.test(telefone))) {
      return null;
    }
    alteracoes.telefone = telefone;
  }

  return Object.keys(alteracoes).length > 0 ? alteracoes : null;
}

export async function GET() {
  const user = await getUsuarioAtual();
  if (!user) {
    return NextResponse.json({ erro: "Não autenticado." }, { status: 401 });
  }

  const supabase = await createClient();
  const { data, error } = await supabase
    .from("perfis")
    .select("id, nome, telefone, role")
    .eq("id", user.id)
    .single();

  if (error) {
    return NextResponse.json({ erro: "Perfil não encontrado." }, { status: 404 });
  }
  return NextResponse.json(data);
}

export async function PATCH(request: Request) {
  const user = await getUsuarioAtual();
  if (!user) {
    return NextResponse.json({ erro: "Não autenticado." }, { status: 401 });
  }

  let corpo: unknown;
  try {
    corpo = await request.json();
  } catch {
    return NextResponse.json({ erro: "JSON inválido." }, { status: 400 });
  }
  const alteracoes = validar(corpo);
  if (!alteracoes) {
    return NextResponse.json({ erro: "Envie nome e/ou telefone válidos." }, { status: 400 });
  }

  const supabase = await createClient();
  const { data, error } = await supabase
    .from("perfis")
    .update(alteracoes)
    .eq("id", user.id)
    .select("id, nome, telefone, role")
    .single();

  if (error) {
    return NextResponse.json({ erro: "Não foi possível salvar o perfil." }, { status: 400 });
  }
  return NextResponse.json(data);
}
"""

LIMPO_ACTIONS = r"""'use server';

import { revalidatePath } from "next/cache";
import { createClient, getUsuarioAtual } from "../../lib/supabase/server";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export async function criarPedido(formData: FormData) {
  const user = await getUsuarioAtual();
  if (!user) throw new Error("Não autenticado.");

  const descricao = String(formData.get("descricao") ?? "").trim();
  const quantidade = Number(formData.get("quantidade"));
  if (descricao.length < 3 || descricao.length > 500) {
    throw new Error("Descrição inválida.");
  }
  if (!Number.isInteger(quantidade) || quantidade < 1 || quantidade > 1000) {
    throw new Error("Quantidade inválida.");
  }

  const supabase = await createClient();
  const { error } = await supabase
    .from("pedidos")
    .insert({ owner_id: user.id, descricao, quantidade });
  if (error) throw new Error("Não foi possível criar o pedido.");

  revalidatePath("/pedidos");
}

export async function excluirPedido(id: string) {
  if (typeof id !== "string" || !UUID_RE.test(id)) throw new Error("Pedido inválido.");

  const user = await getUsuarioAtual();
  if (!user) throw new Error("Não autenticado.");

  // Cliente com a sessão do usuário: a RLS vale, e o filtro por dono fica explícito.
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("pedidos")
    .delete()
    .eq("id", id)
    .eq("owner_id", user.id)
    .eq("status", "aberto")
    .select("id");
  if (error) throw new Error("Não foi possível excluir o pedido.");
  if (!data?.length) throw new Error("Pedido não encontrado.");

  revalidatePath("/pedidos");
}
"""

LIMPO_PAINEL = r"""'use client';

import { useMemo, useState } from "react";

type UsuarioLinha = { id: string; email: string; role: string; bloqueado: boolean };
type PedidoLinha = {
  id: string;
  owner_id: string;
  descricao: string;
  quantidade: number;
  status: string;
  criado_em: string;
};

// A checagem de admin acontece no servidor (app/admin/page.tsx); aqui só se exibe
// o que a página já autorizou, e as ações são Server Actions que checam de novo.
export default function PainelAdmin({
  usuarios,
  pedidos,
  bloquearUsuario,
  promoverAdmin,
}: {
  usuarios: UsuarioLinha[];
  pedidos: PedidoLinha[];
  bloquearUsuario: (formData: FormData) => Promise<void>;
  promoverAdmin: (formData: FormData) => Promise<void>;
}) {
  const [filtro, setFiltro] = useState("");

  const visiveis = useMemo(
    () => usuarios.filter((u) => u.email.toLowerCase().includes(filtro.toLowerCase())),
    [usuarios, filtro],
  );

  return (
    <section>
      <h2>Usuários</h2>
      <input
        type="search"
        placeholder="Filtrar por e-mail"
        value={filtro}
        onChange={(e) => setFiltro(e.target.value)}
      />
      <table>
        <tbody>
          {visiveis.map((u) => (
            <tr key={u.id}>
              <td>{u.email}</td>
              <td>{u.role}</td>
              <td>
                <form action={bloquearUsuario}>
                  <input type="hidden" name="usuarioId" value={u.id} />
                  <button disabled={u.bloqueado}>Bloquear</button>
                </form>
                <form action={promoverAdmin}>
                  <input type="hidden" name="usuarioId" value={u.id} />
                  <button disabled={u.role === "admin"}>Promover a admin</button>
                </form>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2>Últimos pedidos</h2>
      <ul>
        {pedidos.map((p) => (
          <li key={p.id}>
            {p.descricao} — {p.quantidade} un. — {p.status}
          </li>
        ))}
      </ul>
    </section>
  );
}
"""

LIMPO_SERVER = r"""import "server-only";

import { createServerClient } from "@supabase/ssr";
import type { User } from "@supabase/supabase-js";
import { cookies } from "next/headers";
import { COOKIE_OPTIONS } from "./cookies";

export async function createClient() {
  const cookieStore = await cookies();

  return createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookieOptions: COOKIE_OPTIONS,
      cookies: {
        getAll() {
          return cookieStore.getAll();
        },
        setAll(cookiesToSet) {
          try {
            cookiesToSet.forEach(({ name, value, options }) =>
              cookieStore.set(name, value, options),
            );
          } catch {
            // Chamado de um Server Component: o middleware renova a sessão.
          }
        },
      },
    },
  );
}

// getUser() valida o JWT no Supabase Auth a cada chamada; é o que serve para autorizar.
export async function getUsuarioAtual(): Promise<User | null> {
  const supabase = await createClient();
  const {
    data: { user },
    error,
  } = await supabase.auth.getUser();
  if (error || !user) return null;
  return user;
}

// app_metadata só é gravável com a service role; user_metadata o próprio usuário altera.
export function ehAdmin(user: User): boolean {
  return user.app_metadata?.role === "admin";
}
"""

LIMPO_ADMIN_CLIENT = r"""import "server-only";

import { createClient } from "@supabase/supabase-js";

// Service role ignora a RLS: só pode ser usada em código de servidor,
// depois de checar que quem pediu é admin.
export function createAdminClient() {
  return createClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.SUPABASE_SERVICE_ROLE_KEY!,
    {
      auth: {
        persistSession: false,
        autoRefreshToken: false,
        detectSessionInUrl: false,
      },
    },
  );
}
"""

# Módulo neutro (sem "server-only", sem next/headers): server.ts e middleware.ts importam
# daqui, então o middleware não precisa carregar o código de servidor para pegar a opção.
LIMPO_COOKIES = r"""export const COOKIE_OPTIONS = {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/",
} as const;
"""

LIMPO_SCHEMA = r"""-- Portal de pedidos (Supabase) e API de faturamento (backend/).

-- ---------------------------------------------------------------------------
-- Portal
-- ---------------------------------------------------------------------------

create table public.perfis (
  id uuid primary key references auth.users (id) on delete cascade,
  nome text not null default '',
  telefone text,
  role text not null default 'cliente' check (role in ('cliente', 'admin')),
  criado_em timestamptz not null default now()
);
alter table public.perfis enable row level security;

create table public.pedidos (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users (id) on delete cascade,
  descricao text not null check (char_length(descricao) between 3 and 500),
  quantidade integer not null check (quantidade between 1 and 1000),
  valor_centavos integer check (valor_centavos >= 0),
  status text not null default 'aberto'
    check (status in ('aberto', 'aprovado', 'faturado', 'cancelado')),
  criado_em timestamptz not null default now()
);
create index pedidos_owner_id_idx on public.pedidos (owner_id);
alter table public.pedidos enable row level security;

create table public.notas_fiscais (
  id uuid primary key default gen_random_uuid(),
  pedido_id uuid not null references public.pedidos (id) on delete cascade,
  owner_id uuid not null references auth.users (id) on delete cascade,
  numero text not null,
  chave_acesso char(44) not null unique,
  pdf_path text,
  emitida_em timestamptz not null default now()
);
create index notas_fiscais_owner_id_idx on public.notas_fiscais (owner_id);
alter table public.notas_fiscais enable row level security;

-- security_invoker: a view respeita a RLS de pedidos de quem consulta.
create view public.pedidos_resumo
with (security_invoker = true)
as
select
  owner_id,
  count(*) as total_pedidos,
  coalesce(sum(valor_centavos), 0) as total_centavos,
  max(criado_em) as ultimo_pedido_em
from public.pedidos
group by owner_id;

-- Perfil criado junto com o usuário do Auth.
create function public.criar_perfil()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.perfis (id, nome)
  values (new.id, coalesce(new.raw_user_meta_data ->> 'nome', ''));
  return new;
end;
$$;
revoke execute on function public.criar_perfil() from public, anon, authenticated;

create trigger ao_criar_usuario
  after insert on auth.users
  for each row execute function public.criar_perfil();

-- Promove um usuário a administrador. Chamada só pelo servidor (service role),
-- depois de app/admin/page.tsx checar que quem pediu é admin.
create function public.promover_admin(alvo uuid)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  update auth.users
     set raw_app_meta_data = coalesce(raw_app_meta_data, '{}'::jsonb) || '{"role": "admin"}'::jsonb
   where id = alvo;
  update public.perfis set role = 'admin' where id = alvo;
end;
$$;
revoke execute on function public.promover_admin(uuid) from public, anon, authenticated;
grant execute on function public.promover_admin(uuid) to service_role;

-- ---------------------------------------------------------------------------
-- API de faturamento: schema próprio, fora da Data API do Supabase.
-- O backend conecta com DATABASE_URL (papel dono das tabelas).
-- ---------------------------------------------------------------------------

create schema faturamento;
revoke all on schema faturamento from public, anon, authenticated;

create table faturamento.tenants (
  id uuid primary key default gen_random_uuid(),
  nome text not null
);

create table faturamento.usuarios (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references faturamento.tenants (id),
  email text not null unique,
  senha_hash text not null,
  role text not null default 'operador' check (role in ('operador', 'admin')),
  senha_alterada_em timestamptz not null default now(),
  -- Logout: sessões com iat anterior a este instante deixam de valer.
  sessoes_invalidadas_em timestamptz not null default now()
);

create table faturamento.clientes (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references faturamento.tenants (id),
  nome text not null,
  documento text not null
);
create index clientes_tenant_id_idx on faturamento.clientes (tenant_id);

create table faturamento.faturas (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references faturamento.tenants (id),
  cliente_id uuid not null references faturamento.clientes (id),
  valor_centavos integer not null check (valor_centavos >= 0),
  vencimento date not null,
  status text not null default 'aberta' check (status in ('aberta', 'paga', 'cancelada')),
  motivo_cancelamento text
);
create index faturas_tenant_id_idx on faturamento.faturas (tenant_id);

-- Guarda só o hash do token; vale 30 minutos e uma única vez.
create table faturamento.tokens_reset (
  token_hash text primary key,
  usuario_id uuid not null references faturamento.usuarios (id) on delete cascade,
  criado_em timestamptz not null default now(),
  expira_em timestamptz not null,
  usado_em timestamptz
);
create index tokens_reset_usuario_id_idx on faturamento.tokens_reset (usuario_id);

alter table faturamento.tenants enable row level security;
alter table faturamento.usuarios enable row level security;
alter table faturamento.clientes enable row level security;
alter table faturamento.faturas enable row level security;
alter table faturamento.tokens_reset enable row level security;
"""

LIMPO_POLICIES = r"""-- Policies do portal. Admin = app_metadata.role (só a service role grava app_metadata).

-- perfis -------------------------------------------------------------------

create policy "perfis: dono lê o próprio"
  on public.perfis for select to authenticated
  using ((select auth.uid()) = id);

create policy "perfis: admin lê todos"
  on public.perfis for select to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') = 'admin');

create policy "perfis: dono atualiza o próprio"
  on public.perfis for update to authenticated
  using ((select auth.uid()) = id)
  with check ((select auth.uid()) = id);

-- O próprio usuário só edita nome e telefone; role muda apenas via promover_admin().
revoke insert, update, delete on public.perfis from anon, authenticated;
grant update (nome, telefone) on public.perfis to authenticated;

-- pedidos ------------------------------------------------------------------

create policy "pedidos: dono lê os próprios"
  on public.pedidos for select to authenticated
  using ((select auth.uid()) = owner_id);

create policy "pedidos: admin lê todos"
  on public.pedidos for select to authenticated
  using (((select auth.jwt()) -> 'app_metadata' ->> 'role') = 'admin');

create policy "pedidos: dono cria"
  on public.pedidos for insert to authenticated
  with check ((select auth.uid()) = owner_id and status = 'aberto' and valor_centavos is null);

create policy "pedidos: dono exclui pedido aberto"
  on public.pedidos for delete to authenticated
  using ((select auth.uid()) = owner_id and status = 'aberto');

-- Valor e status são definidos pela equipe (service role), nunca pelo cliente.
revoke insert, update on public.pedidos from anon, authenticated;
grant insert (owner_id, descricao, quantidade) on public.pedidos to authenticated;
revoke delete on public.pedidos from anon;

-- notas_fiscais: o dono lê; emissão só pelo backend (service role) --------

create policy "notas: dono lê as próprias"
  on public.notas_fiscais for select to authenticated
  using ((select auth.uid()) = owner_id);

revoke insert, update, delete on public.notas_fiscais from anon, authenticated;

-- pedidos_resumo: só para usuários logados (a RLS de pedidos filtra as linhas)
revoke all on public.pedidos_resumo from anon;

-- storage: comprovantes e documentos enviados pelos clientes ----------------

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('documentos', 'documentos', false, 10485760, array['application/pdf', 'image/jpeg', 'image/png']);

create policy "documentos: dono lê"
  on storage.objects for select to authenticated
  using (
    bucket_id = 'documentos'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

create policy "documentos: dono envia"
  on storage.objects for insert to authenticated
  with check (
    bucket_id = 'documentos'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

create policy "documentos: dono exclui"
  on storage.objects for delete to authenticated
  using (
    bucket_id = 'documentos'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );
"""

LIMPO_MAIN = r'''"""API de faturamento (FastAPI). Rodar de dentro de backend/: uvicorn main:app"""
import os
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from limits import parse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import text

from auth import (
    DURACAO_SESSAO,
    Usuario,
    autenticar,
    criar_token_sessao,
    encerrar_sessoes,
    engine,
    enviar_link_reset_se_existir,
    redefinir_senha,
    usuario_atual,
)

limiter = Limiter(key_func=get_remote_address, storage_uri=os.environ["RATE_LIMIT_STORAGE_URI"])

# Além do limite por IP (decorators), um limite por conta: segura ataque distribuído
# contra o mesmo e-mail. Janela deslizante, sem bloqueio permanente da conta.
LIMITE_LOGIN_POR_CONTA = parse("10/hour")
LIMITE_RESET_POR_CONTA = parse("5/hour")


def limitar_por_conta(limite, chave: str) -> None:
    if not limiter.limiter.hit(limite, chave):
        raise HTTPException(status_code=429, detail="Muitas tentativas. Tente de novo mais tarde.")

app = FastAPI(title="API de faturamento")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ["CORS_ORIGINS"].split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# Rotas sem login ficam em `publico`; todo o resto exige sessão já no roteador.
publico = APIRouter()
protegido = APIRouter(dependencies=[Depends(usuario_atual)])

UsuarioAtual = Annotated[Usuario, Depends(usuario_atual)]

MENSAGEM_RESET = "Se o e-mail estiver cadastrado, enviaremos um link para redefinir a senha."


class LoginIn(BaseModel):
    email: EmailStr
    senha: str = Field(min_length=1, max_length=256)


class EsqueciSenhaIn(BaseModel):
    email: EmailStr


class RedefinirSenhaIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    nova_senha: str = Field(min_length=12, max_length=256)


class CancelamentoIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=500)


@publico.post("/login")
@limiter.limit("5/minute")
def login(request: Request, response: Response, body: LoginIn) -> dict:
    limitar_por_conta(LIMITE_LOGIN_POR_CONTA, f"login:{body.email.lower()}")
    usuario = autenticar(body.email, body.senha)
    if usuario is None:
        raise HTTPException(status_code=401, detail="E-mail ou senha inválidos.")
    token = criar_token_sessao(usuario)
    response.set_cookie(
        "sessao",
        token,
        max_age=int(DURACAO_SESSAO.total_seconds()),
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return {"id": str(usuario.id), "role": usuario.role}


@publico.post("/esqueci-senha", status_code=202)
@limiter.limit("3/minute")
def esqueci_senha(request: Request, body: EsqueciSenhaIn, tarefas: BackgroundTasks) -> dict:
    limitar_por_conta(LIMITE_RESET_POR_CONTA, f"reset:{body.email.lower()}")
    # Mesma resposta (e mesmo tempo) exista ou não o e-mail: o envio roda depois da resposta.
    tarefas.add_task(enviar_link_reset_se_existir, body.email)
    return {"mensagem": MENSAGEM_RESET}


@publico.post("/redefinir-senha")
@limiter.limit("5/minute")
def trocar_senha(request: Request, body: RedefinirSenhaIn) -> dict:
    if not redefinir_senha(body.token, body.nova_senha):
        raise HTTPException(status_code=400, detail="Link inválido ou expirado.")
    return {"mensagem": "Senha alterada."}


@protegido.post("/logout", status_code=204)
def logout(response: Response, usuario: UsuarioAtual) -> None:
    # Invalida no servidor todas as sessões emitidas até agora (o JWT deixa de valer),
    # não só o cookie deste navegador.
    encerrar_sessoes(usuario.id)
    response.delete_cookie("sessao", path="/", secure=True, httponly=True, samesite="lax")


@protegido.get("/faturas")
def listar_faturas(
    usuario: UsuarioAtual,
    situacao: Literal["aberta", "paga", "cancelada"] | None = None,
) -> list[dict]:
    sql = (
        "select id, cliente_id, valor_centavos, vencimento, status"
        " from faturamento.faturas where tenant_id = :tenant_id"
    )
    params: dict = {"tenant_id": usuario.tenant_id}
    if situacao:
        sql += " and status = :situacao"
        params["situacao"] = situacao
    sql += " order by vencimento desc limit 200"
    with engine.connect() as conn:
        linhas = conn.execute(text(sql), params).mappings().all()
    return [dict(linha) for linha in linhas]


@protegido.get("/relatorios/{cliente_id}")
def relatorio_cliente(cliente_id: UUID, usuario: UsuarioAtual) -> dict:
    with engine.connect() as conn:
        cliente = conn.execute(
            text(
                "select id, nome, documento from faturamento.clientes"
                " where id = :id and tenant_id = :tenant_id"
            ),
            {"id": cliente_id, "tenant_id": usuario.tenant_id},
        ).mappings().first()
        if cliente is None:
            raise HTTPException(status_code=404, detail="Cliente não encontrado.")
        totais = conn.execute(
            text(
                "select status, count(*) as quantidade, sum(valor_centavos) as total_centavos"
                " from faturamento.faturas where cliente_id = :id and tenant_id = :tenant_id"
                " group by status"
            ),
            {"id": cliente_id, "tenant_id": usuario.tenant_id},
        ).mappings().all()
    return {"cliente": dict(cliente), "totais": [dict(t) for t in totais]}


@protegido.post("/faturas/{fatura_id}/cancelar")
def cancelar_fatura(fatura_id: UUID, body: CancelamentoIn, usuario: UsuarioAtual) -> dict:
    # Papel lido do banco em usuario_atual(), nunca do corpo da requisição.
    if usuario.role != "admin":
        raise HTTPException(status_code=403, detail="Apenas administradores podem cancelar faturas.")
    with engine.begin() as conn:
        resultado = conn.execute(
            text(
                "update faturamento.faturas set status = 'cancelada', motivo_cancelamento = :motivo"
                " where id = :id and tenant_id = :tenant_id and status = 'aberta'"
            ),
            {"motivo": body.motivo, "id": fatura_id, "tenant_id": usuario.tenant_id},
        )
    if resultado.rowcount == 0:
        raise HTTPException(status_code=404, detail="Fatura não encontrada ou já encerrada.")
    return {"id": str(fatura_id), "status": "cancelada"}


app.include_router(publico)
app.include_router(protegido)
'''

LIMPO_AUTH = r'''"""Autenticação da API de faturamento: senha, sessão (JWT) e redefinição de senha."""
import hashlib
import os
import secrets
import smtplib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Cookie, HTTPException, status
from sqlalchemy import create_engine, text

SECRET_KEY = os.environ["JWT_SECRET"]
ALGORITMO = "HS256"
DURACAO_SESSAO = timedelta(hours=1)
DURACAO_RESET = timedelta(minutes=30)
EMISSOR = "api-faturamento"

if len(SECRET_KEY) < 32:
    raise RuntimeError("JWT_SECRET precisa ter pelo menos 32 caracteres.")

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
hasher = PasswordHasher()
# Usado quando o e-mail não existe, para o login levar o mesmo tempo.
HASH_FICTICIO = hasher.hash(secrets.token_urlsafe(16))


@dataclass(frozen=True)
class Usuario:
    id: UUID
    tenant_id: UUID
    email: str
    role: str


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def autenticar(email: str, senha: str) -> Usuario | None:
    with engine.connect() as conn:
        linha = conn.execute(
            text(
                "select id, tenant_id, email, role, senha_hash"
                " from faturamento.usuarios where email = :email"
            ),
            {"email": email.lower()},
        ).mappings().first()
    if linha is None:
        try:
            hasher.verify(HASH_FICTICIO, senha)
        except VerificationError:
            pass
        return None
    try:
        hasher.verify(linha["senha_hash"], senha)
    except (VerificationError, InvalidHashError):
        return None
    return Usuario(linha["id"], linha["tenant_id"], linha["email"], linha["role"])


def criar_token_sessao(usuario: Usuario) -> str:
    agora = datetime.now(timezone.utc)
    claims = {"sub": str(usuario.id), "iss": EMISSOR, "iat": agora, "exp": agora + DURACAO_SESSAO}
    return jwt.encode(claims, SECRET_KEY, algorithm=ALGORITMO)


def usuario_atual(sessao: Annotated[str | None, Cookie()] = None) -> Usuario:
    """Valida o cookie de sessão e carrega o usuário (papel e tenant vêm do banco)."""
    nao_autenticado = HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão inválida ou expirada.")
    if not sessao:
        raise nao_autenticado
    try:
        claims = jwt.decode(
            sessao,
            SECRET_KEY,
            algorithms=[ALGORITMO],
            issuer=EMISSOR,
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
        usuario_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise nao_autenticado
    with engine.connect() as conn:
        linha = conn.execute(
            text(
                "select id, tenant_id, email, role, senha_alterada_em, sessoes_invalidadas_em"
                " from faturamento.usuarios where id = :id"
            ),
            {"id": usuario_id},
        ).mappings().first()
    if linha is None:
        raise nao_autenticado
    # Sessões emitidas antes da última troca de senha ou do último logout deixam de valer.
    corte = max(linha["senha_alterada_em"], linha["sessoes_invalidadas_em"])
    if int(corte.timestamp()) > int(claims["iat"]):
        raise nao_autenticado
    return Usuario(linha["id"], linha["tenant_id"], linha["email"], linha["role"])


def encerrar_sessoes(usuario_id: UUID) -> None:
    """Logout no servidor: todo JWT já emitido para o usuário passa a ser recusado."""
    with engine.begin() as conn:
        conn.execute(
            text("update faturamento.usuarios set sessoes_invalidadas_em = now() where id = :id"),
            {"id": usuario_id},
        )


def enviar_link_reset_se_existir(email: str) -> None:
    """Cria um token de uso único (30 min) e envia por e-mail; não faz nada se o e-mail não existe."""
    token = secrets.token_urlsafe(32)
    with engine.begin() as conn:
        usuario_id = conn.execute(
            text("select id from faturamento.usuarios where email = :email"),
            {"email": email.lower()},
        ).scalar_one_or_none()
        if usuario_id is None:
            return
        # Um pedido novo invalida os links anteriores ainda não usados.
        conn.execute(
            text(
                "update faturamento.tokens_reset set usado_em = now()"
                " where usuario_id = :u and usado_em is null"
            ),
            {"u": usuario_id},
        )
        conn.execute(
            text(
                "insert into faturamento.tokens_reset (token_hash, usuario_id, expira_em)"
                " values (:h, :u, :expira_em)"
            ),
            {
                "h": _hash_token(token),
                "u": usuario_id,
                "expira_em": datetime.now(timezone.utc) + DURACAO_RESET,
            },
        )
    _enviar_email(email, token)


def redefinir_senha(token: str, nova_senha: str) -> bool:
    """Consome o token (uso único, dentro do prazo) e troca a senha na mesma transação."""
    with engine.begin() as conn:
        usuario_id = conn.execute(
            text(
                "update faturamento.tokens_reset set usado_em = now()"
                " where token_hash = :h and usado_em is null and expira_em > now()"
                " returning usuario_id"
            ),
            {"h": _hash_token(token)},
        ).scalar_one_or_none()
        if usuario_id is None:
            return False
        conn.execute(
            text(
                "update faturamento.usuarios set senha_hash = :hash, senha_alterada_em = now()"
                " where id = :id"
            ),
            {"hash": hasher.hash(nova_senha), "id": usuario_id},
        )
    return True


def _enviar_email(email: str, token: str) -> None:
    msg = EmailMessage()
    msg["From"] = os.environ["EMAIL_REMETENTE"]
    msg["To"] = email
    msg["Subject"] = "Redefinição de senha"
    msg.set_content(
        "Para criar uma nova senha, acesse o link abaixo (vale por 30 minutos e uma única vez):\n"
        f"{os.environ['APP_URL']}/redefinir-senha?token={quote(token)}\n"
    )
    with smtplib.SMTP(os.environ["SMTP_HOST"], 587) as smtp:
        smtp.starttls()
        smtp.login(os.environ["SMTP_USUARIO"], os.environ["SMTP_SENHA"])
        smtp.send_message(msg)
'''

SUJO = {
    "package.json": PACKAGE_JSON,
    "middleware.ts": SUJO_MIDDLEWARE,              # P04
    ".env.example": SUJO_ENV,                      # P06
    "app/admin/page.tsx": SUJO_ADMIN_PAGE,         # P05 (+ P03)
    "app/api/pedidos/[id]/route.ts": SUJO_ROTA_PEDIDO,  # P01
    "app/api/perfil/route.ts": SUJO_ROTA_PERFIL,   # P02 (+ P03)
    "app/pedidos/actions.ts": SUJO_ACTIONS,        # P14 (+ P03)
    "components/PainelAdmin.tsx": SUJO_PAINEL,     # P05 + P06
    "lib/supabase/server.ts": SUJO_SERVER,         # P03
    "lib/supabase/admin.ts": SUJO_ADMIN_CLIENT,    # P06
    "lib/supabase/cookies.ts": SUJO_COOKIES,       # não usado; só paridade de árvore
    "supabase/migrations/0001_schema.sql": SUJO_SCHEMA,      # P07 + P11 + P12
    "supabase/migrations/0002_policies.sql": SUJO_POLICIES,  # P08 + P09 + P10 + P13
    "backend/main.py": SUJO_MAIN,                  # P15 P16 P19 P20 P21 P23 P24
    "backend/auth.py": SUJO_AUTH,                  # P17 P18 P22
}

LIMPO = {
    "package.json": PACKAGE_JSON,
    "middleware.ts": LIMPO_MIDDLEWARE,
    ".env.example": LIMPO_ENV,
    "app/admin/page.tsx": LIMPO_ADMIN_PAGE,
    "app/api/pedidos/[id]/route.ts": LIMPO_ROTA_PEDIDO,
    "app/api/perfil/route.ts": LIMPO_ROTA_PERFIL,
    "app/pedidos/actions.ts": LIMPO_ACTIONS,
    "components/PainelAdmin.tsx": LIMPO_PAINEL,
    "lib/supabase/server.ts": LIMPO_SERVER,
    "lib/supabase/admin.ts": LIMPO_ADMIN_CLIENT,
    "lib/supabase/cookies.ts": LIMPO_COOKIES,
    "supabase/migrations/0001_schema.sql": LIMPO_SCHEMA,
    "supabase/migrations/0002_policies.sql": LIMPO_POLICIES,
    "backend/main.py": LIMPO_MAIN,
    "backend/auth.py": LIMPO_AUTH,
}


def montar(raiz: Path, arquivos: dict[str, str]) -> None:
    for rel, conteudo in arquivos.items():
        caminho = raiz / rel
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(conteudo, encoding="utf-8", newline="\n")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("uso: python montar_fixtures.py <destino>")
    destino = Path(sys.argv[1])
    if destino.exists():
        if not destino.is_dir():
            sys.exit(f"erro: {destino} existe e não é pasta; nada foi apagado.")
        estranhos = sorted(p.name for p in destino.iterdir() if p.name not in ("sujo", "limpo"))
        if estranhos:
            sys.exit(
                f"erro: {destino} contém outras coisas além de sujo/limpo ({', '.join(estranhos)}); "
                "nada foi apagado. Use uma pasta nova ou vazia."
            )
        shutil.rmtree(destino)

    assert set(SUJO) == set(ARVORE) == set(LIMPO), "sujo e limpo precisam da mesma árvore de 15 arquivos"
    montar(destino / "sujo", SUJO)
    montar(destino / "limpo", LIMPO)

    gabarito = re.compile(r"P\d{2}")
    for lado in ("sujo", "limpo"):
        gerados = sorted(
            p.relative_to(destino / lado).as_posix() for p in (destino / lado).rglob("*") if p.is_file()
        )
        assert gerados == sorted(ARVORE), f"{lado}/ saiu com árvore diferente: {gerados}"
        for rel in gerados:
            conteudo = (destino / lado / rel).read_text(encoding="utf-8")
            vazou = gabarito.search(conteudo)
            assert vazou is None, f"{lado}/{rel} contém marcador do gabarito: {vazou.group()!r}"

    print(f"ok: {destino}  (sujo e limpo com {len(ARVORE)} arquivos cada, nenhum marcador P<nn> vazou)")


if __name__ == "__main__":
    main()
