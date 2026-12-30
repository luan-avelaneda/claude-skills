---
name: acessibilidade
description: Deixa sites e apps utilizáveis por todos, inclusive quem usa leitor de tela, só teclado, zoom ou tem baixa visão, seguindo WCAG 2.2 AA e as normas brasileiras. Audita, corrige e testa contraste, formulários, foco, botões, modais e avisos. Use quando o usuário disser "acessibilidade", "a11y", "WCAG", "leitor de tela", "contraste", "navegar por teclado", "Lei Brasileira de Inclusão", e ao criar formulário, menu, modal, abas ou botão só com ícone.
---

# Acessibilidade

Pergunta que guia tudo: **alguém consegue entrar, fazer o principal e sair sem mouse, sem enxergar a tela ou com a letra em 200%?**

É também obrigação: o art. 63 da Lei Brasileira de Inclusão (Lei 13.146/2015) exige acessibilidade em sites de empresas com sede ou representação no Brasil. A lei não cita uma norma específica; as referências técnicas são a WCAG 2.2 nível AA e a ABNT NBR 17225:2025. Isto não é parecer jurídico.

## Corrigir na ordem do que mais bloqueia
Comece pelas telas de cadastro, login, compra e cancelamento.

1. **Elemento certo.** `button` para ação, `a` para ir a outro lugar, `label` ligado ao campo, um `h1`, `main` e `nav`. `div` com `onClick` não recebe teclado nem é anunciada. Prefira o HTML nativo; ARIA errado é pior que nenhum.
2. **Nome.** Botão só com ícone precisa de `aria-label` ("Fechar"), e o ícone, de `aria-hidden="true"`. O nome falado contém o texto que aparece.
3. **Teclado.** Tudo funciona com Tab, Enter, Espaço, Esc e setas em menus e abas. A ordem segue a leitura, o foco é sempre visível e não fica atrás de cabeçalho fixo. Nunca `outline: none` sem algo no lugar.
4. **Formulário.** Rótulo sempre visível (placeholder não é rótulo). Erro em texto, ao lado do campo, dizendo como corrigir, ligado por `aria-describedby` e com `aria-invalid`. `autocomplete` certo. Permita colar senha e código, e não peça de novo o que já foi informado.
5. **Contraste.** Texto 4,5:1; texto grande, ícones e bordas de campo 3:1. Confira claro e escuro, texto sobre imagem e texto de apoio. Informação nunca só por cor.
6. **Modal e menu.** O foco entra ao abrir, não escapa para o fundo, Esc fecha e o foco volta ao botão de origem. `<dialog>` com `showModal()` resolve quase tudo.
7. **Avisos.** "Salvo", "erro" e "carregando" precisam ser anunciados: `role="status"` para o comum, `role="alert"` só para urgente. O elemento já existe vazio na página antes da mensagem.
8. **Tamanho e zoom.** Alvo de toque de 24×24 px no mínimo da norma; mire em 44×44. Com zoom de 400%, sem rolagem lateral nem texto cortado. Não bloqueie o zoom.
9. **Imagem, vídeo e movimento.** `alt` com a função da imagem, vazio se for enfeite; legenda em vídeo; respeitar `prefers-reduced-motion`; nada piscando mais de 3 vezes por segundo; arrastar sempre com alternativa por botão.
10. **Página.** `lang="pt-BR"`, título único por tela, link para pular ao conteúdo.

```html
<label for="email">E-mail</label>
<input id="email" type="email" autocomplete="email" required aria-invalid="true" aria-describedby="email-erro">
<p id="email-erro">Falta o @. Exemplo: nome@exemplo.com</p>
```

No celular: React Native `accessibilityLabel`, `accessibilityRole`, `accessibilityState`; iOS `accessibilityLabel` e traits; Android `contentDescription` e semantics. Alvos de 44 pt no iOS e 48 dp no Android. Respeite o tamanho de letra do sistema.

## Testar
1. **Automático:** axe ou Lighthouse, se já existirem no projeto ou a pessoa aceitar instalar. Pegam só uma parte; nota 100 não é "acessível".
2. **Só teclado:** guarde o mouse e faça o caminho principal inteiro.
3. **Leitor de tela:** VoiceOver (Mac e iPhone), NVDA (Windows, gratuito) ou TalkBack (Android).
4. **Zoom** de 200% e 400%, e tela de 320 px.
5. **Pessoas com deficiência**, quando o público ou o risco for grande. Nada substitui.

Ao corrigir, mantenha o visual do projeto: acessível não é feio. Mudou cor da marca, mostre antes. Desconfie de botão pronto que "deixa o site acessível": ele não conserta o código.

## Relatar
Quem fica bloqueado e em qual tarefa, onde (`arquivo:linha`), a correção e como foi testado. Separe o que foi visto funcionando do que foi só lido. Não diga "100% acessível" nem "em conformidade com a lei"; diga o que passou e o que falta.
