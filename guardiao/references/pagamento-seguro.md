# Pagamento seguro: construir, explicar e orientar

Índice: 1 Por que não guardar cartão nem senha · 2 Construir com os modelos · 3 Textos para o cliente · 4 Só publique se for verdade · 5 Dicas para o cliente · 6 Dicas para quem vende

O que revisar em cada tipo de negócio está em `negocios-digitais.md`; reembolso, em `leis.md` 4c; PCI, em `governanca.md` 5.

## 1. Por que não guardar cartão nem senha
**O que não existe não vaza.** Se o app for invadido, quem entrou encontra o pedido, não o cartão.

| Dado | Onde fica | O que o app guarda |
|---|---|---|
| Número, validade e CVV | Digitados na página do provedor de pagamento | Nada. No máximo bandeira e 4 últimos dígitos, se o provedor devolver |
| CVV depois da compra | Em lugar nenhum: a regra do setor proíbe guardar após a autorização | Nada |
| Cartão para a próxima compra | Cofre do provedor | Uma referência (token) que só funciona com a chave secreta daquela conta |
| Senha do banco, senha do cartão, código por SMS | Só com a pessoa e o banco dela | Nada, e o app nunca pede |
| Senha de acesso ao app | Serviço de login, como hash: um resumo que não se desfaz | Nada legível. Nem o dono consegue ver |
| Chave Pix de quem paga | Banco da pessoa | Só o identificador da transação |

Também é bom negócio: menos exigência de PCI, menos coisa para proteger e menos dano em caso de incidente. Ganhos que **não** vêm daí: o app ainda precisa proteger nome, e-mail, endereço e histórico de compras.

## 2. Construir com os modelos
- `assets/pagamentos.sql`: pedido com preço do banco, cupom por pessoa, confirmação sem duplicar, acesso, reembolso em 7 dias e alertas. Não tem coluna de cartão nem de senha. Testado com chamadas simultâneas em `testes/sql.sh`.
- `assets/webhook-pagamento.ts`: confere a assinatura do Mercado Pago, consulta o pagamento na API e só então libera ou estorna. Para outro provedor, troque a verificação e o `consultar`.

São modelos: adapte, teste no ambiente de testes do provedor e confira a documentação atual. Assinatura recorrente não está pronta neles; use a do provedor e aplique as mesmas regras.

Ao integrar: 1) `p_usuario` vem da sessão, nunca do corpo; 2) o ID do pedido vai como referência externa na cobrança; 3) no estorno, use o `estorno` devolvido como chave de idempotência; 4) limite tentativas de compra por usuário e IP (`abuso-limites.md`); 5) alguém recebe aviso quando `pagamentos.alertas` tiver linha.

## 3. Textos para o cliente
Curtos, perto do botão de pagar. Troque o que está entre `< >`.

**Ao lado do botão**
> 🔒 Pagamento processado por <provedor>. Não vemos nem guardamos o número do seu cartão.

**"Meu cartão fica salvo aqui?"**
> Não. Você digita os dados na página segura do <provedor>, empresa especializada em pagamentos. Nós recebemos só a confirmação de que a compra foi aprovada. Assim, mesmo que alguém invadisse nosso sistema, seu cartão não estaria lá.

**"Vocês têm acesso à minha senha?"**
> Não. Sua senha é guardada de forma embaralhada, que nem nossa equipe consegue ler. Se esquecer, você cria outra. Nunca pedimos sua senha, a senha do banco nem códigos recebidos por SMS ou WhatsApp.

**Reembolso**
> Comprou e mudou de ideia? Você tem 7 dias para desistir, sem explicar o motivo. Vá em <caminho no app> e receba 100% de volta, no mesmo meio de pagamento. O acesso é encerrado quando você pede.

**Confirmação de compra (e-mail)**
> Recebemos seu pagamento de <valor>. Pedido <número>. Não reconhece esta compra? Fale conosco por <canal oficial> e avise seu banco. Nunca pediremos senha ou código por mensagem.

## 4. Só publique se for verdade
Frase de segurança falsa é propaganda enganosa e piora o incidente. Antes de colocar o texto no ar, prove:

| Frase | Prova |
|---|---|
| "Não guardamos seu cartão" | Nenhum campo de cartão no app fora do provedor; nada em banco, log, analytics ou gravação de tela |
| "Não vemos o cartão" | Página do provedor ou campo dele em iframe. Se o número passa pelo seu servidor, a frase é falsa |
| "Senha embaralhada" | Serviço de login conhecido ou Argon2id/bcrypt no código (`autenticacao.md`) |
| "Reembolso em 7 dias pelo app" | O botão existe e foi testado até o dinheiro voltar |
| "Excluímos seus dados" | `leis.md` 2 |

Não escreva "100% seguro", "impossível de invadir", "certificado PCI" ou "criptografia militar". Selo só o que o emissor autorizou, e com link que confirma.

## 5. Dicas para o cliente
Boas para a página de ajuda ou o e-mail de boas-vindas:
- Confira o endereço do site antes de digitar qualquer coisa: <domínio>.
- Use senha diferente em cada site, com um gerenciador, e ligue a verificação em duas etapas.
- No Pix, confira o **nome de quem recebe** antes de confirmar.
- Prefira cartão virtual em compra pela internet e ligue o aviso de compra no app do banco.
- Nunca passe código recebido por SMS ou WhatsApp, nem para "o suporte".
- Desconfie de urgência, desconto exagerado e pedido para pagar por fora do app.
- Caiu em golpe com Pix? Avise o banco **na hora** pelo app e peça a contestação (MED); guarde as provas.

## 6. Dicas para quem vende
- 2FA e senha própria nas contas do provedor, do banco, do e-mail e do domínio; um acesso por funcionário, com o mínimo.
- Libere só pelo que aparece **no provedor**. Print de comprovante não vale.
- Pedido para trocar a conta de recebimento: confirme por outro canal, com quem você já conhece.
- Devolva só ao meio original. "Paguei a mais, devolve nesta outra chave" é golpe.
- Muitas tentativas pequenas seguidas = teste de cartão roubado: limite e ligue o antifraude.
- Toda semana, compare vendas do app com as do provedor.
- Tenha escrito quem faz o quê se algo vazar (`incidentes-monitoramento.md`).
