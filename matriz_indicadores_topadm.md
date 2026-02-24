# Matriz de Indicadores - Administradora de Benefícios (ERP + Power BI)

## 1) Objetivo

Consolidar uma matriz única para o time técnico e de negócios com:

- indicador
- conceito de negócio
- tabelas/colunas de origem no ERP
- cálculo (regra de negócio e expressão SQL Oracle 19c)
- sugestão de medida DAX
- uso prático no negócio

> **Importante:** como o dicionário físico do ERP não foi disponibilizado, usei uma nomenclatura-padrão de mercado para facilitar o mapeamento. Basta ajustar os nomes físicos (tabela/coluna) no seu ambiente.

---

## 2) Mapeamento base (fonte transacional e modelo analítico)

### 2.1 Tabelas transacionais sugeridas (ERP)

| Tabela ERP (sugestão) | Papel | Colunas principais sugeridas |
|---|---|---|
| `TB_VENDA` | Registro comercial da venda/adesão | `ID_VENDA`, `DT_VENDA`, `ID_CONTRATO`, `ID_BENEFICIARIO`, `ID_EMPRESA`, `ID_OPERADORA`, `ID_PLANO`, `VL_SAUDE_PRATICADO`, `VL_NET`, `ST_VENDA`, `ID_CANAL` |
| `TB_BENEFICIARIO` | Cadastro de vidas | `ID_BENEFICIARIO`, `DT_NASCIMENTO`, `CD_SEXO`, `DT_ADESAO`, `DT_CANCELAMENTO`, `ST_BENEFICIARIO`, `ID_ENDERECO` |
| `TB_CONTRATO` | Contrato coletivo/empresarial | `ID_CONTRATO`, `ID_EMPRESA`, `ID_OPERADORA`, `ID_PLANO`, `DT_INICIO`, `DT_FIM`, `ST_CONTRATO`, `FL_MERITOCRACIA` |
| `TB_FATURA` | Cabeçalho de cobrança/faturamento | `ID_FATURA`, `ID_CONTRATO`, `ID_BENEFICIARIO`, `DT_COMPETENCIA`, `DT_VENCIMENTO`, `DT_PAGAMENTO`, `ST_FATURA`, `VL_BRUTO`, `VL_DESCONTO`, `VL_NET`, `VL_ABERTO` |
| `TB_FATURA_ITEM` | Itens da fatura | `ID_FATURA_ITEM`, `ID_FATURA`, `TP_ITEM` (`MENSALIDADE`, `COPARTICIPACAO`, `TAXA`), `VL_ITEM` |
| `TB_REPASSE` | Repasse à operadora | `ID_REPASSE`, `ID_FATURA`, `ID_OPERADORA`, `DT_REPASSE`, `VL_REPASSE`, `ST_REPASSE` |
| `TB_COMISSAO` | Comissão por venda/canal | `ID_COMISSAO`, `ID_VENDA`, `ID_CANAL`, `DT_COMISSAO`, `VL_COMISSAO` |
| `TB_EMPRESA` | Empresa contratante | `ID_EMPRESA`, `NM_EMPRESA`, `CD_CNAE`, `DS_RAMO_ATIVIDADE`, `ID_ENDERECO` |
| `TB_ENDERECO` | Endereçamento | `ID_ENDERECO`, `UF`, `CIDADE`, `REGIAO` |
| `TB_OPERADORA` | Operadoras parceiras | `ID_OPERADORA`, `NM_OPERADORA`, `CNPJ_OPERADORA` |

### 2.2 Tabelas analíticas sugeridas (DWH / Datamart)

| Camada analítica | Tabela | Uso |
|---|---|---|
| Fato | `FATO_VENDA` | KPI comercial (vendas, CAC, spread comercial) |
| Fato | `FATO_FATURAMENTO` | Receita, valor net, coparticipação, inadimplência |
| Fato | `FATO_MOVIMENTACAO` | Inclusão/exclusão/churn |
| Fato | `FATO_REPASSE` | Repasse para operadora e margem |
| Dimensão | `DIM_BENEFICIARIO` | Sexo, idade, faixa etária |
| Dimensão | `DIM_CONTRATO` | Flags contratuais (ex.: meritocracia) |
| Dimensão | `DIM_EMPRESA` | Ramo de atividade, geografia corporativa |
| Dimensão | `DIM_OPERADORA` | Segmentações por operadora |
| Dimensão | `DIM_TEMPO` | Competência, mês, trimestre, ano |
| Snapshot | `FATO_SNAPSHOT_CARTEIRA` | Vidas ativas/mês para métricas de estoque |

