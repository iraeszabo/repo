#!/usr/bin/env python3
"""
Gera a documentacao tecnica V1.1 totalmente nominal de um modelo semantico
a partir de um pacote de metadados CSV.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple


REQUIRED_FILES = {
    "tables.csv": ("table_name",),
    "columns.csv": ("table_name", "column_name", "data_type"),
    "measures.csv": ("table_name", "measure_name", "dax_expression"),
    "relationships.csv": ("from_table", "from_column", "to_table", "to_column"),
    "pages.csv": ("page_name",),
    "visuals.csv": ("page_name", "visual_name", "visual_type"),
}

OPTIONAL_FILES = {
    "business_rules.csv": (
        "rule_id",
        "rule_name",
        "rule_description",
        "related_measure",
        "related_table",
        "approval_status",
        "owner",
    )
}


def normalize_text(value: str) -> str:
    return (value or "").strip()


def to_bool_text(value: str) -> str:
    v = normalize_text(value).lower()
    if v in {"1", "true", "sim", "yes", "y"}:
        return "Sim"
    if v in {"0", "false", "nao", "no", "n"}:
        return "Nao"
    return value.strip() if value else "-"


def md_escape(value: str) -> str:
    text = normalize_text(value)
    if not text:
        return "-"
    text = text.replace("|", "\\|")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\n", "<br>")
    return text


def compact_formula(value: str, limit: int = 200) -> str:
    normalized = re.sub(r"\s+", " ", normalize_text(value))
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 3] + "..."


def split_multi(raw: str) -> List[str]:
    if not normalize_text(raw):
        return []
    return [part.strip() for part in raw.split(";") if part.strip()]


def read_csv(path: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    if not path.exists():
        return [], []

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        rows: List[Dict[str, str]] = []
        for row in reader:
            cleaned: Dict[str, str] = {}
            for key in headers:
                cleaned[key] = normalize_text(row.get(key, ""))
            rows.append(cleaned)
    return headers, rows


def require_headers(file_name: str, headers: Sequence[str], required: Sequence[str]) -> List[str]:
    missing = [h for h in required if h not in headers]
    if not missing:
        return []
    return [f"Arquivo {file_name} sem colunas obrigatorias: {', '.join(missing)}"]


def infer_table_role(table_name: str) -> str:
    name = table_name.upper()
    if name.startswith(("FAT_", "FACT_", "FCT_")):
        return "Fato"
    if name.startswith(("DIM_", "D_", "DM_")):
        return "Dimensao"
    if name.startswith(("BRG_", "BRIDGE_", "PONTE_")):
        return "Ponte"
    if name.startswith(("PAR_", "PARAM_")):
        return "Parametro"
    if name.startswith(("AUX_", "STG_", "TMP_")):
        return "Auxiliar"
    if "CALENDAR" in name or "CALENDARIO" in name or name == "DIM_DATE":
        return "Calendario"
    return "Nao classificado"


def parse_order(value: str) -> int:
    raw = normalize_text(value)
    if not raw:
        return 999999
    try:
        return int(raw)
    except ValueError:
        return 999999


def completeness(numerator: int, denominator: int) -> str:
    if denominator <= 0:
        return "0,00%"
    pct = (numerator / denominator) * 100
    return f"{pct:,.2f}%".replace(",", "X").replace(".", ",").replace("X", ".")


def load_package(input_dir: Path):
    errors: List[str] = []
    payload = {}

    for file_name, required_cols in REQUIRED_FILES.items():
        headers, rows = read_csv(input_dir / file_name)
        if not headers and not rows:
            errors.append(f"Arquivo obrigatorio ausente: {file_name}")
            payload[file_name] = {"headers": [], "rows": []}
            continue
        errors.extend(require_headers(file_name, headers, required_cols))
        payload[file_name] = {"headers": headers, "rows": rows}

    for file_name, _ in OPTIONAL_FILES.items():
        headers, rows = read_csv(input_dir / file_name)
        payload[file_name] = {"headers": headers, "rows": rows}

    if errors:
        msg = "\n".join(f"- {e}" for e in errors)
        raise ValueError(f"Pacote invalido:\n{msg}")

    return payload


def build_doc(
    project: str,
    model_mode: str,
    payload: dict,
) -> str:
    tables_rows = payload["tables.csv"]["rows"]
    columns_rows = payload["columns.csv"]["rows"]
    measures_rows = payload["measures.csv"]["rows"]
    relationships_rows = payload["relationships.csv"]["rows"]
    pages_rows = payload["pages.csv"]["rows"]
    visuals_rows = payload["visuals.csv"]["rows"]
    rules_rows = payload["business_rules.csv"]["rows"]

    table_names = set()
    for row in tables_rows:
        table_names.add(row["table_name"])
    for row in columns_rows:
        table_names.add(row["table_name"])
    for row in measures_rows:
        table_names.add(row["table_name"])
    for row in relationships_rows:
        table_names.add(row["from_table"])
        table_names.add(row["to_table"])
    table_names.discard("")
    sorted_tables = sorted(table_names)

    table_meta: Dict[str, Dict[str, str]] = {}
    for row in tables_rows:
        name = row.get("table_name", "")
        if name and name not in table_meta:
            table_meta[name] = row

    columns_by_table: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    for row in columns_rows:
        columns_by_table[row["table_name"]].append(row)

    measures_by_table: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    for row in measures_rows:
        measures_by_table[row["table_name"]].append(row)

    pages_by_name: Dict[str, Dict[str, str]] = {}
    for row in pages_rows:
        page_name = row["page_name"]
        if page_name and page_name not in pages_by_name:
            pages_by_name[page_name] = row

    visuals_by_page: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    for row in visuals_rows:
        visuals_by_page[row["page_name"]].append(row)

    page_names = sorted(
        set([p["page_name"] for p in pages_rows if p.get("page_name")] + list(visuals_by_page.keys())),
        key=lambda p: (parse_order(pages_by_name.get(p, {}).get("page_order", "")), p),
    )

    role_counter = Counter(infer_table_role(tn) for tn in sorted_tables)

    total_tables = len(sorted_tables)
    total_columns = len(columns_rows)
    total_measures = len(measures_rows)
    total_relationships = len(relationships_rows)
    total_pages = len(page_names)
    total_visuals = len(visuals_rows)

    # Quality / consistency checks
    table_desc_ok = sum(1 for t in sorted_tables if normalize_text(table_meta.get(t, {}).get("description", "")))
    column_desc_ok = sum(1 for c in columns_rows if normalize_text(c.get("description", "")))
    measure_desc_ok = sum(1 for m in measures_rows if normalize_text(m.get("description", "")))

    relationship_named = sum(1 for r in relationships_rows if normalize_text(r.get("relationship_name", "")))
    relationship_active = sum(1 for r in relationships_rows if to_bool_text(r.get("is_active", "")) == "Sim")

    # Referential consistency
    known_tables = set(sorted_tables)
    rel_table_integrity_ok = 0
    for r in relationships_rows:
        if r["from_table"] in known_tables and r["to_table"] in known_tables:
            rel_table_integrity_ok += 1

    page_ref_ok = sum(1 for v in visuals_rows if v["page_name"] in page_names)

    known_measures = {f"{m['table_name']}|{m['measure_name']}" for m in measures_rows}
    measure_usage = Counter()
    field_usage = Counter()
    visual_measure_refs_ok = 0

    for v in visuals_rows:
        used_measures = split_multi(v.get("used_measures", ""))
        used_fields = split_multi(v.get("used_fields", ""))

        for m in used_measures:
            measure_usage[m] += 1
            if "|" in m:
                token = m
            elif "." in m:
                parts = m.split(".", 1)
                token = f"{parts[0]}|{parts[1]}"
            else:
                token = ""
            if token and token in known_measures:
                visual_measure_refs_ok += 1

        for f in used_fields:
            field_usage[f] += 1

    # Sections
    lines: List[str] = []
    today = dt.date.today().isoformat()

    lines.append("# DOCUMENTACAO TECNICA OFICIAL V1.1 (TOTALMENTE NOMINAL)")
    lines.append(f"## Modelo Semantico e Dashboard - {project}")
    lines.append("")
    lines.append(f"**Projeto:** {project}")
    lines.append("**Versao do documento:** 1.1")
    lines.append(f"**Data de emissao:** {today}")
    lines.append("**Publico alvo:** Profissionais de dados, BI, analytics engineering, governanca e auditoria tecnica")
    lines.append(f"**Modo do modelo:** {model_mode}")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 1. VISAO GERAL DO PROJETO")
    lines.append("")
    lines.append("### 1.1 Objetivo")
    lines.append(
        "Documentar de forma nominal e auditavel o modelo semantico e o dashboard, "
        "incluindo tabelas, campos, relacionamentos, medidas DAX e organizacao por pagina."
    )
    lines.append("")
    lines.append("### 1.2 Escopo consolidado")
    lines.append("")
    lines.append("| Indicador | Valor |")
    lines.append("|---|---:|")
    lines.append(f"| Total de tabelas | {total_tables} |")
    lines.append(f"| Total de colunas | {total_columns} |")
    lines.append(f"| Total de medidas | {total_measures} |")
    lines.append(f"| Total de relacionamentos | {total_relationships} |")
    lines.append(f"| Total de paginas | {total_pages} |")
    lines.append(f"| Total de visuais | {total_visuals} |")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 2. ARQUITETURA DO MODELO SEMANTICO")
    lines.append("")
    lines.append("### 2.1 Composicao por papel semantico (inferida por nomenclatura)")
    lines.append("")
    lines.append("| Papel semantico | Qtde de tabelas |")
    lines.append("|---|---:|")
    for role_name in sorted(role_counter.keys()):
        lines.append(f"| {role_name} | {role_counter[role_name]} |")
    lines.append("")
    lines.append("### 2.2 Diretrizes estruturais")
    lines.append("- Priorizar topologia em estrela para dominios de negocio centrais.")
    lines.append("- Minimizar relacionamentos ambiguos e caminhos de filtro concorrentes.")
    lines.append("- Centralizar regras de negocio em medidas DAX documentadas.")
    lines.append("- Garantir rastreabilidade de KPI ate o nivel de campo.")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 3. INVENTARIO COMPLETO DE TABELAS")
    lines.append("")
    lines.append("| Tabela | Papel inferido | Colunas | Medidas | Is Hidden | Descricao |")
    lines.append("|---|---|---:|---:|---|---|")
    for t in sorted_tables:
        tmeta = table_meta.get(t, {})
        lines.append(
            f"| {md_escape(t)} | {infer_table_role(t)} | {len(columns_by_table.get(t, []))} | "
            f"{len(measures_by_table.get(t, []))} | {to_bool_text(tmeta.get('is_hidden', ''))} | "
            f"{md_escape(tmeta.get('description', ''))} |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 3.1 DICIONARIO DE DADOS CAMPO A CAMPO")
    lines.append("")
    lines.append(
        "| Tabela | Coluna | Tipo de dado | Nulo | Chave | Unica | Sort By | Formato | "
        "Sensibilidade | Descricao | Origem |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for row in sorted(columns_rows, key=lambda r: (r.get("table_name", ""), r.get("column_name", ""))):
        lines.append(
            f"| {md_escape(row.get('table_name', ''))} | {md_escape(row.get('column_name', ''))} | "
            f"{md_escape(row.get('data_type', ''))} | {to_bool_text(row.get('is_nullable', ''))} | "
            f"{to_bool_text(row.get('is_key', ''))} | {to_bool_text(row.get('is_unique', ''))} | "
            f"{md_escape(row.get('sort_by_column', ''))} | {md_escape(row.get('format_string', ''))} | "
            f"{md_escape(row.get('sensitivity_class', ''))} | {md_escape(row.get('description', ''))} | "
            f"{md_escape(row.get('source_column', ''))} |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 4. MATRIZ DE RELACIONAMENTOS")
    lines.append("")
    lines.append(
        "| Relacionamento | Origem | Destino | Cardinalidade | Direcao filtro | Ativo | "
        "Security Filtering |"
    )
    lines.append("|---|---|---|---|---|---|---|")
    for idx, r in enumerate(relationships_rows, start=1):
        rel_name = r.get("relationship_name", "") or f"REL_{idx:03d}"
        origin = f"{r.get('from_table', '')}.{r.get('from_column', '')}"
        target = f"{r.get('to_table', '')}.{r.get('to_column', '')}"
        lines.append(
            f"| {md_escape(rel_name)} | {md_escape(origin)} | {md_escape(target)} | "
            f"{md_escape(r.get('cardinality', ''))} | {md_escape(r.get('cross_filter_direction', ''))} | "
            f"{to_bool_text(r.get('is_active', ''))} | {md_escape(r.get('security_filtering_behavior', ''))} |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 5. MEDIDAS E METRICAS")
    lines.append("")
    lines.append("### 5.1 Catalogo nominal de medidas")
    lines.append("")
    lines.append("| Tabela | Medida | Display Folder | Formato | Is Hidden | Descricao | DAX (resumo) |")
    lines.append("|---|---|---|---|---|---|---|")
    for m in sorted(measures_rows, key=lambda x: (x.get("table_name", ""), x.get("measure_name", ""))):
        lines.append(
            f"| {md_escape(m.get('table_name', ''))} | {md_escape(m.get('measure_name', ''))} | "
            f"{md_escape(m.get('display_folder', ''))} | {md_escape(m.get('format_string', ''))} | "
            f"{to_bool_text(m.get('is_hidden', ''))} | {md_escape(m.get('description', ''))} | "
            f"{md_escape(compact_formula(m.get('dax_expression', '')))} |"
        )
    lines.append("")
    lines.append("### 5.2 Formulas DAX completas")
    lines.append("")
    if not measures_rows:
        lines.append("Sem medidas no pacote informado.")
        lines.append("")
    else:
        for idx, m in enumerate(
            sorted(measures_rows, key=lambda x: (x.get("table_name", ""), x.get("measure_name", ""))),
            start=1,
        ):
            lines.append(f"#### MED_{idx:03d} - {m.get('table_name', '')}.{m.get('measure_name', '')}")
            lines.append("")
            lines.append("```DAX")
            lines.append(m.get("dax_expression", ""))
            lines.append("```")
            lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 6. DOCUMENTACAO POR PAGINA DO DASHBOARD")
    lines.append("")
    lines.append("### 6.1 Inventario nominal de paginas")
    lines.append("")
    lines.append("| Pagina | Ordem | Publico | Is Hidden | Tooltip | Descricao | Qtde visuais |")
    lines.append("|---|---:|---|---|---|---|---:|")
    for p in page_names:
        pmeta = pages_by_name.get(p, {})
        lines.append(
            f"| {md_escape(p)} | {md_escape(pmeta.get('page_order', ''))} | "
            f"{md_escape(pmeta.get('target_audience', ''))} | {to_bool_text(pmeta.get('is_hidden', ''))} | "
            f"{to_bool_text(pmeta.get('tooltip_page', ''))} | {md_escape(pmeta.get('page_description', ''))} | "
            f"{len(visuals_by_page.get(p, []))} |"
        )
    lines.append("")
    lines.append("### 6.2 Detalhamento de visuais por pagina")
    lines.append("")
    for p in page_names:
        lines.append(f"#### Pagina: {p}")
        lines.append("")
        page_visuals = visuals_by_page.get(p, [])
        if not page_visuals:
            lines.append("Sem visuais mapeados para esta pagina.")
            lines.append("")
            continue
        lines.append("| Visual | Tipo | Titulo | Medidas usadas | Campos usados | Contexto principal de filtro |")
        lines.append("|---|---|---|---|---|---|")
        for v in page_visuals:
            lines.append(
                f"| {md_escape(v.get('visual_name', ''))} | {md_escape(v.get('visual_type', ''))} | "
                f"{md_escape(v.get('visual_title', ''))} | {md_escape(v.get('used_measures', ''))} | "
                f"{md_escape(v.get('used_fields', ''))} | {md_escape(v.get('main_filter_context', ''))} |"
            )
        lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 7. FLUXO DE DADOS E DEPENDENCIA ANALITICA")
    lines.append("")
    lines.append("### 7.1 Cadeia de dependencia")
    lines.append("Origem -> Tabelas semanticas -> Colunas -> Medidas DAX -> Visuais -> Paginas de negocio")
    lines.append("")
    lines.append("### 7.2 Indicadores de dependencia")
    lines.append("")
    lines.append("| Indicador | Valor |")
    lines.append("|---|---:|")
    lines.append(f"| Referencias de medidas em visuais (totais) | {sum(measure_usage.values())} |")
    lines.append(f"| Referencias de campos em visuais (totais) | {sum(field_usage.values())} |")
    lines.append(f"| Relacionamentos com integridade de tabelas | {rel_table_integrity_ok}/{total_relationships} |")
    lines.append(f"| Visuais apontando para paginas validas | {page_ref_ok}/{total_visuals} |")
    lines.append("")
    lines.append("### 7.3 Medidas mais usadas em visuais")
    lines.append("")
    lines.append("| Medida (token) | Qtde de usos em visuais |")
    lines.append("|---|---:|")
    for measure_token, qty in measure_usage.most_common(20):
        lines.append(f"| {md_escape(measure_token)} | {qty} |")
    if not measure_usage:
        lines.append("| - | 0 |")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 8. REGRAS DE NEGOCIO CONSOLIDADAS")
    lines.append("")
    if rules_rows:
        lines.append("| Regra ID | Nome da regra | Descricao | Medida relacionada | Tabela relacionada | Status | Owner |")
        lines.append("|---|---|---|---|---|---|---|")
        for row in rules_rows:
            lines.append(
                f"| {md_escape(row.get('rule_id', ''))} | {md_escape(row.get('rule_name', ''))} | "
                f"{md_escape(row.get('rule_description', ''))} | {md_escape(row.get('related_measure', ''))} | "
                f"{md_escape(row.get('related_table', ''))} | {md_escape(row.get('approval_status', ''))} | "
                f"{md_escape(row.get('owner', ''))} |"
            )
    else:
        lines.append(
            "Arquivo `business_rules.csv` nao informado. Recomenda-se preencher as regras para "
            "homologacao funcional e rastreabilidade de KPI."
        )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 9. AVALIACAO TECNICA DO MODELO")
    lines.append("")
    lines.append("### 9.1 Matriz de completude dos metadados")
    lines.append("")
    lines.append("| Item de completude | Cobertura |")
    lines.append("|---|---|")
    lines.append(f"| Descricao em tabelas | {table_desc_ok}/{total_tables} ({completeness(table_desc_ok, total_tables)}) |")
    lines.append(
        f"| Descricao em colunas | {column_desc_ok}/{total_columns} ({completeness(column_desc_ok, total_columns)}) |"
    )
    lines.append(
        f"| Descricao em medidas | {measure_desc_ok}/{total_measures} ({completeness(measure_desc_ok, total_measures)}) |"
    )
    lines.append(
        f"| Nome de relacionamento informado | {relationship_named}/{total_relationships} "
        f"({completeness(relationship_named, total_relationships)}) |"
    )
    lines.append(
        f"| Relacionamentos ativos | {relationship_active}/{total_relationships} "
        f"({completeness(relationship_active, total_relationships)}) |"
    )
    lines.append("")
    lines.append("### 9.2 Diagnostico tecnico")
    lines.append("")
    lines.append("- Verificar medidas sem descricao funcional para reduzir ambiguidade de interpretacao.")
    lines.append("- Garantir naming padrao para relacionamentos e folders de medidas.")
    lines.append("- Revisar visual-measure binding para eliminar referencias nao resolvidas.")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 10. PADROES DE GOVERNANCA E BOAS PRATICAS")
    lines.append("")
    lines.append("1. Nomear tabelas por papel semantico (`FAT_`, `DIM_`, `AUX_`, `PAR_`).")
    lines.append("2. Padronizar medidas com prefixos funcionais (`KPI_`, `VL_`, `QT_`, `TX_`).")
    lines.append("3. Exigir owner e descricao funcional para toda metrica publicada.")
    lines.append("4. Versionar alteracoes de DAX e relacionamentos com trilha de aprovacao.")
    lines.append("5. Implementar regressao automatizada para KPIs criticos.")
    lines.append("6. Classificar sensibilidade de colunas e aplicar controles de acesso.")
    lines.append("")
    lines.append("### Checklist final de publicacao")
    lines.append("- [ ] Inventario nominal de tabelas revisado")
    lines.append("- [ ] Dicionario campo a campo completo")
    lines.append("- [ ] Relacionamentos validados")
    lines.append("- [ ] Formulas DAX homologadas")
    lines.append("- [ ] Paginas e visuais documentados")
    lines.append("- [ ] Regras de negocio aprovadas")
    lines.append("- [ ] Testes de consistencia executados")
    lines.append("")

    return "\n".join(lines) + "\n"


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Gera documentacao V1.1 nominal do modelo semantico e dashboard."
    )
    parser.add_argument("--input-dir", required=True, help="Diretorio contendo o pacote CSV de metadados.")
    parser.add_argument("--output", required=True, help="Arquivo Markdown de saida.")
    parser.add_argument("--project", required=True, help="Nome do projeto.")
    parser.add_argument("--model-mode", default="Nao informado", help="Modo do modelo (Import, DirectQuery, etc).")
    return parser.parse_args(argv)


def main(argv: Sequence[str]) -> int:
    args = parse_args(argv)
    input_dir = Path(args.input_dir).resolve()
    output_file = Path(args.output).resolve()

    if not input_dir.exists() or not input_dir.is_dir():
        print(f"Diretorio de entrada invalido: {input_dir}", file=sys.stderr)
        return 2

    try:
        payload = load_package(input_dir)
        content = build_doc(args.project, args.model_mode, payload)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 3

    output_file.write_text(content, encoding="utf-8")
    print(f"Documentacao gerada com sucesso: {output_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
