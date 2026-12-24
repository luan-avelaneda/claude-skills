# Ataques em massa, bots e custo

A pergunta de cada recurso é: **"se um robô chamar isto 100 mil vezes hoje, o que quebra e quanto custa?"**

## Camadas
| Camada | Segura | Não segura |
|---|---|---|
| Borda (Cloudflare, Vercel) | Volume, DDoS, IPs ruins | Quem chama o Supabase direto; bots com muitos IPs |
| Captcha / BotID | Cadastro e login automáticos | Pessoa real mal-intencionada |
| Limite por usuário no servidor | Conta abusando da API | Criação de muitas contas |
| Limites no banco (`assets/limites.sql`) | Enchente de linhas, corrida, chamada direta | Volume bruto de rede |
| Orçamento e teto no provedor | A conta no fim do mês | — |

DDoS volumétrico se resolve na borda, nunca no código. Não diga que o app ficou "à prova de DDoS".

## Pontos de partida
Ajuste ao uso real, olhando logs quando houver, e diga ao usuário que são estimativas.

| Ação | Limite inicial | Se o limitador cair |
|---|---|---|
| Login | 5/min por conta e 20/min por IP | nega |
| Cadastro | 5/hora por IP + captcha | nega |
| Recuperar senha, enviar código | 3/hora por destino, 10/hora por IP | nega |
| Enviar SMS/e-mail | cota diária por usuário e global | nega |
| Chat com IA | 8/min, cota diária em mensagens e tokens | nega |
| Criar registros | 30/min + teto total por usuário | nega |
| Upload | 10/min + cota de espaço | nega |
| Leitura comum | 120/min | libera |

- Chaves: usuário logado por ID **e** IP. Só IP pune escritórios e redes móveis inteiras, então deixe o teto por IP mais folgado; em IPv6 agrupe por /64. Só usuário não segura criação de contas.
- Responda 429 com `Retry-After` e trate isso na tela.
- Contador em memória (`new Map()`) não funciona em serverless: cada instância tem o seu. Use o banco, Upstash/Redis ou o recurso da plataforma.
- `consumir_limite` usa janela fixa, então até o dobro pode passar na virada da janela. Para volumes altos, prefira Redis e poupe o Postgres.
- Chamada no servidor: `supabaseAdmin.rpc("consumir_limite", { p_chave, p_maximo, p_segundos })`; trate `error` como negado nas linhas "nega".
- Supabase Auth tem limites próprios, em Authentication → Rate Limits. Login feito pelo seu servidor chega com o mesmo IP para todos: configure o encaminhamento do IP.

## Custos esquecidos
SMS (fraude por números premium), e-mail, IA, geocodificação e mapas, geração de imagem/PDF, tráfego de vídeo, funções longas, armazenamento, consultas sem paginação, crédito grátis por conta nova. Para cada um: cota por usuário, teto global diário, alerta em 50/80% e um interruptor para desligar o recurso sem deploy.

## Proteção contra consulta pesada
Paginação com máximo no servidor, busca com tamanho mínimo e índice, `statement_timeout`, tempo limite em chamadas externas, fila para trabalho longo, e regex sem repetição aninhada em entrada do usuário.

## Raspagem de dados
Não dá para impedir por completo. Reduza: não devolva o que a tela não mostra, exija login para listas valiosas, limite por conta e use IDs não sequenciais.
