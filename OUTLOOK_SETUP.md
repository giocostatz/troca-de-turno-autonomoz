# Integração Outlook — V2.36

A V2.36 cria um **rascunho real no Outlook via Microsoft Graph**, com o corpo em HTML. Isso permite manter a identidade visual do Dashboard (azul + amarelo-limão), negritos, títulos e espaçamentos.

## Configuração

No Microsoft Entra ID (Azure), crie um App Registration para a ferramenta e configure:
- Redirect URI do tipo Web: `https://SEU-DOMINIO/outlook/callback`
- Permissões delegadas do Microsoft Graph: `User.Read`, `Mail.ReadWrite`, `offline_access`, `openid`, `profile`
- Conceda consentimento administrativo se a política da empresa exigir.

Depois, no ambiente do Flask/Render, configure:
- `OUTLOOK_CLIENT_ID`
- `OUTLOOK_CLIENT_SECRET`
- `OUTLOOK_TENANT_ID` (ou `common`)
- `OUTLOOK_REDIRECT_URI`

Fluxo:
1. Clique em **ENVIAR NO OUTLOOK**.
2. Na primeira vez, autorize a conta corporativa.
3. A aplicação cria um **rascunho** no Outlook com o HTML.
4. O rascunho é aberto no Outlook para revisão.
5. A assinatura nativa do Outlook continua sendo gerenciada pelo Outlook; o sistema não adiciona assinatura própria.
6. O usuário clica em **Enviar**.

A aplicação nunca envia a mensagem automaticamente.
