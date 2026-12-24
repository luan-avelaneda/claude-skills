# Revisão de código

Índice: 1 Dados de outros · 2 Entrada · 3 Injeção · 4 XSS · 5 CSRF/CORS · 6 SSRF · 7 Upload · 8 Pagamento e webhook · 9 Lógica e concorrência · 10 Segredos · 11 Erros · 12 Dependências

## 1. Ver ou mudar dados de outra pessoa
A falha mais comum e a mais cara. Procure todo ID vindo de URL, corpo, query ou cabeçalho.
```ts
// ruim: qualquer logado lê qualquer pedido
db.pedido.findUnique({ where: { id } })
// bom: o dono faz parte da busca; não achou = 404
db.pedido.findFirst({ where: { id, usuarioId: usuario.id } })
```
- Confira também IDs aninhados (`itemId` pertence ao `pedidoId`?), listagens, busca, exportação, PDF, imagens, URLs assinadas e `usuarioId` recebido do cliente.
- UUID dificulta adivinhar, mas não é permissão: links vazam. Link público deve ter token aleatório longo, validade e revogação.
- Rotas `/admin`: checagem na página **e** em cada ação ou API que ela chama. Server Action é endpoint público, mesmo sem link na tela.

## 2. Entrada
Esquema no servidor (Zod, Pydantic) com tamanho máximo e lista fechada de campos. `update(req.body)` permite enviar `papel: "admin"`. Em Mongo, exija string para barrar `{ "$ne": null }`. Limite tamanho do corpo, itens por lista e página.

## 3. Injeção
- SQL: parâmetros sempre. Nome de coluna ou ordenação: mapa fechado de opções. `$queryRaw` com template do Prisma é seguro; `$queryRawUnsafe` e `sql.raw` não.
- supabase-js: `.eq()` é seguro; `.or(\`nome.ilike.%${q}%\`)` permite injetar condições. Use filtros separados ou função no banco.
- Sistema: `execFile` com lista de argumentos, nunca shell com texto.
- Caminho: resolva e confirme que continua dentro da pasta-base.
- Desserialização: não use `pickle`, `yaml.load`, `unserialize` (PHP) ou `ObjectInputStream` com dado externo, pois executam código. Use JSON com esquema. Em JS, barre `__proto__`/`constructor` ao mesclar objetos.
- CSV exportado: célula iniciada por `= + - @` vira fórmula no Excel; prefixe com aspa simples.

## 4. XSS
React escapa texto, mas não `dangerouslySetInnerHTML`, `href={url}` (`javascript:`), markdown com HTML nem resposta de IA. Sanitize com DOMPurify e aceite só `http(s)`/`mailto`. JSON dentro de `<script>`: escape `<`. CSP é a segunda barreira.

## 5. CSRF e CORS
Login por cookie: `SameSite=Lax`, nenhuma alteração via GET, conferir `Origin` em rotas que alteram dados. CORS: lista exata de origens; nunca devolver a origem recebida junto com credenciais. CORS não protege contra bots, só navegadores obedecem.

## 6. SSRF: o servidor busca uma URL do usuário
Vale para preview de link, importar imagem, webhook configurável e ferramenta de IA. Prefira lista de domínios. Se precisar ser aberto: só `https`, resolver o DNS e barrar IPs privados, loopback e `169.254.169.254`, conectar ao IP validado, revalidar a cada redirecionamento, limitar tempo e tamanho.

## 7. Upload
Limite de tamanho no servidor/bucket, tipo conferido pelo conteúdo, nome gerado por você, bucket privado, cota por usuário. SVG e HTML executam script: recuse ou sirva como download em outro domínio. Reprocessar imagens remove GPS e conteúdo escondido.

## 8. Pagamento e webhook
- Preço e quantidade vêm do banco. O navegador manda só o ID do produto.
- Liberação só por webhook **com assinatura verificada** sobre o corpo bruto, comparação em tempo constante e janela de tempo. A página `/sucesso` não prova nada.
- Guarde o ID do evento com `unique` para não creditar duas vezes. Confira valor, moeda e status, consultando o provedor se necessário (no Mercado Pago, consulte o pagamento pelo ID).
- Trate reembolso, contestação e cancelamento.

## 9. Lógica e concorrência
"Ler saldo, conferir, gravar" falha com dois cliques simultâneos. Faça atômico: `update ... set saldo = saldo - $1 where id = $2 and saldo >= $1` e confira as linhas afetadas. Vale para cupom, estoque, vaga, convite e crédito grátis. Teste negativo, zero, decimal e etapa pulada.

## 10. Segredos
- `NEXT_PUBLIC_`, `VITE_`, `EXPO_PUBLIC_`, `REACT_APP_` são públicos por definição. App mobile e desktop também: tudo no pacote pode ser extraído.
- Módulos de servidor: `import "server-only"`. Não passe objeto inteiro do banco a componente do cliente; os campos vão no HTML.
- Vazou: 1) gerar nova, 2) atualizar ambientes, 3) revogar a antiga, 4) conferir uso indevido. Reescrever o histórico do git é opcional e não substitui a revogação.
- Chaves públicas por natureza (mapa, Firebase web, publicável): restrinja por domínio/app e cota.

## 11. Erros
Resposta genérica com um código; detalhe só no log, sem senha, token, cartão ou CPF. Exceção em checagem de acesso nega o acesso.

## 12. Dependências
Lockfile versionado e `npm ci`. Corrija vulnerabilidade alcançável primeiro; não use `npm audit fix --force` às cegas. Confirme que o pacote existe e é o certo: IA inventa nomes, e criminosos os registram. Espera de alguns dias para versões novas reduz risco de pacote sequestrado (`min-release-age=7` no `.npmrc`, npm 11.10+; `minimumReleaseAge` em minutos no pnpm), mas faça exceção para correção de segurança urgente.
