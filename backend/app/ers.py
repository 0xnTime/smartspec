from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models import (
    Project,
    Requirement,
    RequirementPriority,
    RequirementStatus,
    RequirementType,
)

_TYPE_SECTION_TITLES: dict[RequirementType, str] = {
    RequirementType.functional: "Requisitos Funcionais",
    RequirementType.non_functional: "Requisitos Não Funcionais",
    RequirementType.business_rule: "Regras de Negócio",
}

_TYPE_ORDER: tuple[RequirementType, ...] = (
    RequirementType.functional,
    RequirementType.non_functional,
    RequirementType.business_rule,
)

_STATUS_LABELS: dict[RequirementStatus, str] = {
    RequirementStatus.draft: "Rascunho",
    RequirementStatus.in_review: "Em revisão",
    RequirementStatus.approved: "Aprovado",
    RequirementStatus.rejected: "Rejeitado",
    RequirementStatus.changes_requested: "Mudanças solicitadas",
}

_PRIORITY_LABELS: dict[RequirementPriority, str] = {
    RequirementPriority.low: "Baixa",
    RequirementPriority.medium: "Média",
    RequirementPriority.high: "Alta",
}

_EMPTY = "—"


def _esc(value: object) -> str:

    if value is None:
        return _EMPTY
    text = str(value).strip()
    if not text:
        return _EMPTY
    return escape(text).replace("\r\n", "\n").replace("\n", "<br/>")


def _format_date(value: object) -> str:
    if value is None:
        return _EMPTY
    try:
        return value.strftime("%d/%m/%Y")
    except AttributeError:
        return _esc(value)


def _format_money(value: Decimal | None) -> str:
    if value is None:
        return _EMPTY

    formatted = f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {formatted}"


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "ErsTitle",
            parent=base["Title"],
            fontSize=22,
            leading=26,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "ErsSubtitle",
            parent=base["Normal"],
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#555555"),
            spaceAfter=12,
        ),
        "h2": ParagraphStyle(
            "ErsH2",
            parent=base["Heading2"],
            fontSize=15,
            leading=19,
            spaceBefore=14,
            spaceAfter=6,
            textColor=colors.HexColor("#1a3b5d"),
        ),
        "h3": ParagraphStyle(
            "ErsH3",
            parent=base["Heading3"],
            fontSize=12,
            leading=16,
            spaceBefore=10,
            spaceAfter=4,
            textColor=colors.HexColor("#1a3b5d"),
        ),
        "body": ParagraphStyle(
            "ErsBody",
            parent=base["BodyText"],
            fontSize=10,
            leading=14,
        ),
        "label": ParagraphStyle(
            "ErsLabel",
            parent=base["BodyText"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#444444"),
        ),
        "note": ParagraphStyle(
            "ErsNote",
            parent=base["Italic"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#777777"),
            spaceBefore=4,
            spaceAfter=8,
        ),
    }


def _info_table(rows: list[tuple[str, str]], styles: dict[str, ParagraphStyle]) -> Table:
    data = [
        [Paragraph(label, styles["label"]), Paragraph(value, styles["body"])]
        for label, value in rows
    ]
    table = Table(data, colWidths=[45 * mm, 120 * mm])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f2f5f8")),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#dddddd")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def _requirement_flowables(
    requirement: Requirement, styles: dict[str, ParagraphStyle]
) -> list:
    heading = f"{_esc(requirement.code)} — {_esc(requirement.title)}"
    rows: list[tuple[str, str]] = [
        ("Descrição", _esc(requirement.description)),
        ("Ator", _esc(requirement.actor)),
        ("Prioridade", _PRIORITY_LABELS.get(requirement.priority, _EMPTY)),
        ("Status", _STATUS_LABELS.get(requirement.status, _EMPTY)),
        ("Critérios de aceitação", _esc(requirement.acceptance_criteria)),
        ("Regras de negócio", _esc(requirement.business_rules)),
        ("Dependências", _esc(requirement.dependencies)),
    ]
    return [
        Paragraph(heading, styles["h3"]),
        _info_table(rows, styles),
        Spacer(1, 6),
    ]


def build_ers_pdf(
    project: Project,
    requirements: list[Requirement],
    *,
    only_status: RequirementStatus | None = None,
    generated_at: datetime | None = None,
) -> bytes:
    buffer = BytesIO()
    styles = _styles()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title=f"ERS — {project.name}",
        author=project.manager or "",
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        pageCompression=0,
    )

    generated = generated_at or datetime.now()
    story: list = []
    story.append(Paragraph("Especificação de Requisitos de Software", styles["title"]))
    story.append(Paragraph(_esc(project.name), styles["subtitle"]))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1a3b5d")))
    story.append(Spacer(1, 10))

    cover_rows: list[tuple[str, str]] = [
        ("Gerente do Projeto", _esc(project.manager)),
        ("Patrocinador", _esc(project.sponsor)),
        ("E-mail de contato", _esc(project.contact_email)),
        ("Telefone", _esc(project.contact_phone)),
        ("Data de início esperada", _format_date(project.expected_start_date)),
        ("Data de término esperada", _format_date(project.expected_end_date)),
        ("Economia esperada", _format_money(project.expected_savings)),
        ("Custos estimados", _format_money(project.estimated_costs)),
        ("Documento gerado em", generated.strftime("%d/%m/%Y %H:%M")),
    ]
    story.append(_info_table(cover_rows, styles))

    if only_status is not None:
        label = _STATUS_LABELS.get(only_status, only_status.value)
        story.append(
            Paragraph(
                f"Documento filtrado: somente requisitos com status “{label}”.",
                styles["note"],
            )
        )

    story.append(Paragraph("1. Introdução", styles["h2"]))
    intro_rows: list[tuple[str, str]] = [
        ("Descrição", _esc(project.description)),
        ("Problema ou questão", _esc(project.problem)),
        ("Objetivo do projeto", _esc(project.objective)),
        ("Metas / métricas", _esc(project.goals_metrics)),
        ("Produtos esperados", _esc(project.expected_deliverables)),
    ]
    story.append(_info_table(intro_rows, styles))

    story.append(Paragraph("2. Requisitos", styles["h2"]))

    if not requirements:
        story.append(
            Paragraph("Nenhum requisito cadastrado para este projeto.", styles["body"])
        )
    else:
        grouped: dict[RequirementType, list[Requirement]] = {
            req_type: [] for req_type in _TYPE_ORDER
        }
        for requirement in requirements:
            grouped.setdefault(requirement.type, []).append(requirement)

        section_number = 0
        for req_type in _TYPE_ORDER:
            bucket = grouped.get(req_type, [])
            if not bucket:
                continue
            section_number += 1
            title = _TYPE_SECTION_TITLES.get(req_type, req_type.value)
            story.append(Paragraph(f"2.{section_number}. {title}", styles["h3"]))
            for requirement in bucket:
                story.extend(_requirement_flowables(requirement, styles))

    doc.build(story)
    return buffer.getvalue()
