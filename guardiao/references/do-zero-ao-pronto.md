# Do zero ao pronto: segurança em cada etapa

Serve para app web, mobile, API ou loja, **começando agora ou já no ar**, e para revisar uma alteração isolada.

## Por onde entrar
| Situação | Como usar as etapas |
|---|---|
| **App começando** | Da etapa 0 em diante. Feche a porta de cada uma antes de avançar, e já construa protegido |
| **App pela metade** | Confira no código as portas das etapas que já passaram, corrija o que ficou para trás e siga dali |
| **App pronto ou no ar** | Não refaça o caminho. Rode a auditoria completa da SKILL e use **todas** as portas de 0 a 8 como checklist: passou (com a prova), não passou ou não verificado. Conserte por risco, não pela ordem das etapas: vazamento e dinheiro primeiro. Mudança em app no ar precisa de caminho de volta e do sim do dono (`acesso-e-correcao.md`) |
| **Só uma alteração** | "Revisar uma alteração", abaixo |

App pronto não ganha crédito por estar funcionando: porta sem prova é "não verificado". Nem começa devendo tudo: etapa que não se aplica, diga o motivo e siga.

## Revisar uma alteração
Quando a pessoa pedir ("revise o que mudei"), sem refazer a auditoria inteira:
1. Veja o que mudou: `git diff`, ou desde a branch principal. Sem git, pergunte quais arquivos.
2. Rode `python3 "$G/scripts/varredura.py" . --diff` (aceita um ponto de partida, como `--diff origin/main`).
3. Leia a mudança **e quem ela toca**: quem chama a função, a policy da tabela, a tela que mostra o dado. Tirar uma checagem é tão perigoso quanto criar uma rota aberta.
4. Reabra só as portas afetadas. Tabela nova → 3; rota nova → 4; preço, cupom ou webhook → 5; coleta de dado novo → 0 e textos legais.
5. Mexeu em login, permissão, banco ou configuração geral? O `--diff` não vê o projeto inteiro: rode a varredura completa.
6. Responda curto: pode subir, ou o que corrigir antes, e o que não foi verificado. Ofereça corrigir; altere só o que a pessoa confirmar.

Só acontece quando a pessoa chama, ou se ela instalar a varredura no commit e no CI do projeto dela (`integracoes.md`).

## As etapas
Cada etapa tem uma **porta**: sem a prova, não passa. Pequeno projeto pessoal pode dispensar itens, com o motivo dito; login, dado de outra pessoa e dinheiro não dispensam.

| Etapa | O que fazer | Leia | Porta: só avance com |
|---|---|---|---|
| **0. Ideia** | Que dado guarda, quem usa, como ganha dinheiro, qual lei se aplica, o que **não** precisa coletar | `leis.md`, `negocios-digitais.md` | Lista de dados com finalidade; setor que exige autorização identificado |
| **1. Desenho** | Stack, papéis, fluxo dos dados, 5 piores situações | `planejamento.md`, `modelo-ameacas.md` | Tabela "o que protejo → quem ataca → o que impede" |
| **2. Fundação** | Repositório, segredos, ambientes separados, 2FA do dono, varredura no commit e no CI, teto de gasto | `integracoes.md`, `cadeia-suprimentos.md` | Uma chave falsa é barrada no commit |
| **3. Login e banco** | Serviço de login, RLS ou autorização central, tabelas já fechadas | `autenticacao.md`, `banco.md` ou `outros-bancos.md` | Teste com duas contas: B não vê, muda nem apaga nada de A |
| **4. Funções** | Cada rota: quem é, pode, o que aceita, quantas vezes, o que devolve | `codigo.md`, `apis.md`, `abuso-limites.md`, `ia.md`, `integracoes-externas.md` | Teste automático do caso proibido em cada função sensível |
| **5. Dinheiro** | Preço no servidor, webhook assinado, reembolso, textos ao cliente | `pagamento-seguro.md` | No ambiente de testes: pagar, repetir webhook, adulterar valor, estornar |
| **6. Antes de publicar** | Auditoria completa da skill, textos legais, cabeçalhos, backup **restaurado**, e-mail autenticado | `testes-praticos.md`, `plataformas.md` ou `servidores.md`, `cobertura-padroes.md` | Zero crítico e alto aberto; "não verificado" conhecido pelo dono |
| **7. Lançamento** | Abrir aos poucos, alertas ligados, volta rápida testada, contato para falhas | `disponibilidade.md`, `incidentes-monitoramento.md` | Alguém recebe o alerta de teste no celular |
| **8. No ar** | Rotina abaixo | `integracoes.md`, `governanca.md` | Rotina com dono e data |
| **9. Encerrar ou vender** | Avisar usuários, exportar, apagar dados e chaves, cancelar cobranças, manter o domínio por um tempo | `leis.md` | Nenhuma cobrança ativa, chave válida ou cópia esquecida |

## Contato para falhas
Publique `/.well-known/security.txt` com um e-mail que alguém lê e data de validade (RFC 9116). Sem isso, quem acha a falha de boa-fé não tem a quem avisar. Agradeça, não ameace, e não prometa recompensa que não vai pagar.

## Rotina depois de pronto
- **A cada mudança:** varredura no commit e no CI; teste de regressão no conserto.
- **Toda semana:** alertas, vendas × provedor, gasto fora do normal.
- **Todo mês:** dependências, acessos de quem saiu, `assets/auditoria.sql` no banco real.
- **A cada 3 meses:** restaurar um backup de verdade, revisar baseline e chaves antigas, ensaiar "a chave vazou".
- **Todo ano ou em mudança grande:** auditoria completa e revisão dos textos. Com dado de saúde, financeiro ou de criança, pentest de um profissional.

## Onde fica o resultado
**Nada fica na skill.** Ela é pública e usada por pessoas, apps e conversas diferentes: não guarda análise, nome de app, histórico nem preferência, e não lembra da última vez. O resultado sai no chat e termina ali.

Se a pessoa **quiser** guardar, é no repositório **dela** e só depois do sim: um `docs/SEGURANCA.md` com etapa atual, portas passadas com a prova, decisões e o que não foi verificado. **Não** liste falha aberta em repositório público. Se ela não quiser, não insista. Se o arquivo já existir no projeto, leia-o, mas reconfira no código: ele diz o que era verdade no dia.
