# Bernardo Akira — automação de backoffice de fundos

Projetos de portfólio sobre a rotina de backoffice de uma gestora de fundos de investimento: conferência e envio de carteiras, consolidação de cotas e monitoramento de mercado e de crédito.

> **Todos os fundos, empresas, cotistas e números são fictícios.** O código foi reescrito ou adaptado para não conter dados, marcas nem credenciais de nenhuma empresa real.

| Projeto | O que é | Tecnologia |
|---|---|---|
| [**fundops**](fundops/) | A rotina diária ponta a ponta: coleta das carteiras, batimento (9 checagens), aprovação com pessoa no circuito, envio idempotente, consolidação de cotas, arquivos de abertura e verificador matinal. 28 testes. | Python, pytest |
| [**backapp**](backapp/) | A rotina inteira numa janela só: carteiras da chegada ao envio, batimento, rentabilidade dos fundos (dia → ano) e saúde das rotinas agendadas. Abre como app sem instalar nada. | Python (biblioteca padrão), HTML/CSS/JS |
| [**market-brief**](market-brief/) | E-mail diário de mercado para uma gestora de crédito: cotações, curva de juros, Focus, notícias cruzadas com a carteira e fatos relevantes da CVM/B3. Versão opcional com resumo por IA. | Python, matplotlib, APIs públicas (BCB, ANBIMA, CVM, B3) |

## Como os três se encaixam

```mermaid
flowchart LR
    ADM[Administrador<br>carteiras do dia] --> F[fundops<br>coleta · batimento · aprovação · envio]
    F --> B[backapp<br>painel do dia para o time]
    MK[Mercado e notícias<br>BCB · ANBIMA · CVM · B3] --> M[market-brief<br>e-mail diário]
    F -. carteira aprovada .-> M
```

## Princípios

- **Pessoa no circuito onde há risco.** Nada é aprovado ou enviado sem conferência; o que diverge é bloqueado, não "corrigido" em silêncio.
- **Idempotência.** Rodar de novo não duplica e-mail nem lançamento.
- **Feito para o time.** Caminhos centralizados na configuração, logs por usuário, dois cliques para abrir e guia para quem nunca viu.
- **Falha isolada.** Um fundo, uma fonte ou um módulo com problema não derruba os outros.
