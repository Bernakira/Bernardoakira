# BackAPP: a rotina do backoffice de fundos num app só

> Versão de demonstração. **Todos os fundos, marcas e números são fictícios** (gerados por `demo.py`).

O backoffice de uma gestora acompanha dezenas de carteiras por dia: o que chegou do administrador, o que foi conferido, o que foi aprovado e o que já saiu para os cotistas. Esses passos ficam espalhados em vários scripts e planilhas. Quando o responsável sai de férias, o time não sabe por onde começar.

![BackAPP — tela de fundos, estilo Noite](docs/fundos.png)

O BackAPP junta tudo numa janela só:

| Tela | O que mostra |
|---|---|
| **Hoje** | Cada fundo da chegada ao envio (Aguardando → Chegou → Aprovada → Enviada, ou Divergente), com o botão da próxima ação. Lista ou quadro por etapa. |
| **Envio** | Se o monitor automático de envio está vivo e a linha do tempo do que ele fez. |
| **Batimento** | Relatórios de conferência das carteiras (PL, posição, preços, provisões e passivo). |
| **Fundos** | Rentabilidade no dia, semana, mês, semestre e ano, com % do CDI. |
| **Rotina e APIs** | Resultado do verificador das tarefas agendadas. |
| **Plano B** | Os passos manuais para o dia em que a API do administrador cai. |

Tem três estilos visuais (Clara, Noite e Areia).

## Como rodar

Precisa só do Python 3.9+, sem bibliotecas externas.

```
python backapp.py
```

Abre como aplicativo (janela própria do Edge ou Chrome, sem barra de endereço). Use `--navegador` para abrir numa aba comum. O servidor fica só em `127.0.0.1` e se encerra sozinho 3 minutos depois de a janela ser fechada.

## Decisões de projeto

- **A tela é única e os motores ficam separados.** Envio, batimento e verificador continuam sendo programas independentes. O app só lê o estado que eles gravam e, quando pedido, abre a ferramenta certa. Uma falha no batimento não derruba o envio.
- **Não precisa instalar nada.** A tela é HTML servido pela biblioteca padrão do Python e aberto no navegador em modo app. Qualquer pessoa do time abre com dois cliques.
- **Os botões não decidem sozinhos.** Cada ação pede confirmação e abre a ferramenta, que mantém as próprias travas (data, fundos, proteção contra envio duplicado).
- **O app é feito para o time:** caminhos num arquivo de configuração, logs por usuário e nada preso ao computador de uma pessoa.

## Arquivos

- `backapp.py`: servidor local e janela do app.
- `demo.py`: dados fictícios no mesmo formato da produção.
- `web/index.html`: a interface (HTML, CSS e JS puros).

Ver também [`../fundops`](../fundops): as rotinas que o BackAPP comanda (coleta, batimento, aprovação, envio, consolidação e verificador).
