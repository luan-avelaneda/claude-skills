# Do zero ao pronto: segurança em cada etapa

Serve para app web, mobile, API ou loja. Descubra em que etapa o projeto está, feche o que falta das anteriores e só então avance. Cada etapa tem uma **porta**: sem a prova, não passa. Pequeno projeto pessoal pode dispensar itens, com o motivo dito; login, dado de outra pessoa e dinheiro não dispensam.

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

## Continuar em outra conversa
Ofereça gravar no projeto um `docs/SEGURANCA.md` com etapa atual, portas passadas com a prova, decisões e o que não foi verificado. **Não** liste falha aberta em repositório público. Na conversa seguinte, leia o arquivo, mas reconfira no código: ele diz o que era verdade no dia.
