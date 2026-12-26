# Guardião

Skill de segurança para o Claude Code: audita, corrige e acompanha apps feitos com ou sem IA.

## Instalar

Para todos os seus projetos:

```bash
npx skills add luan-avelaneda/claude-skills --skill guardiao -g -a claude-code
```

Sem `-g`, instala só no projeto atual.

## Usar

- `/guardiao`: audita e corrige o projeto aberto
- `/guardiao só analise, não altere nada`
- `/guardiao vou começar um app de agendamento, me ajude a escolher a stack`
- `/guardiao minha chave da OpenAI vazou`
- `/guardiao confira LGPD e as leis que se aplicam ao meu app`
- `/guardiao me guie do zero até publicar`
- `/guardiao meu app já está pronto, veja o que falta`
- `/guardiao revise o que eu mudei`
- `/guardiao revise meu checkout, assinatura e reembolso de 7 dias`
- `/guardiao use a equipe`: vários agentes com funções separadas e um cético que contesta os achados (gasta mais do seu plano)

Também funciona em linguagem comum: "rode o guardião", "meu app está seguro?".

Sem instalar, cole no Claude Code:

> Siga a skill em https://github.com/luan-avelaneda/claude-skills/tree/main/guardiao neste projeto

## Privacidade

A skill não guarda nada: nem análise, nem nome do app, nem histórico. Cada uso começa do zero, com o projeto aberto. O resultado aparece na conversa e só vira arquivo se você pedir, no **seu** repositório.

## Limites

Ela reduz riscos, mas não garante ausência de falhas nem vigia o app sozinha. Para dados de saúde, financeiros ou de crianças, contrate também um pentest profissional. A análise de leis não substitui advogado.

## Testes

```bash
python3 testes/test_scripts.py && bash testes/sql.sh && node --test testes/*.test.ts
bash testes/bancos.sh   # precisa de Docker
```
