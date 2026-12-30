# Integrar o guardião no dia a dia (defesa contínua)

Uma auditoria de uma vez só envelhece no dia seguinte. Para o guardião virar **defesa**, rode a varredura a cada commit e a cada PR, com baseline para não repetir alarme falso. Arquivos prontos em `integracoes/`.

## 1. Vendorize o scanner
Copie o scanner para dentro do projeto (sem dependências, roda com `python3`):

```
mkdir -p .guardiao
cp .../guardiao/scripts/varredura.py .guardiao/varredura.py
```

(Atualize esse arquivo quando a skill melhorar.)

## 2. Baseline (o que mais importa)
Gere a baseline uma vez e **edite as justificativas** dos achados que já são aceitáveis (ex.: senha fixa só em teste, rota pública de propósito). A partir daí, o scanner só alarma o que é **novo**:

```
python3 .guardiao/varredura.py . --gravar-baseline .guardiao/baseline.json
```

Achado **crítico** (chave, `.env` versionado) só é ignorado se a justificativa estiver preenchida. Uma segunda cópia da mesma linha volta a alarmar. Trechos com segredo ficam mascarados; por isso, trocar uma chave falsa por outra verdadeira na mesma linha pode passar: mantenha também o gitleaks. Regravar preserva as justificativas.

Versione `.guardiao/baseline.json`. Sem baseline, a defesa repete os mesmos alarmes e vira ruído ignorado.

## 3. Pre-commit (rápido, antes de cada commit)
Copie `integracoes/pre-commit` para `.git/hooks/pre-commit` e dê `chmod +x`. Ele roda `--diff` (só o que você está commitando) e bloqueia em `critica`. Com o framework `pre-commit`, crie um hook `local` que chama o mesmo comando.

## 4. CI (a cada push e PR)
Copie `integracoes/seguranca-guardiao.yml` para `.github/workflows/`. Roda a varredura completa com a baseline e falha em `critica`. Quando o projeto estiver limpo, suba o rigor para `--falhar-em alta`.

## 5. Trava na própria IA
Pre-commit e CI pegam o erro depois de escrito. A trava (`references/ia-que-programa.md`) impede o comando perigoso antes de rodar.

## 6. Convivência
Se o projeto já tem um verificador (ex.: gitleaks, `npm audit`), **some** o guardião a ele — um acha padrão de código e postura, o outro acha segredo/dependência. Não troque um pelo outro.

## 7. Mantenha vivo
- Rode a varredura **completa** (sem `--diff`) periodicamente e após mudança grande — o diff não vê checagens de projeto inteiro (RLS, lockfile, cabeçalhos).
- Revise a baseline de tempos em tempos: achado aceito hoje pode deixar de ser.
- Todo conserto sobe com **teste de regressão** (ver `governanca.md`).
