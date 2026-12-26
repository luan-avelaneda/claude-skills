# Apps mobile (OWASP MASVS / MASTG)

Use quando houver app **mobile de verdade** (React Native, Flutter, nativo Android/iOS) ou empacotamento que roda no aparelho (Capacitor, Tauri, Electron, PWA instalável que guarda segredo). App web puro não precisa disto — a defesa dele está no servidor (`codigo.md`, `autenticacao.md`, `banco.md`). Base: OWASP MASVS v2 (requisitos) + MASTG (como testar).

## Regra de ouro
O aparelho é do usuário (ou do atacante): **nada que está no app é secreto**. Qualquer um descompila o APK/IPA, lê strings, intercepta o tráfego e vê o que o app guarda. Segredo e autorização ficam **no servidor**. A chave pública do Supabase/Firebase no app é normal (`banco.md`); chave secreta/service_role, jamais.

## Categorias MASVS (o que conferir)
- **STORAGE** — nada sensível em texto no aparelho. Token e dado pessoal no **Keychain** (iOS) / **Keystore** (Android), não em `SharedPreferences`/`localStorage`/arquivo. Não logar token nem PII. Cuidado com backup automático e screenshots da tela.
- **CRYPTO** — chaves no cofre da plataforma; sem chave fixa no binário; algoritmos atuais (nada de MD5/SHA1/DES); nonce/IV aleatório.
- **AUTH** — autenticação e autorização **no servidor**. Biometria/PIN só desbloqueiam um segredo local; nunca são "a prova" sozinhos. Sessão expira e dá para revogar.
- **NETWORK** — só HTTPS/TLS; considere **certificate pinning** em app crítico; nunca aceitar certificado inválido.
- **PLATFORM** — WebView sem `javaScriptEnabled` desnecessário e sem `allowFileAccess`; valide **deep links** e dados de outros apps (IPC, intents, `exported=false` no que for interno); permissões mínimas.
- **CODE** — dependências atualizadas (`cadeia-suprimentos.md`); sem segredo no bundle; tratar entrada de outros apps como não confiável.
- **RESILIENCE** — anti-root/jailbreak, anti-tamper e ofuscação são **camada extra**, nunca a única defesa (o atacante determinado passa). Não troque authz de servidor por "detecção de root".
- **PRIVACY** — colete o mínimo, diga o que coleta, respeite as permissões (liga em `leis.md`).

## Como testar (MASTG)
- Descompile (jadx/apktool no Android; classes no iOS) e procure segredos e URLs.
- Veja o que o app grava no aparelho (armazenamento do app) depois de logar.
- Intercepte o tráfego (proxy) com o app em ambiente de teste e confira TLS/pinning.
- Teste deep links e telas exportadas com entradas inesperadas.
Só em app e conta de teste, com autorização — vale o escopo de `testes-praticos.md`.