---

## 3) Matriz de indicadores (negócio + técnico)

| Indicador | Conceito de Negócio | Tabela/Coluna principal (ERP) | Cálculo (regra) | SQL Oracle 19c (resumo) | Medida DAX (sugestão) | Uso para o negócio |
|---|---|---|---|---|---|---|
| **Qtd Vendas** | Volume de adesões efetivadas no período | `TB_VENDA.ID_VENDA`, `TB_VENDA.DT_VENDA`, `TB_VENDA.ST_VENDA` | Contagem distinta de vendas aprovadas | `COUNT(DISTINCT CASE WHEN ST_VENDA='APROVADA' THEN ID_VENDA END)` | `Qtd Vendas = CALCULATE(DISTINCTCOUNT(FATO_VENDA[ID_VENDA]), FATO_VENDA[ST_VENDA]="APROVADA")` | Medir performance comercial por canal, região e operadora |
| **Churn** | Taxa de cancelamento da carteira | `TB_BENEFICIARIO.DT_CANCELAMENTO`, `TB_BENEFICIARIO.ST_BENEFICIARIO` | `Vidas canceladas no mês / Vidas ativas no início do mês` | `SUM(CASE WHEN DT_CANCELAMENTO BETWEEN :ini AND :fim THEN 1 END) / NULLIF(:vidas_inicio,0)` | `Churn % = DIVIDE([Vidas Canceladas],[Vidas Ativas Início Mês])` | Priorizar retenção e revisar contratos com maior evasão |
| **Spread** | Diferença entre preço praticado e valor líquido/repasse | `TB_VENDA.VL_SAUDE_PRATICADO`, `TB_VENDA.VL_NET` ou `TB_REPASSE.VL_REPASSE` | `Valor Saúde Praticado - Valor NET` (ou `- Repasse`) | `SUM(VL_SAUDE_PRATICADO) - SUM(VL_NET)` | `Spread = [Valor Saúde Praticado] - [Valor NET]` | Avaliar margem comercial e sustentabilidade da precificação |
| **Ticket Médio** | Receita média por vida ativa | `TB_FATURA.VL_NET`, `TB_BENEFICIARIO.ID_BENEFICIARIO` | `Valor NET / Qtde de vidas ativas` | `SUM(VL_NET)/NULLIF(COUNT(DISTINCT ID_BENEFICIARIO),0)` | `Ticket Médio = DIVIDE([Valor NET],[Vidas Ativas])` | Entender mix de carteira e impacto de reajustes |
| **Valor Saúde Praticado** | Valor comercial bruto acordado para saúde | `TB_VENDA.VL_SAUDE_PRATICADO` | Soma do valor praticado | `SUM(VL_SAUDE_PRATICADO)` | `Valor Saúde Praticado = SUM(FATO_VENDA[VL_SAUDE_PRATICADO])` | Monitorar evolução de preço de venda |
| **Valor NET** | Receita líquida (após descontos/ajustes) | `TB_FATURA.VL_NET` (ou `TB_VENDA.VL_NET`) | Soma do valor líquido | `SUM(VL_NET)` | `Valor NET = SUM(FATO_FATURAMENTO[VL_NET])` | Base real para margem, ticket e projeção de caixa |
| **Coparticipação** | Valor cobrado do beneficiário por utilização | `TB_FATURA_ITEM.TP_ITEM`, `TB_FATURA_ITEM.VL_ITEM` | Soma dos itens de coparticipação | `SUM(CASE WHEN TP_ITEM='COPARTICIPACAO' THEN VL_ITEM END)` | `Coparticipação = CALCULATE(SUM(FATO_FATURAMENTO[VL_ITEM]), FATO_FATURAMENTO[TP_ITEM]="COPARTICIPACAO")` | Medir efeito de moderação de uso e composição da receita |
| **Repasse** | Valor pago/repassado à operadora | `TB_REPASSE.VL_REPASSE`, `TB_REPASSE.ST_REPASSE` | Soma dos repasses confirmados | `SUM(CASE WHEN ST_REPASSE IN ('PAGO','EFETIVADO') THEN VL_REPASSE END)` | `Repasse = CALCULATE(SUM(FATO_REPASSE[VL_REPASSE]), FATO_REPASSE[ST_REPASSE] IN {"PAGO","EFETIVADO"})` | Controlar custo e conciliar com faturamento |
| **Comissão (CAC)** | Custo de aquisição por venda/vida nova | `TB_COMISSAO.VL_COMISSAO`, `TB_VENDA.ID_VENDA` | **Comissão média** = `Comissão total / Qtd vendas`; **CAC** = `(Comissão + marketing + implantação) / Qtd vendas` | `SUM(VL_COMISSAO)/NULLIF(COUNT(DISTINCT ID_VENDA),0)` | `Comissão Média = DIVIDE([Comissão Total],[Qtd Vendas])` | Avaliar eficiência de canais e política comercial |
| **Faturamento Beneficiário** | Receita por beneficiário no período | `TB_FATURA.ID_BENEFICIARIO`, `TB_FATURA.VL_NET` | Soma de valor líquido por beneficiário | `SUM(VL_NET) OVER (PARTITION BY ID_BENEFICIARIO)` | `Faturamento Beneficiário = SUM(FATO_FATURAMENTO[VL_NET])` (em contexto de beneficiário) | Ranking de vidas/empresas com maior contribuição |
| **Inadimplência** | Percentual financeiro em atraso | `TB_FATURA.DT_VENCIMENTO`, `TB_FATURA.DT_PAGAMENTO`, `TB_FATURA.VL_ABERTO` | `Valor vencido em aberto / Valor faturado vencido` | `SUM(CASE WHEN DT_VENCIMENTO < SYSDATE AND (DT_PAGAMENTO IS NULL OR DT_PAGAMENTO>DT_VENCIMENTO) THEN VL_ABERTO END) / NULLIF(SUM(CASE WHEN DT_VENCIMENTO < SYSDATE THEN VL_NET END),0)` | `Inadimplência % = DIVIDE([Valor Em Atraso],[Valor Vencido])` | Direcionar cobrança, política de crédito e régua de risco |
| **Tempo médio de permanência** | Tempo médio em meses na carteira | `TB_BENEFICIARIO.DT_ADESAO`, `TB_BENEFICIARIO.DT_CANCELAMENTO` | Média de meses entre adesão e cancelamento (ou data atual para ativos) | `AVG(MONTHS_BETWEEN(NVL(DT_CANCELAMENTO,SYSDATE), DT_ADESAO))` | `Tempo Médio Permanência = AVERAGEX(DIM_BENEFICIARIO, DATEDIFF(DIM_BENEFICIARIO[DT_ADESAO], COALESCE(DIM_BENEFICIARIO[DT_CANCELAMENTO], TODAY()), MONTH))` | Medir retenção estrutural da carteira |
| **Idade média da carteira** | Idade média das vidas ativas | `TB_BENEFICIARIO.DT_NASCIMENTO`, `TB_BENEFICIARIO.ST_BENEFICIARIO` | Média da idade em anos na data de referência | `AVG(TRUNC(MONTHS_BETWEEN(:data_ref, DT_NASCIMENTO)/12))` | `Idade Média = AVERAGEX(FILTER(DIM_BENEFICIARIO, DIM_BENEFICIARIO[ST_BENEFICIARIO]="ATIVO"), DIM_BENEFICIARIO[IDADE])` | Ajustar estratégia de produto, prevenção e risco |
| **Volume por Faixa Etária** | Quantidade de vidas por faixa de idade | `TB_BENEFICIARIO.DT_NASCIMENTO` + faixa derivada | Contagem de vidas por bucket etário | `CASE ... END FAIXA_ETARIA, COUNT(DISTINCT ID_BENEFICIARIO)` | `Vidas por Faixa = DISTINCTCOUNT(DIM_BENEFICIARIO[ID_BENEFICIARIO])` | Entender perfil demográfico e elasticidade de preço |
| **Distribuição Geográfica** | Distribuição da carteira por UF/cidade/região | `TB_ENDERECO.UF`, `TB_ENDERECO.CIDADE`, `TB_ENDERECO.REGIAO` | Contagem de vidas (ou faturamento) por geografia | `UF, CIDADE, COUNT(DISTINCT ID_BENEFICIARIO)` | `Vidas = DISTINCTCOUNT(DIM_BENEFICIARIO[ID_BENEFICIARIO])` por UF/Cidade | Apoiar expansão comercial e gestão regional |
| **Média por Operadora** | Média de receita/ticket por operadora | `TB_OPERADORA.ID_OPERADORA`, `TB_FATURA.VL_NET`, `TB_BENEFICIARIO.ID_BENEFICIARIO` | `Valor NET / Vidas` dentro de cada operadora | `SUM(VL_NET)/NULLIF(COUNT(DISTINCT ID_BENEFICIARIO),0)` `GROUP BY ID_OPERADORA` | `Ticket Médio Operadora = DIVIDE([Valor NET],[Vidas Ativas])` no contexto da operadora | Benchmark entre operadoras para negociação e mix |
| **Distribuição por Sexo** | Composição da carteira por sexo | `TB_BENEFICIARIO.CD_SEXO`, `TB_BENEFICIARIO.ST_BENEFICIARIO` | Contagem e participação percentual por sexo | `CD_SEXO, COUNT(DISTINCT ID_BENEFICIARIO)` | `Vidas por Sexo = DISTINCTCOUNT(DIM_BENEFICIARIO[ID_BENEFICIARIO])` | Direcionar comunicação, prevenção e produtos específicos |
| **Volume de mulheres em Meritocracia** | Volume feminino em contratos/programas com meritocracia | `TB_BENEFICIARIO.CD_SEXO`, `TB_CONTRATO.FL_MERITOCRACIA` | Contagem de mulheres com flag de meritocracia | `COUNT(DISTINCT CASE WHEN CD_SEXO='F' AND FL_MERITOCRACIA='S' THEN ID_BENEFICIARIO END)` | `Mulheres Meritocracia = CALCULATE(DISTINCTCOUNT(DIM_BENEFICIARIO[ID_BENEFICIARIO]), DIM_BENEFICIARIO[CD_SEXO]="F", DIM_CONTRATO[FL_MERITOCRACIA]="S")` | Avaliar equidade e performance de programas meritocráticos |
| **Qtd por Ramo de Atividade** | Volume da carteira por setor econômico (CNAE/Ramo) | `TB_EMPRESA.CD_CNAE`, `TB_EMPRESA.DS_RAMO_ATIVIDADE`, `TB_CONTRATO.ID_EMPRESA` | Contagem de vidas ou contratos por ramo | `DS_RAMO_ATIVIDADE, COUNT(DISTINCT ID_BENEFICIARIO)` (ou `ID_CONTRATO`) | `Qtd por Ramo = DISTINCTCOUNT(DIM_BENEFICIARIO[ID_BENEFICIARIO])` por `DIM_EMPRESA[DS_RAMO_ATIVIDADE]` | Identificar segmentos mais rentáveis e com maior risco |

