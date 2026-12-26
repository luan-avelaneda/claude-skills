# Testes práticos (pentest autorizado)

Fluxo: escopo → mapa → hipótese → prova mínima → correção → reteste. A prova para no primeiro sinal suficiente: ler **um** registro de teste prova a falha; baixar a tabela é incidente.

## Escopo antes de testar app em execução
Alvo e ambiente, contas de teste (duas do mesmo papel, uma admin, duas empresas se houver), o que é proibido, como interromper. Prefira local ou homologação. Provedores têm regras próprias: teste **a sua aplicação**, não a infraestrutura deles. Sem autorização clara do dono, limite-se à revisão do código.

## Três visões
- **SAST (código):** `varredura.py`, `semgrep`, leitura. Siga o dado: entrada do usuário → transformações → ponto perigoso. Sem caminho até lá, é ruído.
- **DAST (rodando):** `testar_acesso.py`, `verificar_url.py`; OWASP ZAP em modo baseline (passivo) no ambiente de teste. Scan ativo grava lixo, dispara e-mails e pode derrubar o app: só em ambiente descartável.
- **IAST/instrumentação:** testes automatizados com log de consultas e chamadas externas ligado, observando o que cada requisição provoca. Agente comercial de IAST raramente compensa em app pequeno.

## Superfícies visíveis ao usuário (só aparecem usando o app, não no código)
A revisão de código não vê o que o usuário vê na tela. Abra o app e **percorra os fluxos** com olho de atacante; cada item abaixo já virou achado real:
- **Login social:** que domínio aparece na tela de consentimento ("Prosseguir para…")? Subdomínio do provedor (`<projeto>.supabase.co`) entrega provedor + projeto e reduz confiança — domínio próprio de Auth (`autenticacao.md`).
- **E-mails que o app manda** (confirmação, recuperação, convite, troca): remetente é domínio próprio com SPF/DKIM/DMARC, ou cai no spam/parece golpe? O link de confirmação é **GET que confirma sozinho** (leitor/antivírus de e-mail "clica")? Vaza token no `Referer` ao sair da página?
- **URLs e páginas intermediárias** (callbacks, confirmações, compartilhamentos): token ou id sequencial na URL? Página pública sem `noindex`? Mensagem de erro detalhada (stack, versão, caminho) para o usuário?
- **Bundle e HTML servidos:** comentários reveladores, sourcemaps em produção, variáveis `NEXT_PUBLIC_`/`VITE_` que não deviam ser públicas, chave de mapa/analytics sem restrição de domínio.
- **Metadados e cabeçalhos de resposta:** `Server`, `X-Powered-By`, versões; cabeçalhos de segurança ausentes (`plataformas.md`).

Pense em **probabilidades, não só certezas**: liste o que *poderia* vazar ou enganar em cada superfície, marque como baixo/confirmar e explique o risco (confiança, recon, phishing), mesmo quando não é acesso indevido a dado.

## Provar controle de acesso
`scripts/testar_acesso.py` repete cada requisição como visitante, usuário A e B e compara com o esperado. Monte os casos com a lista de entradas da auditoria; inclua ler, alterar, apagar, exportar e arquivo. Os tokens vêm de variáveis de ambiente. Algumas APIs respondem 200 com lista vazia para quem não pode: nesse caso, teste pelo conteúdo no próprio projeto. O mesmo arquivo serve de regressão no CI.

## Roteiro por falha
| Falha | Como confirmar com segurança | Correção em |
|---|---|---|
| Acesso a dado alheio (IDOR/BOLA) | B pede o registro de teste de A | `codigo.md` 1 |
| Campo a mais (mass assignment) | Enviar `papel`, `preco`, `user_id` na edição e reler | `banco.md` 4 |
| Função de admin (BFLA) | Usuário comum chama a API do admin direto | `autenticacao.md` |
| SQL Injection | Aspas simples muda o erro/resultado; condição verdadeira x falsa. Sem extrair dados | `codigo.md` 3 |
| XSS | Texto com marcação inofensiva aparece como HTML? | `codigo.md` 4 |
| CSRF | Formulário em outra origem local altera dado? | `codigo.md` 5 |
| SSRF | URL apontando para um servidor local seu é buscada? Nunca consulte metadados de nuvem real | `codigo.md` 6 |
| Desserialização | Revisão de código: há `pickle`, `yaml.load`, `unserialize`, `ObjectInputStream` com dado externo? | `codigo.md` 3 |
| Corrida | 10 chamadas paralelas ao resgate do mesmo cupom de teste; conte os sucessos | `codigo.md` 9 |
| JWT/OAuth | Token expirado, de outra audiência, assinatura alterada, `state` ausente: todos negados? | `autenticacao.md` |
| Limite | Uma chamada acima do limite recebe 429? Baixe o limite no teste em vez de gerar volume | `abuso-limites.md` |

## Tráfego e pacotes
Para entender uma API: aba Rede do navegador, HAR exportado ou proxy local (mitmproxy, ZAP). Compare duas contas e procure campos que a tela não mostra. HAR contém cookies e tokens: não versione e apague depois. Captura de pacotes (Wireshark/tcpdump) só ajuda em servidor próprio: conexão sem TLS, destino estranho, DNS incomum.

## Scripts de reprodução
Python ou PowerShell, curtos: um cenário, alvo por parâmetro com padrão `localhost`, credencial por ambiente, número fixo de chamadas, limpeza no fim, código de saída que o CI entenda. O melhor destino é virar teste do projeto. Não produza ferramenta de ataque genérica, evasão de detecção ou exploração contra terceiros.

## Relatar
Título em linguagem comum, onde, pré-condições, passos, resultado, impacto, correção, reteste. CWE e CVSS se o destino for auditoria ou equipe técnica.
