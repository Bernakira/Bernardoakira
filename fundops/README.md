# fundops — automação do backoffice de fundos de investimento

> Projeto de portfólio. **Todos os fundos, ativos, empresas, cotistas e números são fictícios**,
> gerados por `fundops gerar-dados`. Nenhum dado ou código de empresa real está aqui.

Todo dia, o backoffice de uma gestora recebe a carteira de cada fundo do administrador,
confere tudo antes de aprovar, manda a carteira para os cotistas, consolida as cotas e
prepara a abertura do dia seguinte. Feito à mão em planilhas, esse processo é lento e
deixa passar erros de centavos que viram problema no fechamento.

O `fundops` automatiza a rotina inteira e mantém uma pessoa no circuito nos pontos de risco.

```mermaid
flowchart LR
    A[Portal do administrador] -->|coletar| B[entrada/]
    B -->|batimento| C{Status}
    C -->|OK| D[aprovadas/]
    C -->|Atenção| H[revisão humana] -->|--forcar| D
    C -->|Divergente| X[bloqueada:<br>corrigir na origem]
    D -->|enviar| E[E-mail aos cotistas]
    D -->|amortização| R[e-mail em revisão] -->|confirmar| E
    D -->|consolidar| F[cotas_consolidadas.csv]
    D -->|abertura| G[arquivos de importação<br>do passivo]
    V[verificador] -. vigia .-> B & D & E & F & G
```

## O que cada etapa faz

| Comando | O que faz |
|---|---|
| `coletar` | Baixa a carteira de cada fundo. Uma falha num fundo não afeta os outros, e o conteúdo baixado é conferido contra o fundo pedido. |
| `batimento` | Roda 9 checagens por carteira e gera uma tela HTML. |
| `aprovar` | OK é aprovado; Atenção espera revisão (`--forcar FUNDO`); Divergente é bloqueado. Toda decisão fica num log com usuário e horário. |
| `enviar` | Monta o e-mail (rentabilidade, maiores ganhos e perdas, despesas, CSV anexo) com a identidade visual de cada marca. Grava `.eml` ou envia por SMTP. |
| `confirmar` | Marca como enviado um e-mail que estava em revisão e foi mandado à mão. |
| `consolidar` | Junta as cotas do dia num histórico CSV e lista os fundos que faltam. |
| `abertura` | Gera os arquivos de movimentos de passivo e de novos cotistas, conferindo se os movimentos explicam a variação de cotas. |
| `verificar` | Relatório matinal: o que rodou, o que atrasou, o que falhou. |
| `demo` | Roda tudo acima do zero, com dados fictícios. |

### As 9 checagens do batimento

| Checagem | Regra |
|---|---|
| PL | ativos + caixa + despesas = PL informado (tolerância de R$ 1,00) |
| Cota | cota × quantidade de cotas = PL |
| Valor das posições | quantidade × preço = valor de cada posição |
| Preços × referência | preço dentro de ±0,50% do preço de mercado |
| Caixa × extrato | caixa da carteira = saldo do extrato do custodiante |
| Taxa de administração | provisão do dia = PL anterior × taxa a.a. em base 252 |
| Despesas vencidas | nenhuma provisão com vencimento passado |
| Amortizações | cota de fundo investido caindo ≥ 0,50% no dia |
| Rentabilidade | rentabilidade do dia e % do CDI; queda forte pede revisão |

## Como rodar

Precisa só de Python 3.11 ou mais novo. Não há dependências externas.

```bash
git clone https://github.com/<seu-usuario>/fundops.git
cd fundops
python -m pip install -e ".[dev]"
fundops demo                 # ou: python -m fundops demo
```

No Windows, sem instalar nada: dois cliques em `executar_demo.bat`.

O demo cria `dados_demo/` e mostra cada etapa. Os dados de exemplo trazem problemas plantados
de propósito, para cada checagem ter o que mostrar:

