---
description: Mapeia o projeto e gera docs/agentes.md dizendo quais auditores se aplicam e quais pastas cada um vigia
argument-hint: "[caminho do projeto — padrão: diretório atual]"
---

Gere ou atualize o mapa de auditores do projeto em `$ARGUMENTS` (vazio = diretório atual).

## 1. Descobrir os auditores instalados

Liste, com Glob usando o caminho absoluto do HOME, os dois lugares:
- `~/.claude/agents/auditor-*.md`;
- o cache de plugins `~/.claude/plugins/cache/*/vision-kit/*/agents/auditor-*.md`
  (máquinas consumidoras instalam o plugin, sem junction para `~/.claude/agents`).

Deduplique por `name`: entre versões do plugin, use a pasta de versão mais alta;
se o mesmo `name` existir em `~/.claude/agents` e no cache, `~/.claude/agents`
vence. De cada auditor resultante, leia o `name`, a seção `## Sinais de aplicação`
e a `## Globs padrão`.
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
e mostre ao usuário o que muda nas outras seções antes de gravar, e espere a
confirmação dele.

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
- Antes de merge/PR/deploy: `/auditar-projeto` (em breve) — até lá, rode cada auditor que se aplica com nível completo.

## Ajustes manuais
<vazio na primeira geração>
```

## 5. Reportar

Mostre a tabela e diga em uma linha quais auditores ficaram de fora e por quê.
