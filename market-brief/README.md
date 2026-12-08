# Market Brief: e-mail diário de mercado para uma gestora de crédito

> Projeto de portfólio. **A gestora ("Gestora Alfa"), os fundos e as exposições são fictícios.** As cotações, juros e notícias vêm de fontes públicas, no dia em que o script roda.

Todo pregão, uma gestora de crédito privado precisa saber em poucos minutos o que mudou no mercado e, principalmente, **se algum nome que ela carrega apareceu no noticiário**: uma recuperação judicial, um fato relevante ou um rebaixamento. O Market Brief coleta tudo, cruza com a carteira e monta um e-mail HTML pronto para enviar.

![Exemplo do e-mail](docs/exemplo.png)

## O que entra no e-mail

| Bloco | Fonte |
|---|---|
| Ibovespa, dólar, S&P 500, Treasuries, Brent, ouro e Bitcoin, com minigráficos | Yahoo Finance |
| Selic, CDI, PTAX, IPCA e Boletim Focus | Banco Central (SGS e Olinda) |
| Curva de juros pré e inflação implícita | ANBIMA |
| **Risco de crédito**: recuperação judicial, liquidação, default e rebaixamento | Google Notícias, filtrado por palavras-chave |
| **Nomes da carteira no noticiário**, com fundos e exposição em R$ | notícias × `carteira_watch.py` |
| **Documentos oficiais**: fatos relevantes, comunicados e assembleias | CVM (IPE) e B3 (Fundos.Net) |
| Maiores movimentos do dia e agenda | Yahoo Finance |

Uma versão opcional (`market_brief_ia.py`) passa os dados coletados para um modelo de linguagem (o Claude Code do próprio usuário). Ele escreve a "Leitura do dia" citando apenas o que está nos dados.

## Como rodar

```
pip install -r requirements.txt
python market_brief.py              # gera saida/market_brief_C_<data>.html e abre
python market_brief.py --pdf        # também em PDF (Edge/Chrome headless)
python market_brief.py --opcoes A,B,C,D   # compara os 4 layouts
```

`--rascunho --para voce@exemplo.com` salva o e-mail nos Rascunhos do Outlook (Windows, `pywin32`); nada é enviado. Com `--enviar`, o script não envia em dia sem pregão (`dados/feriados_b3.txt`).

## Decisões de projeto

- **O e-mail é feito para o Outlook.** O layout usa tabelas e estilos inline, e as imagens vão embutidas (CID), porque o Outlook ignora a maior parte do CSS moderno.
- **A carteira é o filtro.** O noticiário só entra se citar um emissor, uma ação ou um fundo da carteira, com regras contra falso positivo. Exemplo: "Itaú BBA projeta..." não conta como notícia sobre o Itaú.
- **Uma fonte que cai não derruba o e-mail.** Cada fonte é independente; se uma não responde, o bloco correspondente sai com um aviso.
- **A carteira é plugável.** Na versão de produção, `carteira_watch.py` lê as carteiras aprovadas do dia. Aqui ele gera uma carteira fictícia no mesmo formato.

## Arquivos

- `market_brief.py`: monta o e-mail (4 layouts), PDF e rascunho no Outlook.
- `market_brief_ia.py`: versão com a "Leitura do dia" escrita por IA.
- `varredura_noite.py`, `varredura_mercado.py`, `modelos_v2.py`, `modelos_visuais.py`: coleta de cotações e indicadores.
- `noticias.py`: notícias por tema e filtro de risco de crédito.
- `documentos_oficiais.py`: CVM IPE e B3 Fundos.Net.
- `carteira_watch.py`: nomes acompanhados (carteira fictícia).
- `assets/`: logotipo fictício. `dados/`: calendário da B3.