| Fundo fictício | Problema plantado | Resultado |
|---|---|---|
| Aurora RF | preço de debênture 2% acima do mercado | Divergente, bloqueada |
| Boreal FIDC | caixa R$ 350,00 diferente do extrato | Divergente, bloqueada |
| Cedro Ações | nenhum | OK, aprovada e enviada |
| Duna FIC | fundo investido amortiza 3% | Atenção; e-mail vai para revisão |
| Estuário Prev | provisão de auditoria vencida | Atenção; aprovada após revisão |
| Farol MM | administrador não entrega a carteira | falha na coleta, faltante na consolidação |

Depois abra `dados_demo/saida/batimento_2026-11-26.html` e os e-mails em `dados_demo/saida/emails/`.

Para rodar etapa por etapa: `fundops coletar`, `fundops batimento`, `fundops aprovar --forcar DUNA_FIC`
e assim por diante. Use `--dados PASTA` (ou a variável `FUNDOPS_DADOS`) para outra pasta, e
`--data AAAA-MM-DD` para outro dia.

## Decisões de projeto

- **Fonte fora do ar nunca vira OK.** Se o preço de referência ou o extrato não chegam, a
  checagem fica em Atenção. Um OK só aparece quando algo foi de fato conferido.
- **Chave, não posição.** A coleta grava cada carteira pelo código do fundo e confere o
  conteúdo. Listas paralelas casadas por índice (`zip`) trocam anexos entre fundos quando um
  download falha; há um teste para esse caso.
- **Idempotência.** O estado dos envios fica em SQLite com chave (fundo, data). Reiniciar o
  monitor ou rodar duas vezes não manda e-mail repetido. Uma trava de arquivo impede duas
  cópias do monitor rodando juntas.
- **Humano no circuito onde o risco é maior.** Carteira com amortização não sai sozinha, e
  carteira divergente não pode ser forçada.
- **Uma checagem com defeito não derruba as outras.** Cada checagem é uma função pura
  isolada. Se uma der erro, o resultado dela vira Atenção, com a mensagem do erro.
- **Feito para outra pessoa operar.** Todos os caminhos saem de uma pasta base configurável,
  e as credenciais de SMTP vêm só de variáveis de ambiente.

## Estrutura

```
src/fundops/
  modelos.py        Fundo, Carteira, Posicao, Despesa, Movimento, Status
  config.py         pastas de trabalho e limites das checagens
  fontes.py         cadastro e fontes de referência (preços, extrato, CDI)
  analise.py        rentabilidade, resultado por ativo, amortizações, provisões
  coleta.py         download das carteiras (com fonte simulada)
  batimento/        checagens, execução e tela HTML
  aprovacao.py      decisão por status e log de auditoria
  envio/            montagem do e-mail, transporte (.eml/SMTP), estado SQLite, monitor
  consolidador.py   histórico de cotas
  abertura.py       arquivos de importação do passivo
  verificador.py    relatório da rotina
  gerar_dados.py    dados fictícios com problemas plantados
  cli.py            linha de comando
tests/              28 testes (pytest), inclusive a rotina completa de ponta a ponta
```

## Testes

```bash
python -m pytest
```

A CI do GitHub Actions roda os testes em Python 3.11, 3.12 e 3.13 a cada push.

## Próximos passos

- Conectores reais (API do administrador, arquivo de preços de mercado), mantendo a mesma interface `FonteAdministrador`.
- Calendário de feriados no cálculo de dia útil.
- Conciliação de movimentações entre o sistema de passivo e o custodiante.

---

**English summary.** `fundops` automates the daily back-office routine of an investment fund
administrator: it collects portfolios, runs nine reconciliation checks (NAV, share price, market
prices, cash vs. custodian statement, management fee accrual, overdue expenses, fund-of-funds
amortizations, daily return vs. CDI), gates approval by status with a human in the loop,
e-mails each portfolio idempotently, consolidates share prices and produces liability import
files. Pure standard-library Python, 28 tests, fully fictitious data.

## Licença

MIT. Veja [LICENSE](LICENSE).
