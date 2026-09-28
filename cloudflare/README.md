# ATZ Turno no Cloudflare Workers

Versão do ATZ Turno que roda no **Cloudflare Workers (plano gratuito)**, usando o
**mesmo banco do Supabase** da versão Python/Render. Nenhuma tabela muda: as duas
versões podem rodar ao mesmo tempo durante a transição.

## Como está organizado

| Onde | O quê |
|---|---|
| `../templates/` e `../static/` | As telas (HTML) e o CSS/imagens **originais**, compartilhados com a versão Python. |
| `src/jinja.js` | Mini motor de templates compatível com o Jinja usado nas telas (o Workers não roda Python). |
| `src/core.js` | Rotas no estilo Flask, sessão/login, `url_for`. |
| `src/logic.js` | Regras de turno, dinâmica das mesas, notificações. |
| `src/routes_*.js` | As rotas, portadas uma a uma do `app.py`/`wsgi.py`. |
| `src/pg.js` | Conexão com o Postgres do Supabase. |
| `src/index.js` | Entrada do Worker + tarefa diária que mantém o Supabase ativo. |
| `scripts/build.mjs` | Embute as telas no código e copia `../static` para `public/`. |
| `test/` | Testes de ponta a ponta com SQLite em memória (`npm test`). |

## Publicar pela primeira vez (pelo painel da Cloudflare)

1. No painel da Cloudflare: **Workers & Pages → Create → Import a repository** e escolha
   `giocostatz/troca-de-turno-autonomoz`.
2. Na configuração do projeto:
   - **Project name:** `troca-de-turno-autonomoz` (precisa ser igual ao `name` do `wrangler.jsonc`)
   - **Branch:** `cloudflare-workers` (ou `main`, depois do merge)
   - **Root directory (Path):** `cloudflare`
   - **Build command:** `npm run build`
   - **Deploy command:** `npx wrangler deploy`
3. Em **Settings → Variables and Secrets**, crie (tipo *Secret*):
   - `DATABASE_URL`: a mesma string que está em `SUPABASE_DATABASE_URL` no Render
     (Supabase → Connect → *Session pooler*, porta 5432).
   - `APP_PASSWORD`: a senha de acesso dos operadores (a mesma do Render).
   - `SECRET_KEY`: qualquer texto longo e aleatório (assina o cookie de login).
   - Opcionais: `ADMIN_USERS` e `FOCAL_USERS` (nomes separados por vírgula), se o Render tiver.
4. Rode o deploy (ou faça um novo commit). O site fica em
   `https://troca-de-turno-autonomoz.<sua-conta>.workers.dev`.

Depois disso, todo `git push` na branch configurada publica sozinho.

## Rodar e testar no computador

```bash
cd cloudflare
npm install
npm test                 # 500+ verificações com SQLite em memória
node test/serve.mjs      # site local com dados de exemplo (senha: senha-teste)
npm run dev              # Worker local de verdade (precisa de .dev.vars com DATABASE_URL etc.)
```

## Diferenças em relação à versão Render

- **Login:** todos precisam entrar de novo uma vez (a sessão agora é outra).
- **Supabase não pausa mais:** uma tarefa agendada diária (09:00 UTC) faz uma consulta leve no banco.
- **Painel Central:** o dia da semana e o mês aparecem em português.
- **Sem "hibernação":** o Worker responde na hora, sem os ~50 s de espera do Render gratuito.
