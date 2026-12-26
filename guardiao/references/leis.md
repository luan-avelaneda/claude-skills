# Leis e conformidade

Índice: 1 Como analisar · 2 Texto × código · 3 LGPD · 4 Outras regras do Brasil · 4b Crianças, saúde e financeiro · 4c Reembolso em 7 dias · 5 Setores regulados · 6 Leis de outros países · 7 Conteúdo mínimo dos textos · 8 Entrega

Você não é advogado e isto não é parecer. O seu papel é achar o que o app faz de fato, apontar o que contraria a lei e preparar o que o código resolve. Texto final, base legal duvidosa, contrato e resposta a autoridade: recomende advogado. Nunca escreva "está em conformidade com a LGPD"; escreva o que foi conferido.

## 1. Como analisar
1. **Quais leis?** Descubra no código e no site: em que países estão os usuários (idiomas, moedas, lojas), quem compra (consumidor ou empresa), se criança pode usar, se há pagamento, IA, conteúdo publicado por usuários, dado bancário ou de saúde. Conta o país da pessoa, não o do servidor. Pergunte só o que o código não mostra.
2. **Mapa de dados** a partir de tabelas, formulários, logs, storage, armazenamento do navegador e SDKs: dado → finalidade → base legal → onde fica (país) → quem recebe → prazo → como é apagado.
3. **Papel**: o app decide o uso (controlador) ou trata em nome de um cliente (operador)? Um SaaS costuma ser os dois: controlador das contas, operador dos dados que o cliente cadastra. Isso muda quem atende o titular e quem comunica incidente.
4. Compare texto com código (seção 2) e percorra as seções que se aplicam.

## 2. Texto × código
É a checagem que mais encontra problema, porque o texto envelhece a cada recurso novo. Promessa falsa é pior que omissão: além da LGPD, vira propaganda enganosa. Para cada frase da política e dos termos, procure a prova no código:

| O texto diz | Confira |
|---|---|
| "Apagamos tudo ao excluir a conta" | Cascata no banco, storage, **fornecedores** (conexão bancária, e-mail, IA, pagamento), backups |
| "Você pode revogar o acesso" | Desconectar chama a API do fornecedor ou só apaga a linha local? |
| "Guardamos registros por 6 meses" | Onde? O plano da hospedagem e do banco guarda quanto tempo? |
| "Não compartilhamos" | SDKs, analytics, IA, e-mail, mapas, fontes externas, gravação de sessão |
| "Exporte todos os seus dados" | A exportação cobre todas as tabelas com dado da pessoa? |
| "Não conectamos ao seu banco", "é gratuito" | Recurso novo já desmentiu? |
| Lista de fornecedores | Dependências, variáveis de ambiente e domínios da CSP |
| "[a preencher]", "modelo inicial" | Nunca publicar assim |

