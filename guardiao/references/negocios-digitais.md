# Frentes de negócio digital (SaaS, loja, assinatura, pagamento, curso)

Playbook por tipo de negócio: o que cada modelo exige de **segurança** e de **lei brasileira**, além das referências gerais. Identifique os modelos que o app usa (pode ter vários) e some os blocos. Isto não substitui `codigo.md`, `banco.md`, `autenticacao.md`, `apis.md`, `abuso-limites.md` e `leis.md` — aponta o que é específico de cada frente.

## 1. Checkout e pagamento (a joia da coroa)
Modelos prontos e textos para o cliente: `pagamento-seguro.md`.

Onde dinheiro troca de mãos, todo erro vira prejuízo direto. Regra de ouro: **o servidor decide o preço e só o webhook do provedor confirma o pagamento.**
- **Preço e total recalculados no servidor**, sempre. Nunca confie em `valor`, `preço`, `total` ou `desconto` vindos do navegador — o cliente edita. Valores em **inteiros (centavos)**, moeda fixada no servidor, sem arredondar no cliente.
- **Confirmação por webhook assinado** do provedor (Stripe, Mercado Pago, Pagar.me, PSP do Pix), não pelo redirect de "sucesso" (o retorno ao navegador é forjável). Verifique a assinatura (HMAC) e **reconsulte o status** na API do provedor antes de liberar. `webhook-sem-assinatura` do scanner cobre o indício.
- **Idempotência:** webhook pode chegar duas vezes; não libere o produto nem credite duas vezes. Use `Idempotency-Key` ao criar a cobrança e uma trava por pedido.
- **Cartão nunca passa por você:** prefira redirecionar para o checkout hospedado; campos em iframe do provedor vêm em seguida; formulário próprio que só "tokeniza" aumenta o escopo PCI. Quem define o questionário é o adquirente. **Nunca** logar, guardar ou trafegar PAN/CVV (`leis.md` 4b, `governanca.md` 5).
- **Máquina de estados no servidor:** criado → pago → entregue/liberado. Não deixe pular etapa (pagar sem criar, liberar sem pagar, reembolsar e manter acesso).
- **Pix:** valide valor e `txid` no webhook do PSP; QR dinâmico; não libere antes da confirmação. Cuidado com comprovante falso enviado por imagem — confirme no PSP, nunca no print.
- **Página de checkout limpa:** script de terceiro (chat, pixel, tag manager) na página de pagamento pode copiar o cartão ou trocar a chave Pix. Deixe só o indispensável, com CSP.
- **Chaves do provedor:** secreta só no servidor, teste e produção separadas, permissão mínima; webhook de teste nunca libera produto em produção.
- **Conta de recebimento:** trocar dados bancários ou chave Pix do vendedor pede 2FA, aviso por e-mail e espera antes do próximo repasse.
- **Fraude e abuso:** 3DS/SCA quando o provedor oferecer; limite de tentativas de cartão por usuário/IP; *velocity checks* (muitas compras iguais, cartões diferentes no mesmo login) — liga em `abuso-limites.md` e no abuso de fluxo (`apis.md` 7). Guarde trilha para contestar chargeback.
- **Reembolso** só pelo servidor, com registro de quem pediu, integral nos 7 dias (`leis.md` 4c); estorno, contestação e *chargeback* chegam por webhook e encerram o acesso.
- **Reconciliação:** registre cada transação e cruze com o provedor; alerta de divergência (`incidentes-monitoramento.md`).

## 2. SaaS multi-inquilino (multi-tenant)
Vários clientes no mesmo banco: o maior risco é **uma empresa ver a outra**.
- **Isolamento por inquilino em TODA consulta** (RLS por `tenant_id`/`org_id`, ou escopo forçado no servidor), não só na tela. Teste vazamento entre duas contas (BOLA/BFLA — `testes-praticos.md`, `scripts/testar_acesso.py`).
- **Papéis por organização** (dono, admin, membro) conferidos no servidor; convite com expiração; remover membro revoga acesso na hora.
- **Limites por plano aplicados no servidor** (assentos, uso, recursos) — a UI esconder o botão não basta.
- **Cobrança** = bloco 3. **Exclusão e portabilidade por conta** (LGPD, `leis.md` 3). Logs e métricas por inquilino, sem misturar dados de um no relatório de outro. Segredos por ambiente, nunca por cliente no código.

## 3. Assinaturas e cobrança recorrente
- **Lei (`leis.md` 4):** renovação automática com opção **desmarcada**, valor e data claros, **aviso antes de cobrar** e cancelamento no próprio app; arrependimento de 7 dias (`leis.md` 4c); preço total antes de pagar.
- **Segurança/lógica:** o **estado do plano no servidor decide o acesso** a cada request, não um campo do cliente. *Dunning*: pagamento falhou → prazo de tolerância → suspende; não corte no primeiro erro nem deixe de cortar nunca. Trial sem virar abuso (um por pessoa/cartão, não infinito trocando e-mail). Cancelamento **revoga de verdade** e não dá acesso retroativo. Webhooks de billing (`invoice.paid`, `subscription.deleted`) idempotentes.

