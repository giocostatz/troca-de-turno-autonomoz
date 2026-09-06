Troca de Turno Automática — V2.35.1

Atualização: envio da passagem operacional diretamente pelo Outlook Web.

OUTLOOK
- Novo botão "ENVIAR NO OUTLOOK" na tela de Fechamento.
- Abre uma nova mensagem no Outlook Web já autenticado na conta do usuário.
- Assunto da troca é preenchido automaticamente.
- Corpo da mensagem é montado automaticamente a partir do relatório do turno.
- O conteúdo é enviado como texto simples no deeplink do Outlook, preservando o fluxo seguro de conferência antes do envio.
- O sistema NÃO envia o e-mail sozinho: o usuário revisa a mensagem e clica em Enviar no Outlook.
- O destinatário não é fixado no sistema nesta versão, permitindo que o usuário escolha a pessoa/equipe no próprio Outlook.

DEMAIS RECURSOS MANTIDOS
- Dashboard Autonomoz.
- Troca de Turno por sessões interativas.
- Triagem MRS, VLI e Rumo.
- Controle de SLA Eventual e Agendada.
- Motoristas deslocados.
- Registro de ocorrências.
- Histórico e Fechamento.
- Login por operador.

Execução local: ABRIR_TROCA_DE_TURNO.bat
Execução online: gunicorn app:app


CORREÇÃO V2.35.1
- A tela REVISÃO DA TROCA agora também exibe o botão ENVIAR NO OUTLOOK.
- O botão usa o mesmo deeplink do fechamento, abrindo uma nova mensagem com assunto e corpo preenchidos.
