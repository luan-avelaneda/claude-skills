# Modelo de ameaças leve (cobrir probabilidades, não só padrões)

OWASP A04 (design inseguro). O scanner acha o que já é padrão conhecido; o modelo de ameaças acha o que **pode** dar errado no SEU desenho. Faça rápido, por componente, antes ou junto da auditoria. Serve ao pedido "analise mais probabilidades".

## Passo 1 — Desenhe o fluxo de dados
Liste os componentes (navegador, app, API, banco, fila, serviço externo, webhook, IA) e as **fronteiras de confiança** entre eles (onde o dado deixa de ser confiável: tudo que vem do cliente, de outro cliente, de um terceiro, do webhook). Desenhe quem fala com quem e com qual segredo.

## Passo 2 — Por componente, pergunte STRIDE
Para cada componente e cada fronteira, levante hipóteses (mesmo sem certeza):
- **S — Falsificação (Spoofing):** dá para se passar por outro usuário/serviço? (sessão, token, assinatura de webhook, origem)
- **T — Adulteração (Tampering):** dá para mexer em dado em trânsito ou guardado? (campo a mais, preço no cliente, parâmetro de id)
- **R — Repúdio:** dá para negar que fez? (falta de log de auditoria em ação sensível)
- **I — Vazamento (Info disclosure):** o que aparece que não devia? (erro detalhado, id sequencial, dado de outro, **domínio na tela de login** — `autenticacao.md`, superfícies em `testes-praticos.md`)
- **D — Negação de serviço:** dá para derrubar ou estourar custo? (sem limite, consulta cara, upload grande — `abuso-limites.md`, `disponibilidade.md`)
- **E — Elevação de privilégio:** usuário vira admin, ou de uma empresa vê outra? (authz, RLS, BFLA — `autenticacao.md`, `banco.md`)

## Passo 3 — Priorize por probabilidade × impacto
Para cada hipótese: quão fácil é (anônimo? precisa de conta? de admin?) e quanto dói (dinheiro, dado pessoal, confiança). Ordene por isso, não por quão "legal" é a falha. Marque como baixo/confirmar o que é plausível mas não provado, e explique o risco mesmo sem exploração pronta — uma defesa pensa no que *poderia* acontecer.

## Passo 4 — Ligue cada ameaça a uma defesa
Cada hipótese vira: uma checagem no código, uma regra do scanner, um teste de `testar_acesso.py`, uma camada de runtime (`plataformas.md`) ou um item aceito com justificativa no baseline. Ameaça sem defesa correspondente é um buraco no laudo.

## Atalho para apps pequenos
Se for tudo CRUD com login: foque em **E** (um usuário vê/edita dado de outro — o erro nº 1) e **I** (o que vaza na tela, no erro e no e-mail). Esses dois cobrem a maioria dos incidentes reais de vibe coding.
