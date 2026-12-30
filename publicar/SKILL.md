---
name: publicar
description: Leva uma versão ao ar com segurança e sabe voltar atrás. Confere o que falta, põe banco, variáveis e código na ordem certa, prepara a volta, acompanha depois de publicar e pede confirmação antes de mexer em produção. Use quando o usuário disser "vou publicar", "faz o deploy", "coloca no ar", "sobe a versão", "posso dar merge?", "deu erro depois que publiquei", "volta a versão anterior", ou quando houver migration, variável nova ou troca de chave a caminho da produção.
---

# Publicar

Quase todo susto em publicação vem de ordem errada (o código chega antes do banco), de variável esquecida ou de não saber voltar. Resolva os três antes.

## Regras
- **Nada em produção sem um sim para aquela ação.** Diga o que vai mudar, em qual projeto, o efeito e como desfazer. O sim para publicar não vale para apagar dado ou trocar chave.
- **Descubra o que publica sozinho.** Em muitos projetos, juntar na branch principal **é** publicar. Olhe a configuração antes de sugerir o merge.
- **Confira o alvo.** Mostre o projeto e o ambiente ligados antes de rodar. Metade dos acidentes é o comando certo no lugar errado.
- Nunca peça chave no chat nem mostre valor de variável. Trabalhe com os nomes.

## 1. Pode ir?
Junte evidência, não impressão:

| Item | Como saber |
|---|---|
| Verificações passam | Tipos, testes e build desta versão exata |
| Funciona usando | Skill `conferir`, ou o link de prévia aberto e testado |
| Segurança | Skill `guardiao` se mexeu em login, dados, pagamento, upload ou IA |
| Variáveis | Compare os nomes usados no código com os do painel de **produção** |
| Banco | Migrations pendentes listadas e ensaiadas em cópia |
| Volta | Existe versão anterior boa e um backup recente |
| Alguém fica sabendo | Alerta de erro e de site fora do ar ligados |

Falta item de segurança, banco ou volta em app com usuários: a resposta é **ainda não**, mesmo que o resto esteja perfeito. O que não deu para checar entra como "não verificado", nunca como "ok".

## 2. Ordem
1. **Backup** do banco, se houver migration. Confirme que ele existe e tem conteúdo.
2. **Variáveis** novas no painel de produção.
3. **Migration que só acrescenta** (tabela, coluna opcional, índice). O código antigo precisa continuar funcionando com ela.
4. **Código.**
5. **Migration que remove**, só em outra publicação, dias depois.

Renomear ou apagar coluna junto com o código derruba o app no meio do caminho. Se a skill `guardiao` estiver instalada, o passo a passo está em `references/banco.md`, "Mudar o banco sem derrubar o app".

O app deve conferir as variáveis ao iniciar e parar com uma mensagem clara dizendo o **nome** da que falta; melhor falhar na publicação do que no cliente.

Mudança arriscada: libere primeiro para você ou para poucos, com uma chave de liga e desliga. Evite sexta à noite e véspera de feriado, a não ser para corrigir algo grave.

## 3. Como voltar
Escreva antes de publicar, com o comando ou o caminho no painel:
- **Código:** republicar a versão anterior (Vercel e Cloudflare fazem em um clique).
- **Banco:** migration não volta junto com o código. Por isso a regra de só acrescentar: a versão antiga roda no banco novo.
- **Quando voltar:** não consegue entrar, não consegue pagar, dado errado sendo gravado. Volte primeiro, investigue depois.

## 4. Depois de publicar
Nos primeiros 15 minutos, no site real e sem dados de clientes:
1. Abre? Está na versão nova? Imagens e scripts carregam? Há erro no console?
2. Entrar, fazer a ação principal, sair. Também no celular.
3. Pagamento: confirme no painel do provedor que o aviso (webhook) chegou e foi aceito.
4. Registros de erro e lentidão comparados com antes.

Olhe de novo no dia seguinte: tarefa agendada, cobrança e e-mail só aparecem depois.

## 5. Relatar
**No ar** ou **não publicado**, a versão, o que foi conferido funcionando, o que a pessoa ainda precisa fazer (com o caminho no painel) e como voltar. Publicação concluída no painel não é o mesmo que site funcionando: diga qual dos dois você viu.