## 3. LGPD (Lei 13.709/2018)
- **Base legal por finalidade** (art. 7): contrato para prestar o serviço, obrigação legal, legítimo interesse documentado, consentimento para o que é opcional. Sensível (art. 11: saúde, biometria, religião, sexualidade, sindicato, opinião política) exige base mais estrita. Dado financeiro não está nessa lista, mas pesa como risco relevante em incidente.
- **Consentimento** só vale livre, separado e revogável com a mesma facilidade; guarde data e versão do texto. Caixa pré-marcada não vale.
- **Direitos** (art. 18): acesso, correção, exclusão, portabilidade, saber com quem compartilha, revogar. Declaração completa em até 15 dias (art. 19). Prefira botão no app; no mínimo, canal que funciona.
- **Decisão automatizada** (art. 20): explicar critérios e permitir pedir revisão. Vale para bloqueio, crédito, preço e triagem por IA.
- **Criança e adolescente** (art. 14): o **melhor interesse** governa tudo. Criança (até 12 anos incompletos) exige consentimento **específico e em destaque** de um dos pais ou responsável; adolescente (12 a 18) tem proteção reforçada. Colete o mínimo, não condicione o uso do app ou jogo a dar mais dado que o necessário, não faça perfilamento nem anúncio direcionado e só compartilhe no melhor interesse. Detalhes e o que conferir no código: seção 4b.
- **Fim do uso** (arts. 15 e 16): apagar, salvo obrigação legal (fiscal, defesa em processo). Separe o que fica e diga por quê.
- **Fornecedores** (art. 39): contrato de tratamento de dados (DPA) com cada um.
- **Transferência internacional** (arts. 33 a 36, Resolução CD/ANPD 19/2024): banco, hospedagem, IA e e-mail fora do Brasil contam. A União Europeia foi reconhecida como adequada (Resolução CD/ANPD 32/2026). Para outros países, inclusive EUA, o caminho usual são as **cláusulas-padrão da ANPD, sem alteração**; confira se o DPA do fornecedor as inclui. Diga na política o país, a finalidade e o mecanismo.
- **Encarregado** (art. 41, Resolução 18/2024): nome e contato públicos. Agente de pequeno porte (Resolução 2/2022) pode ser dispensado, mas precisa de canal de atendimento, e perde o benefício se fizer tratamento de alto risco.
- **Registro das operações** (art. 37) e, com alto risco, relatório de impacto (art. 38).
- **Incidente**: prazos em `governanca.md` 4.
- **Sanção** (art. 52): até 2% do faturamento no Brasil, limitada a R$ 50 milhões por infração, além de bloqueio de dados e publicidade do caso.

## 4. Outras regras do Brasil

| Regra | Quando | O que conferir |
|---|---|---|
| **Marco Civil** (Lei 12.965/2014, Decreto 8.771/2016) | Todo app de empresa | Guardar registro de acesso (IP, data, hora) por **6 meses**, em sigilo (art. 15); entregar só com ordem judicial. Não guardar mais que o necessário |
| Marco Civil, conteúdo de terceiros (STF, Temas 987 e 533; Decreto 12.975/2026) | Usuário publica, comenta ou anuncia | Canal de denúncia, análise com decisão explicada e contestação, prova guardada. As obrigações variam com o tipo e o porte, e o decreto é questionado no STF: confirme |
| **CDC** (Lei 8.078/1990) | Venda a consumidor; também pequena empresa vulnerável | Oferta cumprida, preço total antes de pagar, cláusula que limita direito em destaque (art. 54), sem dificultar cancelamento |
| **Arrependimento** (CDC art. 49) | Compra pela internet, inclusive **produto digital** | 7 dias, devolução **integral** e sem justificar. Limitar quantas vezes ou só à última compra é arriscado: trate abuso caso a caso. Detalhes na seção 4c |
| **Decreto 7.962/2013** | Venda pela internet | Nome, **CNPJ/CPF, endereço** e contato fáceis de achar; resumo do contrato antes de pagar; confirmação do pedido; arrependimento pela mesma ferramenta da compra |
| Renovação automática | Assinatura | Opção desmarcada, valor e data claros, aviso antes de cobrar, cancelar no próprio app. Lei estadual RJ 11.134/2026. O **PL 4734/2024** (cancelamento imediato, aviso de 30 dias em renovação de 12 meses ou mais, aviso de 3 dias antes do fim do teste grátis) passou na Câmara em dezembro de 2026 e foi ao Senado: **ainda não é lei**, mas já vale construir assim |
| **ECA Digital** (Lei 15.211/2025, Decreto 12.880/2026), em vigor desde 17/03/2026 | App voltado a menores **ou de acesso provável** por eles | Idade verificada de forma confiável para conteúdo impróprio (autodeclaração não basta), proteção por padrão, supervisão dos pais, sem perfilamento para anúncio, sem caixa de recompensa. Multa até R$ 50 milhões por infração |
| **Acessibilidade** (LBI, Lei 13.146/2015, art. 63) | Site de empresa no Brasil | Teclado, contraste, rótulos, leitor de tela; referência ABNT NBR 17225 (web, baseada na WCAG 2.2) |
| **Nota fiscal** | Cobrou, emite | NFS-e de padrão nacional; para ME/EPP do Simples desde 01/11/2026. Peça confirmação ao contador e guarde os dados fiscais mesmo após exclusão da conta |
| **Software** (Leis 9.609 e 9.610/1998) | Todo app | Licença das dependências, fontes e imagens; suporte durante a validade da versão; marca de terceiros |
| Assinatura eletrônica (MP 2.200-2/2001, Lei 14.063/2020) | Aceite e contratos | Guardar quem, quando, versão e IP do aceite |
| Invasão de dispositivo (Código Penal, art. 154-A) | Teste de segurança | Só com autorização escrita do dono |
| **IA** | Assistente, triagem, conteúdo gerado | Ainda sem lei geral: o PL 2338/2023 passou no Senado e tramitava com urgência na Câmara em dezembro de 2026. Valem LGPD art. 20, CDC e direitos autorais. Avise que é IA e deixe caminho para uma pessoa |

