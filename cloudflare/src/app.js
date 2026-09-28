// Monta o app: registra todas as rotas e expõe o tratador de requisições.

import "./routes_main.js";
import "./routes_troca.js";
import "./routes_triagem.js";
import "./routes_passagem.js";

export { handle } from "./core.js";
export { templateEnv } from "./views.js";
