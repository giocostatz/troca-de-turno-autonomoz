VERSÃO 3.0 — PORTAL DE PASSAGEM OPERACIONAL

Troca de Turno Automática — V2.24

Nova área de TROCA DE TURNO reformulada como passagem operacional por cards interativos.

TROCA DE TURNO AUTOMÁTICA — V2.17 RUMO

Atualização: inclusão da estrutura operacional da Rumo.

RUMO
- Entrada por cliente > Rumo > Mesa 1 / Mesa 2.
- Mesa 1 separada em Paulista, Central e Norte.
- Mesa 2 separada em Paulista e Malha Sul.
- Exibição restrita às cidades críticas solicitadas.
- Busca por cidade dentro de cada mesa.
- Cadastro mestre de motoristas em SQLite, com nome, telefone, carro, placa, cidade, mesa e bloco.
- Online/Offline não é armazenado como característica permanente.
- Triagem por cidade, com jornada restante, status e Mostrar no relatório.
- Cada cidade da Rumo é salva independentemente, sem apagar as cidades já triadas no mesmo turno.

CIDADES CRÍTICAS CONFIGURADAS
MESA 1 — PAULISTA: São José do Rio Preto/SP; Santa Fé do Sul/SP.
MESA 1 — CENTRAL: Gurupi/TO; Porangatu/GO; Uruaçu/GO; Anápolis/GO; Rio Verde/GO; Pires do Rio/GO; Indiara/GO; São Simão/GO.
MESA 1 — NORTE: Inocência/MS; Chapadão do Sul/MS; Alto Taquari/MT; Alto Araguaia/MT; Itiquira/MT; Rondonópolis/MT.
MESA 2 — PAULISTA: Campinas/SP; Itu/SP; Embu-Guaçu/SP; Mairinque/SP; Araraquara/SP.
MESA 2 — MALHA SUL: Reserva/PR; Cruz Alta/RS; Paranaguá/PR; Cascavel/PR; Ponta Grossa/PR.

Observação: Goianésia, Ceres e Cacequi foram preservadas como cadastros recebidos na base mestre, mas não aparecem como cidades críticas na navegação atual.

Execução local: ABRIR_TROCA_DE_TURNO.bat
Execução online: gunicorn app:app

V2.33: adicionada a opção OUTRAS para MRS, com SLA fixo de 30 minutos.

V3.0: Troca de Turno e Triagem são trabalhos independentes, vinculados ao mesmo turno.