## 4b. Crianças, saúde e financeiro — cuidado redobrado
Três públicos/dados em que o erro dói mais e a lei cobra mais. Para cada um: a base legal e, principalmente, **o que conferir no código** (o resto do relatório é texto; aqui é comportamento do app).

### Crianças e adolescentes
- **Base:** ECA (Lei 8.069/1990) — proteção integral e melhor interesse; CONANDA 163/2014 proíbe publicidade **abusiva** dirigida à criança; LGPD art. 14 (seção 3); ECA Digital (Lei 15.211/2025, seção 4) para plataformas. Vale para app infantil **e** para o de "acesso provável" por menores (rede social, jogo, vídeo), mesmo sem ser feito para eles.
- **Conferir no código:** idade verificada de forma confiável quando houver conteúdo impróprio (autodeclaração fraca não basta); fluxo de consentimento de um dos pais para menor de 12, guardado com data e versão; coleta mínima (não pedir mais dado para "liberar" o jogo); **analytics, anúncios e perfilamento desligados** para quem é criança; sem dark pattern, sem caixa de recompensa que estimula gasto; privacidade restritiva por padrão (perfil privado, localização desligada); canal fácil para o responsável ver e apagar os dados.

### Saúde (dado sensível)
- **Base:** LGPD art. 11 — dado de saúde é **sensível**, exige base estrita (consentimento específico ou hipótese legal de saúde); art. 11 §4 e §5 vedam usar ou compartilhar dado de saúde para **vantagem econômica** (ex.: seguradora negar ou precificar cobertura). Prontuário guardado 20 anos (Lei 13.787/2018); telemedicina (CFM 2.314/2022); software que diagnostica pode ser dispositivo médico (Anvisa — seção 5).
- **Conferir no código:** dado de saúde criptografado em repouso e em trânsito; **acesso mínimo e registrado** (quem viu o quê e quando); não mandar para analytics, IA de terceiro ou log; nunca usar para precificação, seguro ou nota de crédito; consentimento separado do restante; retenção e exclusão conforme o prazo legal.

### Financeiro
- **Base:** não entra no rol "sensível" do art. 11, mas é **alto risco** e pesa em incidente. Sigilo bancário (LC 105/2001); Cadastro Positivo e score de crédito (Lei 12.414/2011 — o titular pode saber e **contestar**); Open Finance (consentimento específico, seção 5); cartão de pagamento cai no **PCI DSS** (`governanca.md` 5); negar crédito/limite por decisão automatizada aciona a LGPD art. 20 (explicar e permitir revisão).
- **Conferir no código:** **nunca guardar cartão completo nem CVV** (tokenize no provedor); autenticação forte e 2FA para mover dinheiro, trocar conta de recebimento ou chave Pix; dado bancário criptografado e fora de log; score/crédito explicável e contestável; **nunca pedir a senha do banco** do usuário (Open Finance é por instituição autorizada); limites e registro em toda transação (liga em `abuso-limites.md`, `incidentes-monitoramento.md`).