---

## 4) Regras de padronização recomendadas

1. **Competência mensal única** (`DT_COMPETENCIA`) para todos os indicadores financeiros.
2. **Status oficial de ativo**: manter regra única para `ST_BENEFICIARIO='ATIVO'`.
3. **Churn e permanência** sempre em base de vidas (não contratos), salvo análise específica.
4. **Inadimplência** por valor (financeiro) e também por quantidade de títulos.
5. **Média por operadora** padronizada como ticket médio (evitar múltiplas interpretações).
6. **Meritocracia**: formalizar em dicionário o significado do flag (`FL_MERITOCRACIA`) para não gerar ambiguidade.

---

## 5) KPIs derivados (opcional, alta recomendação)

- **Spread %** = `Spread / Valor Saúde Praticado`
- **Repasse %** = `Repasse / Valor NET`
- **Coparticipação %** = `Coparticipação / Valor Saúde Praticado`
- **Churn Líquido** = `(Cancelamentos - Reativações) / Vidas Início`
- **CAC Expandido** = `(Comissão + Marketing + Implantação + Incentivos) / Qtd Vendas`

---

## 6) Próximo passo técnico sugerido

1. Validar nomes físicos reais do ERP com DBA.
2. Criar `VIEW` canônica por assunto: comercial, carteira, faturamento, repasse.
3. Publicar camada semântica no Power BI com medidas DAX oficiais.
4. Fechar um glossário de regras de negócio (churn, ativo, inadimplência, meritocracia, spread).
