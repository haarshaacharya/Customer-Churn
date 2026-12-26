from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_executive_brief_pdf(brief_data: dict[str, Any], output_path: str | Path) -> Path:
    """Render a clean one-page Monday Morning Executive Brief PDF using ReportLab."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out),
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=36,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BriefTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    sub_style = ParagraphStyle(
        "BriefSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=10,
        spaceAfter=6,
    )

    elements: list[Any] = []
    elements.append(Paragraph("SmartChurn — Executive Churn Brief", title_style))
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    elements.append(
        Paragraph(
            f"Company: <b>{brief_data.get('company_name', 'Workspace')}</b> &nbsp;|&nbsp; "
            f"Dataset: <b>{brief_data.get('dataset_name', '-')}</b> &nbsp;|&nbsp; "
            f"Model: <b>{brief_data.get('model_name', '-')}</b> (Grade {brief_data.get('model_grade', '-')}) &nbsp;|&nbsp; "
            f"Generated: {generated_at}",
            sub_style,
        )
    )

    # KPI Summary Grid
    kpi_rows = [
        ["Total Customers", "High-Risk Accounts", "Monthly Revenue at Risk", "Monthly Saved Revenue"],
        [
            str(brief_data.get("total_customers", 0)),
            str(brief_data.get("high_risk_customers", 0)),
            f"${brief_data.get('total_revenue_at_risk', 0.0):,.2f}",
            f"${brief_data.get('total_monthly_revenue_saved', 0.0):,.2f}",
        ],
    ]
    kpi_table = Table(kpi_rows, colWidths=[130, 130, 135, 135])
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f8fafc")),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 1), (-1, 1), 12),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    elements.append(kpi_table)
    elements.append(Spacer(1, 10))

    # Top 5 Accounts to Call
    elements.append(Paragraph("Top 5 Accounts to Call (Ranked by Monthly Revenue at Risk)", h2_style))
    top_accounts = brief_data.get("top_accounts", [])
    acct_rows = [["Customer ID", "Risk", "Churn Prob.", "Monthly Charges", "Rev. at Risk", "Status"]]
    if top_accounts:
        for acct in top_accounts[:5]:
            acct_rows.append([
                str(acct.get("customer_id", "-")),
                str(acct.get("risk_level", "-")).upper(),
                f"{float(acct.get('churn_probability', 0.0)) * 100:.1f}%",
                f"${float(acct.get('monthly_charges', 0.0)):,.2f}",
                f"${float(acct.get('expected_revenue_at_risk', 0.0)):,.2f}",
                str(acct.get("display_status", "Pending")),
            ])
    else:
        acct_rows.append(["No scored customers available", "-", "-", "-", "-", "-"])

    acct_table = Table(acct_rows, colWidths=[115, 55, 75, 95, 95, 95])
    acct_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(acct_table)
    elements.append(Spacer(1, 10))

    # Top 3 Reasons Customers Leave
    elements.append(Paragraph("Top 3 Drivers of Customer Churn (SHAP Global Importance)", h2_style))
    top_reasons = brief_data.get("top_churn_reasons", [])
    if top_reasons:
        for i, reason in enumerate(top_reasons[:3], start=1):
            elements.append(
                Paragraph(
                    f"{i}. <b>{reason.get('feature', '-')}</b> — Mean |SHAP| impact: {float(reason.get('mean_absolute_shap', 0.0)):.4f}",
                    styles["Normal"],
                )
            )
    else:
        elements.append(Paragraph("No global SHAP drivers computed yet.", styles["Normal"]))

    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Retention Execution Summary", h2_style))
    ret_summary = brief_data.get("retention_summary", {})
    elements.append(
        Paragraph(
            f"Pending: <b>{ret_summary.get('pending_customers', 0)}</b> &nbsp;|&nbsp; "
            f"Contacted: <b>{ret_summary.get('contacted_customers', 0)}</b> &nbsp;|&nbsp; "
            f"Saved: <b>{ret_summary.get('saved_customers', 0)}</b> &nbsp;|&nbsp; "
            f"Churned: <b>{ret_summary.get('churned_customers', 0)}</b> &nbsp;|&nbsp; "
            f"Annual Saved Revenue: <b>${float(brief_data.get('total_annual_revenue_saved', 0.0)):,.2f}</b>",
            styles["Normal"],
        )
    )

    doc.build(elements)
    return out
