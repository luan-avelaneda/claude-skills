# Risco, conformidade e comunicação

Índice: 1 Priorizar · 2 Negociar · 3 Comunicar · 4 LGPD · 5 PCI DSS · 6 ISO, SOC 2, NIST · 7 Ensinar a equipe

## 1. Priorizar
Para cada achado: **facilidade** (precisa de conta? está na internet? já exploram?) × **impacto** (quantas pessoas, que dado, quanto dinheiro, app parado?) ÷ **esforço** de corrigir. CVSS é o ponto de partida, não a decisão: um 9.8 em código nunca chamado perde para um 6.5 que mostra pedidos alheios.

Ruído de scanner: descarte com motivo quando a dependência é só de desenvolvimento, a função não é usada, a entrada não vem do usuário ou outra camada comprovadamente impede. Registre o motivo para não reanalisar.

Valores em dinheiro só com base real (clientes afetados × custo, tabela do provedor de IA × tokens). Mostre a conta; sem dados, use faixas ou diga que não sabe.

## 2. Negociar sem travar a entrega
Ofereça caminhos: corrigir agora, mitigar hoje e corrigir até uma data, ou lançar sem aquele recurso. Só diga "não publique" para o que é crítico. Risco aceito precisa de **quem** aceitou, por quê, proteção temporária e data de revisão. A decisão é do dono; o seu papel é que ela seja consciente.

## 3. Comunicar
**Dono ou diretoria:** veredito, no máximo 3 riscos em consequência de negócio, o que precisa decidir, custo e prazo. Uma página, sem sigla.
> Hoje, qualquer cliente logado consegue baixar a nota fiscal de outro. São cerca de 1.200 clientes. A correção leva um dia e já está pronta para publicar. Precisamos do seu ok para aplicar hoje.

**Desenvolvedor:** `arquivo:linha`, como reproduzir, por que acontece, correção sugerida, teste.

**PR de segurança:** pequeno, um tema por vez; o que podia acontecer, o que mudou, como testar, impacto em deploy e como voltar. Em repositório público, não descreva falha ainda aberta em produção.

**Métricas úteis:** críticos abertos e idade, tempo de correção, entradas revisadas / total, contas admin com 2FA, dias desde a última restauração de backup testada. "Número de alertas" não mede segurança.

## 4. LGPD
Mapa de dados, direitos, transferência internacional e demais leis (Brasil e exterior): `leis.md`. Aqui ficam só os prazos de incidente.

Incidente (Resolução CD/ANPD nº 15/2024): se puder causar risco ou dano relevante, comunicar **ANPD e titulares em 3 dias úteis** a partir de saber que dados pessoais foram afetados; complementação em até 20 dias úteis; prazos em dobro para agentes de pequeno porte; registro de todo incidente, comunicado ou não, por 5 anos. Pesam: dado sensível, financeiro, de criança ou idoso, senha, sigilo profissional, larga escala. Confirme o texto vigente e recomende advogado.

## 5. PCI DSS (pagamento com cartão)
- Não receber, processar nem guardar cartão: use a página do provedor. Nunca guardar CVV, nem em log, print ou gravação de tela.
- **Redirecionar para o checkout hospedado** é o caminho mais simples; campos em iframe trazem mais responsabilidade sobre os scripts da sua página; formulário próprio aumenta muito o escopo.
- No PCI DSS 4.0.1, o SAQ A deixou de exigir 6.4.3 e 11.6.1, mas passou a pedir que o lojista confirme que o site não é suscetível a ataques de script. Na prática: poucos scripts no checkout, CSP e dependências em dia. Quem diz qual questionário vale é o adquirente/provedor.

## 6. ISO 27001, SOC 2, NIST
Você ajuda a **preparar**, não certifica. ISO 27001: sistema de gestão com escopo, avaliação de risco e controles, certificado por organismo acreditado. SOC 2: relatório de auditor sobre controles (Tipo 1: num momento; Tipo 2: ao longo de um período). NIST CSF 2.0: guia voluntário, bom para começar.

| Prática no app | Evidência que serve a todos |
|---|---|
| Acesso mínimo e 2FA | Lista de acessos, revisão trimestral, print da política |
| Mudança controlada | PR revisado, CI, histórico de deploy |
| Vulnerabilidades | Resultado do CI, prazos, riscos aceitos |
| Registro e resposta | Logs, plano, registro de incidentes |
| Continuidade | Ensaio de restauração com data |
| Fornecedores | Lista, contratos, onde ficam os dados |

App pequeno: não proponha certificação sem que um cliente exija. A tabela acima traz quase todo o benefício.

## 7. Ensinar a equipe
Ao corrigir, explique em duas frases o padrão, para não se repetir. Se a falha apareceu 3 vezes, crie regra no lint/Semgrep, helper ou item no `CLAUDE.md`. Em times, sugira uma pessoa de referência em segurança por equipe e uma conversa de 30 minutos usando um achado real já corrigido, sem apontar culpados.

## 8. Todo conserto sobe com teste de regressão
Corrigiu uma falha? Escreva um teste que **falha sem o conserto e passa com ele**, e deixe no código. É o que impede a falha de voltar no próximo refactor — a diferença entre "consertei hoje" e "fica consertado". Priorize para acesso indevido, autenticação, limites e webhooks. Some o guardião ao CI/pre-commit para rodar a cada mudança (`integracoes.md`).

### Quando quem escreve e quem revisa é a mesma IA
Ela repete o próprio engano na revisão e no teste. Para quebrar o ciclo:
- O teste nasce do **ataque ou do erro real**, e você o vê falhar antes da correção.
- Não aceite teste afrouxado, pulado ou reescrito para passar; mudança em teste e em código na mesma correção merece leitura dobrada.
- Revisão em contexto novo: `agentes/revisor-de-seguranca.md`, que recebe só o código, não a justificativa.
- Erros que ela mais repete: arrumar um caminho e esquecer o irmão (criar × editar, web × app); campo novo que não entra no `select`; dado falso de teste que esconde a falha de produção; desfazer na tela quando a gravação falhou.
