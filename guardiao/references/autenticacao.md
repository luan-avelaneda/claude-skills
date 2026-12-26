# Login, senhas, 2FA e papéis

## Regra central
Esconder botão não protege. Toda rota, server action e função confere no servidor **quem é** e **se pode**. Middleware/proxy serve para redirecionar; não pode ser a única checagem, pois já houve falhas de bypass no Next.js.

Supabase no servidor: `getClaims()` (valida o JWT) ou `getUser()` (consulta o Auth, percebe usuário removido ou banido; use em ação sensível). `getSession()` lê o cookie sem validar: não decida acesso com ela.

```ts
export async function exigirAdmin() {
  const { data } = await supabase.auth.getUser();
  if (!data.user) throw new Erro(401);
  if (data.user.app_metadata?.papel !== "admin") throw new Erro(403);  // nunca user_metadata
  return data.user;
}
```

## Senhas
- Exija no mínimo 12 caracteres (8 é o piso com 2FA), aceite frases longas, espaços e colar do gerenciador. Tamanho protege mais que símbolos. Se o usuário quer regras de complexidade, ative-as no provedor, sem trocar pelo tamanho.
- Bloqueie senhas vazadas. No Supabase: Authentication → proteção contra senhas vazadas (plano Pro ou superior); fora dele, consulte a API Pwned Passwords, que recebe só o começo do hash.
- A regra vale no provedor, não só na tela. Mostre medidor de força no cadastro.
- Sem troca periódica forçada; troque quando houver suspeita.
- Senha própria só se inevitável: Argon2id (ou bcrypt), nunca SHA/MD5, nunca reversível.

## 2FA
1. **Admins e contas com dados de terceiros: obrigatória.** Demais usuários: oferecer e incentivar.
2. Prefira passkey ou app autenticador (TOTP). SMS é melhor que nada, mas sofre golpe de chip e permite fraude de custo por SMS.
3. Dê recuperação (segundo fator cadastrado ou códigos de uso único) antes de obrigar.
4. Exija no banco também, senão basta chamar a API direto com a sessão só de senha:

```sql
-- quem cadastrou 2FA precisa tê-la usado nesta sessão
create policy "exige 2fa de quem tem" on public.dados_sensiveis as restrictive to authenticated
using ((select auth.jwt()->>'aal') = 'aal2' or not exists (
  select 1 from auth.mfa_factors f where f.user_id = (select auth.uid()) and f.status = 'verified'));
```
Teste com o papel `authenticated`: se der `permission denied` em `auth.mfa_factors`, mova a consulta para uma função `security definer` num schema privado e chame-a na policy. Para tabelas só de admin, exija `aal2` sem exceção. No servidor, confira o claim `aal`.
- **2FA conferida só na tela não protege a ação.** Se o `aal2` é exigido apenas no layout/página mas a *server action*, rota ou webhook roda sem reconferir, quem tem só a senha (sessão `aal1`) chama a ação direto e contorna a 2FA — ainda pior quando a ação grava com `service_role`/*admin client*, que ignora a RLS. Exija `aal2` dentro de cada ação sensível e de todo caminho que usa a chave de serviço, não só no componente de tela. Ao ligar um canal externo (WhatsApp, e-mail secundário), confirme e avise o dono; ao trocar a senha, encerre ou avise esses vínculos.

## OAuth, OIDC, JWT e SSO
- Use biblioteca mantida. Fluxo *authorization code* com **PKCE**; `state` preso à sessão e `nonce` no OIDC; `redirect_uri` exata. Nada de fluxo implícito nem token em URL.
- Access token serve para chamar API; quem prova identidade é o **ID token**, validado.
- **JWT:** algoritmo fixado no servidor (nunca o que vem no token), assinatura, `exp`, `iss` e `aud`. `decode` não valida. Segredo HMAC aleatório de 32+ bytes ou, melhor, chave assimétrica com rotação. O conteúdo é legível: sem dado sensível.
- JWT continua válido até expirar mesmo após sair ou perder o papel: validade curta, refresh token rotativo com detecção de reuso, e consulta ao banco em ação crítica.
- **Vincular contas:** só una login social a uma conta existente se o e-mail vier verificado pelo provedor; senão cria-se a conta da vítima antes dela.
- **SSO corporativo (SAML/OIDC):** identifique a pessoa por `iss` + `sub`, não só e-mail; cada empresa só autentica os próprios domínios; valide assinatura, audiência e reuso da asserção; teste o desligamento (SCIM ou sessão curta). MFA do provedor só conta se a política dele exigir.
- Peça os menores escopos e guarde tokens de terceiros criptografados no servidor.
- **Domínio na tela de consentimento:** com Auth de terceiro (Supabase, Auth0, Clerk…) sem domínio próprio, o login social mostra ao usuário o subdomínio do provedor (ex.: `<projeto>.supabase.co`, "Prosseguir para…"). Não é vazamento de segredo — essa URL já é pública (`banco.md`) e não dá acesso ao banco —, mas reduz a confiança e entrega de graça o provedor e o identificador do projeto (recon e base para phishing com uma tela parecida). Baixo: configure **domínio próprio de Auth** (CNAME, ex.: `auth.seuapp.com`) e a tela de consentimento do provedor OAuth (Google/Apple) com o nome e o logo do app. Só se vê **usando** o login — ver `testes-praticos.md`, "Superfícies visíveis ao usuário".

## Contra robôs e invasão de conta
- Captcha (Turnstile/hCaptcha) em cadastro, login e recuperação, **ativado no Supabase Auth**, porque o endpoint de login é público e o captcha só na sua tela é ignorado.
- Limite por IP **e** por conta, com espera crescente. Bloqueio definitivo de conta permite que terceiros tranquem a vítima.
- Mensagem única: "e-mail ou senha incorretos". Cadastro e recuperação também não revelam se o e-mail existe.
- Exija confirmação de e-mail antes de liberar créditos grátis.

## Sessão, recuperação e convites
- Cookies `HttpOnly`, `Secure`, `SameSite=Lax`. O cliente do Supabase no navegador precisa ler seus tokens; nesse caso, CSP e ausência de XSS são a defesa.
- Links de recuperação: uso único, curtos, sem o token em logs; encerre as outras sessões ao trocar a senha. Peça senha/2FA de novo para trocar e-mail, senha, desativar 2FA ou excluir a conta, e avise por e-mail.
- Redirecionamentos pós-login: lista de URLs exatas no painel (curinga só para previews) e aceite no código apenas caminhos internos. `startsWith("/")` deixa passar `//site-mau.com`; resolva com `new URL(destino, origem)` e compare a origem.
- Convite preso ao e-mail convidado, com validade e papel definido no servidor. Ninguém concede papel acima do próprio.
- Sem usuário padrão, senha-mestra ou "login de teste" em produção.
