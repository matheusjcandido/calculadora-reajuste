# Calculadora de reajuste de contratos

Página única para gestores e fiscais calcularem o reajuste por índice dos contratos da Fundaseg, conforme a Lei 14.133/2021 (art. 25, § 7º, art. 92, § 3º, e art. 136, I). Também calcula a repactuação (art. 135), o retroativo e o empenho complementar, e gera a memória de cálculo, a minuta de apostila e o checklist das peças do processo.

Página publicada: https://matheusjcandido.github.io/calculadora-reajuste/

## Como funciona

- Um único arquivo, `index.html`, sem servidor e sem banco de dados. Os índices vão embutidos no arquivo; as marcações do checklist ficam só no navegador de quem usa.
- A página carrega de fora apenas as fontes (Google Fonts) e a biblioteca de animação (jsDelivr). Sem acesso a esses endereços ela continua funcionando.
- Quando aberta com internet, a página consulta o Banco Central (api.bcb.gov.br) e o IBGE (servicodados.ibge.gov.br) e completa os meses divulgados depois da última gravação. O ICTI (Ipea) não aceita essa consulta direta e é atualizado só pela rotina abaixo.
- Para hospedar em outro lugar (site da Fundaseg, intranet), basta copiar o `index.html`.
- Ferramentas internas: o app do Google Apps Script da Fundaseg (código em `matheusjcandido/fundaseg-site`, pasta `ferramentas-internas/`) lê o `index.html` da `main` deste repositório e o serve só para contas @fundaseg.com.br. Lá a página recebe `window.FS_AMBIENTE`, que ajusta o link do cálculo, o timbrado e o link de volta para a lista de ferramentas. Sem esse objeto, nada muda. Por isso o repositório precisa continuar público.

## Atualização automática

A rotina `.github/workflows/atualizar-indices.yml` roda toda segunda e quinta, às 7h de Brasília, e a cada mudança na `main`. Ela executa `atualizar_indices.py`, que:

1. busca as séries no SGS do Banco Central, no SIDRA do IBGE e a planilha "série completa" do ICTI no site do Ipea;
2. grava `indices.json` só se algum valor mudou;
3. gera de novo o `index.html` a partir de `modelo.html`;

e em seguida publica a página no GitHub Pages. Se uma fonte falhar, a série anterior é mantida. Para rodar à mão: aba Actions, Run workflow.

## Índices

| Índice | Fonte | Código |
| --- | --- | --- |
| IPCA, INPC, IPCA-E | IBGE, via SGS/BCB | 433, 188, 10764 |
| IGP-M, IGP-DI, IGP-10, IPA-DI | FGV, via SGS/BCB | 189, 190, 7447, 225 |
| INCC-DI, INCC-M | FGV, via SGS/BCB | 192, 7456 |
| IPC-Fipe | Fipe, via SGS/BCB | 193 |
| SINAPI (Brasil e Paraná) | IBGE/Caixa, SIDRA | tabela 2296, variável 1196 |
| ICTI | Ipea, Carta de Conjuntura | planilha "série completa" |

Sem fonte automática: IST (Anatel) e CUB (Sinduscon-PR). Na calculadora, use "Outro índice (digitar)". Para incluir um índice do SGS, acrescente uma linha em `SERIES` no `atualizar_indices.py`.

## Alterar a página

Edite `modelo.html` (nunca o `index.html`, que é gerado) e rode `python3 atualizar_indices.py --so-montar`. O marcador `__DATA__` no modelo recebe o conteúdo de `indices.json`, e o script acrescenta o cabeçalho do documento (doctype e UTF-8).

Responsável: AGPP / Fundaseg.
