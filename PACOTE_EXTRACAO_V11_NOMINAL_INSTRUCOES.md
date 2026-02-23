# PACOTE DE EXTRACAO PARA DOCUMENTACAO V1.1 NOMINAL

## Objetivo
Este documento define o pacote de entrada necessario para gerar a **Documentacao Tecnica V1.1 totalmente nominal** do modelo semantico e dashboard.

O gerador automatico espera arquivos CSV com metadados extraidos do modelo Power BI.

---

## 1) Estrutura de arquivos esperada

Coloque os arquivos abaixo em um diretorio, por exemplo `./metadata_v11/`:

1. `tables.csv`
2. `columns.csv`
3. `measures.csv`
4. `relationships.csv`
5. `pages.csv`
6. `visuals.csv`
7. `business_rules.csv` (opcional, recomendado)

---

## 2) Dicionario de cada arquivo

### 2.1 `tables.csv` (obrigatorio)
Colunas obrigatorias:
- `table_name`

Colunas recomendadas:
- `description`
- `is_hidden`
- `storage_mode`
- `refresh_policy`
- `source_system`
- `owner_domain`

### 2.2 `columns.csv` (obrigatorio)
Colunas obrigatorias:
- `table_name`
- `column_name`
- `data_type`

Colunas recomendadas:
- `is_hidden`
- `is_nullable`
- `is_key`
- `is_unique`
- `sort_by_column`
- `format_string`
- `description`
- `source_column`
- `sensitivity_class`

### 2.3 `measures.csv` (obrigatorio)
Colunas obrigatorias:
- `table_name`
- `measure_name`
- `dax_expression`

Colunas recomendadas:
- `description`
- `format_string`
- `display_folder`
- `is_hidden`
- `owner_domain`
- `validation_test`

### 2.4 `relationships.csv` (obrigatorio)
Colunas obrigatorias:
- `from_table`
- `from_column`
- `to_table`
- `to_column`

Colunas recomendadas:
- `relationship_name`
- `cardinality`
- `cross_filter_direction`
- `is_active`
- `security_filtering_behavior`

### 2.5 `pages.csv` (obrigatorio)
Colunas obrigatorias:
- `page_name`

Colunas recomendadas:
- `page_order`
- `page_description`
- `target_audience`
- `is_hidden`
- `tooltip_page`

### 2.6 `visuals.csv` (obrigatorio)
Colunas obrigatorias:
- `page_name`
- `visual_name`
- `visual_type`

Colunas recomendadas:
- `visual_title`
- `used_measures` (separar por `;`)
- `used_fields` (separar por `;`)
- `main_filter_context`

### 2.7 `business_rules.csv` (opcional)
Colunas recomendadas:
- `rule_id`
- `rule_name`
- `rule_description`
- `related_measure`
- `related_table`
- `approval_status`
- `owner`

---

## 3) Regras de qualidade do pacote

1. Nao usar separador decimal como delimitador CSV (usar virgula para separacao de colunas).
2. Garantir encoding UTF-8.
3. Nao duplicar `table_name + column_name` em `columns.csv`.
4. Nao duplicar `table_name + measure_name` em `measures.csv`.
5. Em `relationships.csv`, garantir coerencia entre tabelas e colunas existentes.
6. Em `visuals.csv`, valores de `page_name` devem existir em `pages.csv`.

---

## 4) Comando para gerar a V1.1 nominal

Depois de preencher o pacote, execute:

```bash
python3 gerar_documentacao_v11_nominal.py \
  --input-dir ./metadata_v11 \
  --output ./DOCUMENTACAO_TECNICA_MODELO_SEMANTICO_RESULTADO_DE_CONTRATO_V17_GAMA_RECON_V11_NOMINAL.md \
  --project "RESULTADO DE CONTRATO V17 GAMA RECON" \
  --model-mode "Import"
```

---

## 5) Observacao

Sem os metadados nominais, a documentacao nao consegue listar objetos reais (tabelas, campos, medidas, relacionamentos e paginas).  
Este pacote elimina essa lacuna e permite produzir a versao oficial V1.1 totalmente auditavel.
