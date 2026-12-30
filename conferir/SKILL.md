---
name: conferir
description: Confere de verdade se uma mudança funciona antes de dizer "pronto". Segue o clique até o banco, procura botão que não faz nada, erro escondido, tela que quebrou ao lado e teste que não prova nada, e relata o que foi e o que não foi verificado. Use quando o usuário disser "confere", "funciona mesmo?", "terminou?", "testa tudo", "o botão não faz nada", "arrumou uma coisa e quebrou outra", e antes de concluir funcionalidade ou correção que mexe em mais de um arquivo, em dados ou em dinheiro.
---

# Conferir

"Pronto" quer dizer que alguém viu funcionando. Compilar não é funcionar, e a IA que escreveu o código tende a confirmar o próprio engano. Seu trabalho aqui é tentar provar que **não** está pronto.

Use na proporção da mudança: trocar um texto pede uma olhada; mexer em pagamento pede tudo.

## Antes de mexer
Em mudança que toca vários lugares, saiba responder:
- **O que foi pedido?** Copie as palavras da pessoa; é com elas que você compara no fim.
- **Quem usa isto?** Procure todos os usos da função, do campo, da tabela ou do componente.
- **O que não pode mudar?**

Projeto sem commit recente: sugira salvar antes. É o botão de desfazer.

## Conferir
### 1. Verificações do projeto
Descubra os comandos no `package.json`, no README ou no CI e rode os que existirem: tipos, lint, testes, build. Leia a saída. Falha que já existia antes: confirme numa cópia limpa e diga; não esconda. Não desligue regra nem pule teste para passar.

### 2. O clique até o fim
Para cada botão, formulário ou link alterado, siga o caminho inteiro: **clique → função → chamada → servidor → banco → resposta → tela**. Procure:

| Problema | Como aparece |
|---|---|
| Caminho morto | Botão sem ação, função nunca chamada, rota inexistente |
| Desfaz sozinho | Duas ações seguidas e a segunda apaga o efeito da primeira |
| Corrida | Resposta antiga chega depois da nova; dois cliques criam dois registros |
| Valor velho | A função usa o dado de quando a tela abriu |
| Sem saída | Entra em "carregando" e nunca sai quando dá erro |
| Efeito intrometido | Um `useEffect` reescreve o que a pessoa acabou de mudar |
| Só na tela | Mostra "salvo", mas recarregou e sumiu |

### 3. Falha escondida
`catch` vazio, `.catch(() => [])` que troca erro por lista vazia, chamada sem tempo limite, gravação em duas etapas que para no meio. Para cada um: a pessoa fica sabendo? Alguém fica sabendo?

### 4. Usar de verdade
Com o app rodando em ambiente de teste, faça o caminho principal e depois: campo vazio, texto enorme, clique duplo, recarregar no meio, voltar, sem internet, tela de celular, primeira vez sem dado nenhum. Abra o console e a aba de rede. **Recarregue depois de salvar**: é o teste mais barato que existe. Nunca teste com dados ou dinheiro reais.

### 5. O que está ao lado
Volte aos usos encontrados no começo e abra os principais. Procure o irmão: arrumou em criar, e em editar? No computador, e no celular? Campo novo entrou no banco, na consulta, no tipo **e** na tela?

### 6. O teste prova?
Correção de erro pede um teste que **falha sem ela**. Desfaça a correção por um instante ou rode contra a versão anterior: se continuar passando, o teste não serve. Dado inventado precisa ter o mesmo formato do real.

### 7. Outros olhos
Mudança grande ou delicada: se os agentes `revisor-de-codigo` e `revisor-de-seguranca` estiverem instalados, chame-os com os arquivos e o pedido, sem explicar por que você acha que está certo. Login, dado pessoal ou pagamento: use a skill `guardiao`.

## Relatar
Comece pela resposta: funciona ou não. Depois:
- **Verificado:** o que fez e o que viu ("criei um pedido, recarreguei e ele continuou lá"), não "deve funcionar".
- **Não verificado:** e por quê (sem chave, sem celular, precisa do banco real).
- **Achei no caminho:** problema antigo ou fora do pedido. Conte; não conserte sem perguntar.

Achou erro que faz parte do pedido: corrija e confira de novo. Faltou verificar algo que importa: não diga "pronto", diga "falta conferir X".
