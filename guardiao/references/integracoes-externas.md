# Integrações externas: RAG, MCP, APIs e automações

Tudo que **entra** (documento do RAG, resultado de ferramenta, resposta de API de terceiro, webhook) ou **sai** (chamada que o seu app faz, ferramenta que envia) é fronteira de confiança. Três perguntas em cada integração: (1) dá para **acessar dado alheio**? (2) dá para **sobrecarregar** ou estourar custo? (3) dá para **usar a integração para o mal** (SSRF, spam, exfiltração, pivô)? Liga em `ia.md` (IA), `apis.md` (APIs), `abuso-limites.md` (carga/custo), `codigo.md` (SSRF/redirect), `cadeia-suprimentos.md` (origem).

## Regra comum a todas
- **Autorização em TODA integração**, inclusive webhook (assinatura) e proxy (`/api/proxy?url=`, `/api/openai/*` sem login = sua chave aberta ao público).
- **Entrada E saída são dados, não ordens:** valide o que vem de fora; trate resultado de ferramenta/documento/API como não confiável.
- **Menor escopo e chave só no servidor**, por ambiente. Credencial de integração nunca no cliente.
- **Limite tudo:** tempo, tamanho, tentativas, passos, e **custo** por usuário e global. Timeout + corte de circuito para não derrubar você junto com o terceiro.
- **Registre** cada chamada sensível (quem, o quê, quando) para auditar abuso (`incidentes-monitoramento.md`, `analisar_logs.py`).

## RAG (busca aumentada por recuperação)
- **Acesso indevido:** filtre por dono/empresa **na consulta vetorial** (RLS na tabela de trechos), nunca depois de buscar. Índice compartilhado sem filtro vaza documento de um cliente para outro. Memória e cache separados por usuário; excluir conta apaga trechos, embeddings e conversas.
- **Envenenamento:** quem alimenta a base? Documento, site ou avaliação que entra no índice pode conter ordens (injeção indireta — `ia.md`). Conteúdo de usuário vira contexto: trate como hostil; não dê ao modelo, a partir do RAG, poder de agir sem confirmação.
- **Sobrecarga/custo:** busca e embedding custam; limite consultas por usuário, tamanho do texto e top-k. Upload que reindexa tudo é alvo de enchente.
- **Vazamento sutil:** não devolva o trecho bruto de outro contexto; não exponha pontuações/IDs internos que permitam reconstruir a base.

## MCP e ferramentas de agente
- **Servidor MCP é superfície remota:** nunca exponha sem autenticação; ele dá ferramentas (ler arquivo, rodar SQL, enviar) a quem chamar. Atrás de login/rede privada.
- **Usuário fixado pelo servidor:** `buscarPedidos()` usa o ID da sessão; o modelo nunca passa `usuarioId`. Sem ferramenta de SQL/arquivo/shell livre. Consulte com a sessão do usuário (RLS), não com a chave secreta.
- **Ferramenta perigosa (escreve, apaga, envia, paga) exige confirmação** e tem escopo mínimo; separe leitura de escrita.
- **Confused deputy:** o servidor age com a credencial DELE a mando de um modelo que pode estar sendo manipulado por conteúdo externo. Vale a regra das três pernas (`ia.md`, injeção indireta): lê de fora + tem dado privado + consegue enviar para fora → tire uma perna ou confirme.
- **Resultado e descrição da ferramenta são não confiáveis:** a descrição de uma ferramenta de um MCP de terceiro pode conter injeção; trate servidores MCP de terceiros como dependência a avaliar (`cadeia-suprimentos.md`).
- **SSRF/pivô:** ferramenta que busca URL pode alcançar rede interna/metadados — valide destino (scanner: regra `ssrf`). 
- **Carga:** limite de passos por tarefa (ex.: 5), teto de chamadas e de custo somando todos os passos; loop de ferramenta drena crédito.

## APIs REST/GraphQL e automações (n8n, Make, Zapier)
- **Que você EXPÕE:** autorização por objeto e por função em cada rota (BOLA/BFLA — `apis.md`, `autenticacao.md`); abuso de fluxo de negócio (`apis.md` 7); cota e esquema na entrada do gateway, mas o serviço atrás continua autorizando.
- **Que você CONSOME:** chave no servidor, menor escopo; resposta é entrada (valide); timeout, tentativas e tamanho máximo.
- **Webhook:** assinatura verificada (HMAC) + reconsulta à fonte; idempotência; o scanner acusa `webhook-sem-assinatura`.
- **Automação:** webhook com autenticação, credenciais de menor escopo, painel atrás de VPN/Access; mantenha a ferramenta atualizada (teve RCE sem login em 2026).

## No laudo
Para cada integração, responda as três perguntas e marque a defesa correspondente (ou o buraco). Sem autorização, sem limite ou sem tratar o retorno como dado = achado, com severidade pelo dado e pelo custo em risco.