## 4. Comércio online / e-commerce
- **Lei (`leis.md` 4):** Decreto 7.962/2013 (CNPJ/CPF, endereço e contato fáceis de achar, resumo do contrato antes de pagar, confirmação do pedido), arrependimento (4c), oferta cumprida, preço total, nota fiscal.
- **Segurança:** **estoque e preço no servidor** (corrida: não vender além do estoque; dois pedidos simultâneos — `apis.md` 7); cupom, frete e desconto validados no servidor (um cupom por pessoa de verdade, no banco); pedido, endereço e dados só do dono (trocar o id não mostra pedido de outro — BOLA); proteção contra compra em massa/revenda.

## 5. Cursos online e conteúdo pago
- **Acesso verificado no servidor a cada request.** Vídeo e material por **URL assinada com expiração** (não link público nem adivinhável, não `/videos/aula-12.mp4` aberto). Quem não pagou/não está matriculado não baixa.
- **Progresso e certificado íntegros:** calculados no servidor, não forjáveis pelo cliente; se o certificado tem valor, dê um código de verificação público.
- **Lei:** reembolso em 7 dias vale para curso (`leis.md` 4c); a página de venda cumpre o que promete (sem ganho ou resultado garantido). Curso livre não depende de autorização do MEC, mas não pode se apresentar como graduação, técnico ou pós. Aula, trilha e material de terceiros precisam de licença.
- **Área de membros em plataforma ou grupo externo:** quem foi reembolsado ou cancelou sai também de lá.
- **Compartilhamento de conta:** se o modelo não permite, limite sessões simultâneas; senão, aceite como regra de negócio.
- **Aluno menor de idade:** aплique a seção 4b de `leis.md` (ECA, consentimento dos pais, sem perfilamento). Dados de aluno = LGPD.

## 6. Marketplace e conteúdo de usuário
- **Lei:** Marco Civil e responsabilidade por conteúdo de terceiros (`leis.md` 4): canal de denúncia, análise com decisão e contestação, prova guardada. Repasse de dinheiro a vendedores (split) pode exigir provedor autorizado pelo BACEN (`leis.md` 5).
- **Segurança:** upload isolado e servido fora do domínio principal, sem executar (`codigo.md`); nunca renderizar HTML de usuário; avaliação/nota protegida contra fraude; pagamento a terceiros auditado.

## 7. Outras frentes
| Frente | O que costuma falhar |
|---|---|
| App nas lojas, compra dentro do app | Recibo validado **no servidor** com Apple/Google; tratar reembolso e renovação avisados pela loja |
| Afiliados e indicação | Autoindicação, comissão paga antes do prazo de reembolso, link que redireciona para qualquer site |
| Agendamento e reserva | Dois no mesmo horário (trava no banco), reserva em massa sem pagar, agenda que mostra dados de outros clientes |
| Entrega e serviço local | Endereço e telefone visíveis após a entrega; localização do entregador exposta; valor alterado na entrega |
| Comunidade, chat, avaliações | Denúncia e bloqueio, mensagem privada lida por outro, avaliação sem compra |
| Doação e vaquinha | Meta e destino claros, repasse por provedor autorizado, teste de cartão roubado com valores pequenos |
| Download, licença, chave de software | Link com validade, chave gerada no servidor e revogável após estorno |
| API vendida por uso | Medição no servidor, teto de gasto do cliente, chave revogável, fatura que bate com o registro |
| Marketing por e-mail e WhatsApp | Consentimento guardado, sair com um clique, lista não exportável por qualquer funcionário |
| Sorteio, aposta, investimento, crédito, saúde | Pode exigir **autorização** antes de lançar: `leis.md` 5 |

Frente que não está aqui: use as seis perguntas do passo 3 da skill e o `modelo-ameacas.md`, e procure a norma do setor.

## 8. Leis do ambiente digital no Brasil, por frente
Todas detalhadas em `leis.md`; aqui o índice para não esquecer nenhuma:
- **Qualquer app de empresa:** LGPD (3), Marco Civil — guarda de registros 6 meses (4), acessibilidade LBI (4), textos de privacidade e termos (7).
- **Vende a consumidor:** CDC, Decreto 7.962, renovação automática, nota fiscal (4), reembolso em 7 dias (4c).
- **Recebe pagamento:** PCI (checkout, bloco 1; `governanca.md` 5), BACEN/pagamentos e Open Finance, decisão automatizada de crédito (4, 4b, 5).
- **Crianças, saúde, financeiro:** `leis.md` 4b.
- **Usa IA / mira outros países:** `leis.md` 4 (IA) e 6.

## No laudo
Diga quais frentes o app tem e, por frente, o que está coberto e o que falta — separando o que é **código** (preço no servidor, webhook assinado, isolamento), o que é **texto/lei** (renovação, arrependimento, nota) e o que é **advogado/contador**. Priorize sempre o que toca dinheiro e dado de outro usuário.
