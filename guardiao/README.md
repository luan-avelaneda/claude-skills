# Guardião

Skill de segurança para o Claude Code: audita, corrige e acompanha apps feitos com ou sem IA.

## Instalar

Para todos os seus projetos:

```bash
npx skills add luan-avelaneda/claude-skills --skill guardiao -g -a claude-code
```

Sem `-g`, instala só no projeto atual.

## Usar

- `/guardiao`: audita o projeto aberto, mostra o que pretende corrigir e corrige o que você confirmar
- `/guardiao só analise, não altere nada`
- `/guardiao vou começar um app de agendamento, me ajude a escolher a stack`
- `/guardiao minha chave da OpenAI vazou`
- `/guardiao confira LGPD e as leis que se aplicam ao meu app`
- `/guardiao me guie do zero até publicar`
- `/guardiao meu app já está pronto, veja o que falta`
- `/guardiao revise o que eu mudei`
- `/guardiao instale a trava da IA neste projeto`
- `/guardiao posso deixar este repositório público?`
- `/guardiao revise meu checkout, assinatura e reembolso de 7 dias`
- `/guardiao use a equipe`: vários agentes com funções separadas e um cético que contesta os achados (gasta mais do seu plano)

Também funciona em linguagem comum: "rode o guardião", "meu app está seguro?".

Sem instalar, cole no Claude Code:

> Siga a skill em https://github.com/luan-avelaneda/claude-skills/tree/main/guardiao neste projeto

## Correção com a sua permissão

Com acesso (MCP, CLI logada), ele também corrige banco, hospedagem, login e DNS, não só código. Antes de alterar, mostra o que vai mudar, onde e como desfazer, e espera o seu sim. Apagar dados, trocar chaves e publicar pedem sempre uma confirmação própria. Dê o menor acesso possível e nunca cole senha ou chave no chat.

## Trava para a IA que programa

Um hook que barra comandos perigosos antes de rodarem: apagar a pasta errada, mostrar o `.env`, pular verificações. Antes de `push --force`, `DROP TABLE` ou publicar no ar, ele pergunta. Peça "instale a trava do guardião neste projeto". Funciona só na sua máquina, sem registro e sem internet. Detalhes e limites em `references/ia-que-programa.md`.

O agente `agentes/revisor-de-seguranca.md` revisa mudanças sem poder editar nada. Para usar, copie para `.claude/agents/`.

## Privacidade

A skill não guarda nada: nem análise, nem nome do app, nem histórico. Cada uso começa do zero, com o projeto aberto. O resultado aparece na conversa e só vira arquivo se você pedir, no **seu** repositório.

## Limites

Ela reduz riscos, mas não garante ausência de falhas nem vigia o app sozinha. Para dados de saúde, financeiros ou de crianças, contrate também um pentest profissional. A análise de leis não substitui advogado.

## Testes

```bash
python3 testes/test_scripts.py && python3 testes/test_trava.py && bash testes/sql.sh && node --test testes/*.test.ts
bash testes/bancos.sh   # precisa de Docker
```