## 4c. Reembolso em 7 dias, inclusive de produto digital
**A lei:** CDC (Lei 8.078/1990), **art. 49**: em contratação fora do estabelecimento, o consumidor desiste em 7 dias da assinatura ou do recebimento do produto **ou serviço**, e recebe de volta o que pagou, a qualquer título, de imediato e atualizado. O **Decreto 7.962/2013, art. 5º** aplica isso ao comércio eletrônico. Não há lei separada para produto digital: curso, e-book, software, crédito e assinatura entram pela regra geral.

**O que o Decreto exige (art. 5º), e o app precisa cumprir:** informar de forma clara como desistir; aceitar pela **mesma ferramenta da compra**; cancelar os contratos acessórios sem custo; avisar de imediato o banco ou a administradora do cartão para não lançar ou estornar; mandar **confirmação imediata** do pedido.

**O que é discutido:** a lei não traz exceção para conteúdo já acessado, mas há decisões nos dois sentidos quando o comprador recebeu ou consumiu tudo, e sobre o prazo começar só quando o acesso funciona. Não escreva que "produto digital não tem reembolso" nem que o reembolso é garantido em qualquer caso. O padrão mais seguro é **devolver 100% dentro dos 7 dias**. Recusar por uso integral é decisão para advogado, com prova do consumo.

**Não confunda:** arrependimento (7 dias, sem motivo) ≠ defeito ou serviço não entregue (CDC arts. 18 a 20 e 26, outros prazos) ≠ garantia comercial maior dada pelo vendedor, que obriga (art. 30). Compra entre empresas nem sempre é relação de consumo. Venda pela App Store ou Google Play: o estorno passa pela loja, mas o app precisa reagir a ele.

**Conferir no texto:** cláusula "não reembolsável" ou "ao acessar você renuncia aos 7 dias" (cláusula que tira reembolso previsto no CDC é nula, art. 51, II); taxa ou multa descontada; exigência de motivo; crédito na loja no lugar do dinheiro.

**Conferir no código:**
- Botão de desistir na área da compra, sem obrigar a falar com atendente; protocolo e data gravados **no servidor**.
- Prazo calculado no servidor, no fuso do Brasil, a partir da compra **ou da liberação do acesso, o que for mais tarde**. O pedido feito no sétimo dia vale, mesmo processado depois.
- Estorno integral pela API do provedor, com chave de idempotência; soma dos estornos nunca maior que o pago; dois cliques não estornam duas vezes.
- Só o dono da compra pede. Dinheiro volta ao **meio original**, nunca a uma chave Pix digitada na hora: é o golpe clássico com conta invadida.
- Depois do estorno: cancela a renovação, encerra o acesso, desfaz comissão de afiliado e trata a nota fiscal com o contador.
- Abuso (comprar, baixar tudo e devolver em série): registre o consumo, limite download em massa e analise caso a caso; não bloqueie o direito de todos.
- **Testes:** dia 7, dia 8, clique duplo, pedido de outro usuário, compra com cupom, parcelada, no Pix, e webhook de estorno repetido.

## 5. Setores regulados
Se o app entra aqui, avise **antes** de construir: pode exigir autorização, não só ajuste.
- **Dinheiro de terceiros**: receber e repassar, guardar saldo, emprestar ou trocar cripto pode exigir autorização do Banco Central (Leis 12.865/2013 e 14.478/2022). Use a divisão de pagamento do provedor autorizado.
- **Open Finance** (Resolução Conjunta 1/2020): dado vem por instituição autorizada ou agregador contratado; consentimento específico, com prazo e revogação que **chega ao agregador**; confira se o plano contratado permite atender terceiros. Nunca pedir a senha do banco.
- **Investimento**: recomendar ativo é atividade regulada pela CVM.
- **Saúde** (ver 4b): dado sensível, sigilo, prontuário guardado por 20 anos (Lei 13.787/2018), telemedicina (CFM 2.314/2022), software que diagnostica pode ser dispositivo médico (Anvisa).
- **Apostas, sorteios e rifas**: autorização do Ministério da Fazenda (Leis 14.790/2023 e 5.768/1971).
- **Educação, eleição, telecom, transporte e entrega**: procure a norma do setor.

