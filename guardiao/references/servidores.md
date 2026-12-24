# Hospedagens e servidores, inclusive locais

Índice: 1 Qualquer hospedagem · 2 PaaS · 3 Hospedagem compartilhada e WordPress · 4 VPS Linux · 5 Servidor local/empresa · 6 Windows, IIS e Active Directory · 7 Docker e Kubernetes · 8 Servidor web · 9 Localhost do desenvolvedor

Vercel, Cloudflare, Next.js, AWS, Azure, GCP e mobile estão em `plataformas.md`.

## 1. Perguntas para qualquer hospedagem
1. O que está aberto para a internet? Compare com o que deveria.
2. Quem administra, e com 2FA?
3. Onde ficam os segredos? Aparecem em log de build ou prévia?
4. Prévias/homologação são públicas e usam dados reais?
5. Dá para chegar à origem sem passar pelo WAF?
6. Quem atualiza sistema, runtime e bibliotecas?
7. Existe teto de gasto, backup, log e volta de versão?
8. O volume é persistente? Limite em memória ou SQLite em disco temporário se perde a cada deploy.

## 2. PaaS
| Serviço | Atenção |
|---|---|
| Netlify | Escopo das variáveis, Deploy Previews protegidas, funções públicas por padrão, `_headers`, formulários com antispam |
| Railway / Render | Banco pela rede privada; desative o acesso TCP público do banco; limite de uso |
| Fly.io | Serviço interno sem `[[services]]` público, use rede privada `.internal`; `fly secrets` |
| Heroku | Config vars, Postgres e Redis com TLS, revisão de colaboradores |
| DigitalOcean / Hetzner | Firewall **do provedor** além do da máquina; bancos com fontes confiáveis |
| GitHub/GitLab Pages, S3 estático | Tudo é público, inclusive arquivos esquecidos; nada de segredo no build |
| Coolify, Dokploy, CapRover | O painel controla o servidor inteiro. Atrás de VPN/Tunnel, 2FA, sempre atualizado (o Coolify teve várias falhas críticas em 2026) |

## 3. Hospedagem compartilhada (Hostinger, Locaweb, HostGator, cPanel) e WordPress
- Raiz pública só com o que é público: `.env`, backups `.zip/.sql`, `.git` e configurações ficam **acima** de `public_html`. Em Laravel, aponte o domínio para `/public`.
- SFTP/SSH, nunca FTP. 2FA no painel. PHP com suporte. Pastas 755, arquivos 644, configuração 600. Impedir execução de PHP em `uploads`.
- Uma conta por site quando possível: um site invadido contamina os vizinhos.
- **WordPress:** a maioria das invasões vem de plugin. Atualização automática, remover plugin/tema sem uso, nunca versão "nulled", 2FA para admins, `DISALLOW_FILE_EDIT`, limitar login, desativar XML-RPC se não usar, chaves (salts) únicas, backup externo. Suspeita de invasão: compare o núcleo com `wp core verify-checksums`, procure admin desconhecido e PHP em `uploads`.

## 4. VPS Linux
```text
SSH: só chave, PermitRootLogin no, PasswordAuthentication no (teste em segunda sessão antes de fechar a primeira)
Firewall: negar entrada; liberar 80/443; SSH só por VPN/IP
Atualizações automáticas de segurança; fail2ban ou CrowdSec
App com usuário próprio, sem root; systemd com NoNewPrivileges, ProtectSystem, PrivateTmp
Segredos em arquivo 600 do serviço ou cofre
```
Liste o que escuta com `ss -tulpn` e teste de fora. Envie logs para outro lugar, pois o invasor apaga os locais.

## 5. Servidor local (casa, loja, empresa)
- **Não abra porta no roteador** para expor o app. Acesso só da equipe: VPN (WireGuard, Tailscale). Público: Cloudflare Tunnel com Access, ou proxy reverso numa máquina isolada.
- O túnel expõe o que você aponta: ngrok/Tunnel sem login na frente de painel administrativo é igual a publicar na internet.
- "Só na rede interna" não dispensa login e HTTPS: um notebook infectado ou visitante no Wi-Fi está dentro. Separe rede de visitantes, câmeras e servidores (VLAN). Desligue UPnP. Troque a senha padrão de roteador, NAS e câmera.
- Certificado: domínio real com validação DNS (Let's Encrypt), ou CA interna. Não ensine o usuário a ignorar aviso do navegador.
- Backup 3-2-1: três cópias, dois meios, uma fora, **uma sem poder ser alterada** (contra ransomware). Ensaio de restauração.
- Disco criptografado (LUKS/BitLocker), nobreak, acesso físico restrito, relógio sincronizado para os logs.

## 6. Windows Server, IIS, Active Directory
- RDP e SMB nunca na internet; RDP por VPN/Gateway com MFA. SMBv1 desligado. Defender/EDR e firewall ativos.
- IIS: Application Pool com identidade própria, listagem de diretório desligada, `customErrors`/erros detalhados só locais, `web.config` com seções sensíveis cifradas, requestFiltering com tamanho máximo.
- AD: contas administrativas separadas e em camadas, LAPS, contas de serviço gerenciadas (gMSA), MFA, NTLM reduzido, auditoria de grupos privilegiados. Login do app por LDAP: LDAPS, escape do filtro, recusar senha vazia (alguns servidores aceitam como anônimo). Prefira OIDC/SAML por Entra ID ou AD FS.
- PowerShell: `Get-NetTCPConnection -State Listen`, `Get-LocalGroupMember Administrators`, `Get-SmbShare`.
- Mudança em AD ou GPO afeta a empresa inteira: proponha, teste em grupo pequeno e deixe o administrador aplicar.

## 7. Docker e Kubernetes
- Docker: usuário não root, `no-new-privileges`, `cap_drop: [ALL]`, somente leitura quando possível, limites de CPU/memória, sem `privileged` nem `docker.sock`, imagem com digest. Porta do banco só na rede interna. Segredo não vai em `ARG`/`ENV` da imagem.
- Kubernetes: API sem acesso público amplo, RBAC sem `cluster-admin` para app, `automountServiceAccountToken: false`, Pod Security `restricted`, NetworkPolicy negando por padrão, limites de recursos, Secrets com criptografia no etcd ou cofre externo. App pequeno raramente precisa de Kubernetes: diga isso.

## 8. Servidor web
```nginx
server_tokens off;
client_max_body_size 5m;
client_body_timeout 10s; client_header_timeout 10s;
limit_req_zone $binary_remote_addr zone=api:10m rate=5r/s;   # no bloco http
location ~ /\.(?!well-known) { deny all; }
location /api/ { limit_req zone=api burst=20 nodelay; proxy_pass http://127.0.0.1:3000; }
```
- Atrás de Cloudflare/balanceador, configure `real_ip` só com as faixas deles; senão todos compartilham o mesmo limite ou o IP é forjável.
- App escuta em `127.0.0.1`. `alias` sem barra final permite sair da pasta.
- Apache: `Options -Indexes`, `AllowOverride` mínimo, bloquear arquivos ocultos. Caddy: HTTPS automático; cabeçalhos e limite precisam ser configurados.

## 9. Localhost do desenvolvedor
`0.0.0.0` expõe o app a quem estiver no mesmo Wi-Fi: use `127.0.0.1`. Modo de desenvolvimento nunca é produção. Banco local com senha e sem cópia de dados reais. `.env` local só com chaves de teste. Túnel temporário com senha, e desligado no fim.
