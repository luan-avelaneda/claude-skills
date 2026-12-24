# Incidentes, monitoramento e LGPD

## Incidente em andamento
Calma e ordem. Uma etapa por vez com o usuário, começando pelo que estanca.

1. **Conter.** Chave vazada: gerar nova, atualizar o app, revogar a antiga (se o abuso está ativo, revogue já e aceite a queda). Tabela aberta: revogar o GRANT ou ligar RLS. Gasto de IA/SMS: desligar o recurso ou zerar o limite no provedor. DDoS: modo de ataque na borda. Conta invadida: encerrar sessões, trocar senha, ligar 2FA, conferir e-mail de recuperação e chaves de API criadas.
2. **Preservar.** Antes de apagar algo, exporte logs e anote horários (com fuso). Planos gratuitos guardam logs por pouco tempo: faça isto cedo.
3. **Entender.** Por onde entrou, desde quando, o que foi lido ou alterado, quais contas. Diferencie fato de suposição. Sem log, diga que não é possível saber e assuma que o dado exposto foi lido.
4. **Erradicar.** Corrija a causa, procure a mesma falha em outros pontos e o que o invasor deixou: usuários admin, chaves, webhooks, funções, triggers, crons, workflows, regras de encaminhamento de e-mail.
5. **Recuperar.** Restaurar em ambiente separado, validar e só então trocar. Vigiar de perto por alguns dias.
6. **Comunicar.** Com dado pessoal e risco relevante, a LGPD exige comunicar a ANPD e os titulares, em regra em **3 dias úteis**; critérios e detalhes em `governanca.md` 4. Recomende um advogado. Não esconda isso do usuário nem dê parecer jurídico.
7. **Aprender.** Causa raiz e melhorias, abaixo.

Não contra-ataque, não acesse sistemas do invasor. Em crime ou extorsão: guardar provas e registrar ocorrência.

## Investigar logs e achar a causa raiz
1. Exporte logs de cada camada: borda (Cloudflare/Vercel), aplicação, Supabase (API, Auth, Postgres), provedor de IA e pagamento. Trabalhe em cópia; guarde o original com hash (`sha256sum`) se puder virar prova.
2. `python3 "$G/scripts/analisar_logs.py" arquivos...` acha falhas de login seguidas de sucesso, enumeração de IDs, sondagens, picos e onda de 5xx. Com `--ip` ou `--usuario`, monta a linha do tempo.
3. Correlacione por horário em UTC, ID de requisição, usuário e IP. IP isolado não identifica pessoa.
4. Escreva a linha do tempo: horário, fonte, fato, confiança (confirmado/provável/suposto). Marque os buracos.
5. Pergunte "por quê" até chegar a algo que se muda no sistema. "O dev esqueceu a policy" não é causa raiz; "tabela pode ir ao ar sem teste de acesso" é.
6. Para cada causa: correção imediata, correção estrutural (que impede a classe inteira) e detecção. Bloquear o IP é só paliativo.

**Caça a ameaças:** parta de uma hipótese e procure o rastro, mesmo sem alerta. Exemplos: admin criado fora do horário comum; mesmo usuário em países distantes em pouco tempo; conta nova que consome a cota de IA todo dia; chave secreta usada de IP desconhecido; exportação maior que a habitual; função ou trigger que não está nas migrations.

Em SIEM, transforme cada hipótese útil em regra com fonte, condição, janela, gravidade e **o que fazer quando disparar**. Exemplo: 10 falhas de login e depois sucesso, mesma conta, 10 minutos → alta → encerrar sessões e avisar o usuário.

## O que registrar
Login (sucesso, falha), troca de senha/2FA/papel, ações de admin, acesso negado, limite atingido, bloqueios da IA, pagamento, exportação e exclusão em massa. Com horário, ID do usuário, IP e ID da requisição; **sem** senha, token, cartão ou conversa inteira. O usuário comum não pode ler nem apagar esses logs; defina prazo de retenção.

## O que alertar
Poucos alertas que alguém realmente vai ler:
- Gasto diário acima do normal em IA, hospedagem, banco, SMS
- Salto de falhas de login, de 401/403/429 ou de cadastros
- Criação de admin; exportação ou exclusão em massa
- Erros 5xx, banco perto do limite de conexões ou espaço
- App fora do ar; certificado ou domínio perto de vencer

Para app pequeno bastam os alertas dos painéis (Vercel, Supabase, Cloudflare, provedor de IA), um monitor de disponibilidade e um rastreador de erros com dados pessoais removidos.

## Quando sugerir ferramentas de empresa
| Ferramenta | Faz sentido quando |
|---|---|
| SIEM (Wazuh, Microsoft Sentinel, Splunk) | Vários servidores/fontes de log e alguém para olhar alertas |
| EDR/XDR | Computadores da equipe e servidores próprios; não se aplica a serverless |
| VPN / acesso Zero Trust | Painéis internos e bancos que não devem ficar na internet |
| Pentest profissional | Dados de saúde, financeiros, de crianças, muitos usuários ou exigência de cliente |

Não recomende por prestígio: ferramenta sem ninguém olhando é custo sem proteção.

## Referências para dar rigor
OWASP Top 10:2025 (lista do que revisar em apps web) e ASVS (requisitos verificáveis); OWASP para LLM e agentes; CVE/OSV e o catálogo KEV da CISA (se está no KEV, já é explorado: priorize); MITRE ATT&CK para descrever o que o invasor fez e procurar rastros (ex.: T1078 contas válidas, T1190 app exposto, T1552 credenciais desprotegidas); NIST CSF 2.0 para maturidade: governar, identificar, proteger, detectar, responder, recuperar. Cite só quando ajudar a decisão.

## LGPD no app
Análise completa: `leis.md`. Prazos de incidente: `governanca.md` 4.
Colete o mínimo; política de privacidade verdadeira, incluindo fornecedores e IA; permitir acessar, corrigir e excluir dados (inclusive storage, trechos vetoriais e fornecedores); prazo de retenção; contato do responsável; cuidado reforçado com saúde, biometria e crianças; backups com restauração testada.