## 6. Leis de outros países
Aplicam-se quando o app **mira** pessoas de lá (idioma, moeda, anúncio, entrega) ou monitora o comportamento delas. Um acesso avulso não basta. Se o app é só para o Brasil, diga isso e não infle o relatório.

| Lei | Vale quando | Diferenças práticas |
|---|---|---|
| **GDPR** (União Europeia) + ePrivacy | Oferta ou monitoramento de pessoas na UE | Consentimento **antes** de cookie não essencial; incidente à autoridade em **72 h**; representante na UE (art. 27), DPA (art. 28), avaliação de impacto (art. 35); multa até 4% do faturamento mundial. A proposta de 96 h (Digital Omnibus) ainda não era lei em dez/2026 |
| **AI Act** (UE), art. 50 | IA oferecida na UE | Avisar que é IA e marcar conteúdo gerado, desde 02/08/2026. Uso de alto risco (emprego, crédito, educação) tem regras próprias mais tarde |
| Outras da UE | Marketplace, loja, software vendido lá | DSA (plataformas), acessibilidade (EAA), Cyber Resilience Act (programas instalados: avisar vulnerabilidade explorada) |
| **UK GDPR, PECR e DUAA 2025** | Reino Unido | Parecido com o GDPR; procedimento de reclamação obrigatório desde 19/06/2026 |
| **CCPA/CPRA** (Califórnia) | Faturamento acima de US$ 26,6 mi, **ou** dados de 100 mil pessoas/lares, **ou** metade da receita com venda de dados | Link para não vender/compartilhar, respeitar o sinal GPC, direitos em 45 dias |
| Outros estados dos EUA | Limites próprios, cerca de 20 estados | Todos os estados têm lei de aviso de vazamento |
| **COPPA** (EUA) | Menores de 13 | Consentimento verificável dos pais antes de coletar |
| Suíça, Canadá (PIPEDA, Lei 25 de Quebec), Argentina, Chile (Lei 21.719), México, Japão, Austrália, Índia (DPDP), China (PIPL) | App mira esse país | Pesquise a versão vigente antes de afirmar; China e outros podem restringir levar dados para fora |

Atender vários países: adote o mais exigente como padrão (consentimento prévio, 72 h, exclusão no app) e trate exceções por região. Entre Brasil e UE há reconhecimento mútuo de adequação desde janeiro de 2026; confira o alcance.

## 7. Conteúdo mínimo dos textos
**Privacidade:** quem é o responsável (nome, CNPJ, contato, encarregado ou canal); dados e finalidade com base legal; fornecedores com país; transferência internacional; IA; prazo por tipo de dado; direitos e como pedir; ANPD; menores; cookies e armazenamento; data da versão.
**Termos:** quem vende; o que é e o que não é; preço, renovação, cancelamento, arrependimento; regras de uso; suspensão com aviso; mudanças com antecedência; foro do consumidor preservado.
**Aceite:** link visível no cadastro, versão e data gravadas **no servidor**; novo aceite quando mudar algo relevante.

Prepare o texto a partir do mapa de dados real e deixe lacuna explícita para o que só o dono sabe (CNPJ, endereço). Não invente dado nem prazo que o sistema não cumpre.

## 8. Entrega
Acrescente ao relatório da auditoria:

```markdown
## Leis e conformidade
Aplicam-se: <leis, e por quê> · Não se aplicam: <e por quê>
| Exigência | Situação | Evidência | O que fazer | Quem |
```
Situação: atende, atende em parte, não atende, não verificado. Ordene por risco a pessoas e por prazo legal. Separe o que é código, o que é texto e o que é advogado ou contador.

**Fontes para confirmar** (conferido em dezembro de 2026): planalto.gov.br/legislacao, gov.br/anpd, normativos.bcb.gov.br, gov.br/senacon, eur-lex.europa.eu, edpb.europa.eu, ico.org.uk, cppa.ca.gov, ftc.gov. Lei muda: antes de afirmar prazo, multa ou vigência, pesquise. Se só achar blog, diga que não confirmou na fonte oficial.
