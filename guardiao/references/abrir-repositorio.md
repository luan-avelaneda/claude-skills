# Antes de deixar um repositório público

Público é para sempre: em minutos há robôs copiando. Tornar privado depois não apaga as cópias, e o **histórico inteiro** vai junto, não só os arquivos de hoje.

## Verificar
```bash
python3 "$G/scripts/varredura.py" . --publico --historico
git log --all --format='%ae' | sort -u     # e-mails que ficarão visíveis
git ls-files | grep -iE '\.(env|pem|key|p12|sql|dump|bak|csv|xlsx|log|har)$'
```
`--publico` acusa também e-mail pessoal, CPF, caminho da sua máquina e rede interna. O resultado aparece só na tela, com o dado mascarado. Rode ainda o `gitleaks`, se houver.

Olhe à mão o que ferramenta não entende:
- prints, PDFs e planilhas (nome de cliente, painel aberto, dados escondidos na foto);
- dados de exemplo copiados de gente real;
- nome de cliente ou de projeto interno em comentário, commit, branch, issue e PR;
- URL de homologação, painel admin e o ref do banco;
- licença das coisas que você copiou.

## Precisa mesmo ser público?
App que é o seu negócio normalmente fica privado; Vercel e Cloudflare publicam de repositório privado. Se a segurança depende de ninguém ler o código, o problema é o código, mas abrir antes de corrigir entrega o mapa.

## Se achou algo
1. Chave: revogue primeiro. Limpar o histórico não desfaz o vazamento.
2. **Caminho mais seguro:** repositório novo, só com os arquivos revisados e um commit inicial. O antigo continua privado.
3. Reescrever o histórico (`git filter-repo`) muda todos os commits e quebra as cópias de quem já trabalha no projeto: combine antes e faça backup.

## Depois de abrir
Ligue no GitHub: Secret scanning com Push protection, alertas do Dependabot e proteção da branch principal. Em Settings > Emails, ative "Keep my email addresses private". No Actions, exija aprovação para rodar código de colaborador novo.
