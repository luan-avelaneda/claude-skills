# claude-skills

Skills, agentes e travas para o Claude Code, para quem programa com IA, do primeiro app ao time experiente.

## Instalar

```bash
npx skills add luan-avelaneda/claude-skills --skill guardiao -g -a claude-code
```

Troque `guardiao` pelo nome da skill. Sem `-g`, instala só no projeto atual.

## Segurança e qualidade

| Skill | Para quê | Diga |
|---|---|---|
| [guardiao](guardiao/) | Audita e corrige a segurança do app; traz a trava para a IA que programa | "rode o guardião" |
| [conferir](conferir/) | Prova que a mudança funciona antes de dizer "pronto" | "confere se funciona mesmo" |
| [publicar](publicar/) | Leva ao ar na ordem certa e sabe voltar atrás | "vou publicar" |
| [acessibilidade](acessibilidade/) | Site que todos conseguem usar | "revise a acessibilidade" |

## Agentes

Ajudantes que recebem uma tarefa e trabalham com a cabeça limpa. Os três só leem: não editam, não executam comandos e não acessam a rede.

| Agente | Faz |
|---|---|
| [planejador](agentes/planejador.md) | Monta o plano antes de programar |
| [revisor-de-codigo](agentes/revisor-de-codigo.md) | Procura erros reais no que mudou |
| [revisor-de-seguranca](guardiao/agentes/revisor-de-seguranca.md) | Procura brechas no que mudou |

Copie os que quiser para `.claude/agents/` do projeto, ou `~/.claude/agents/` para todos.

## Design

Não sabe qual usar? Comece por **ask-emil** (movimento e acabamento) ou **impeccable** (interface em geral).

- **Criar:** frontend-design, design-taste-frontend, prototype, ui-research, pick-ui-library
- **Acabamento:** emil-design-eng, apple-design, impeccable, mobile-native, taste-copywriting, learn-taste
- **Movimento:** animate, animate-expo, choreograph, gestures, interrupt-ui, review-animations, improve-animations, remove-animations, find-animation-opportunities, animation-performance, animation-vocabulary
- **Testar a tela:** break-ui, fix-layout-shift
- **Outras:** ask-sonner, write-swift, find-skills

## Privacidade

As skills de segurança e qualidade, os agentes e a trava não enviam nem guardam nada: sem telemetria, sem registro de sessões, sem histórico. O resultado aparece na sua conversa e só vira arquivo se você pedir, no seu projeto. As skills de design são de terceiros e seguem as regras dos seus autores; algumas usam a internet para baixar o próprio programa ou imagens. Este repositório é público e não contém análise de nenhum app.

## Créditos

Parte das ideias de `conferir`, `publicar`, `acessibilidade`, dos agentes e da trava veio do estudo de [ECC (Everything Claude Code)](https://github.com/affaan-m/ECC), de Affaan Mustafa, licença MIT. Foram reescritas para cá, sem copiar código e sem as partes que registram o uso. As skills de design têm autores próprios; veja a pasta de cada uma.
