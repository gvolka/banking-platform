import csv
import io
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from django.db.models import Sum
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ledger.models import SORT_CODE

# A payment at half past midnight belongs to the day on the customer's clock
LONDON = ZoneInfo("Europe/London")


@dataclass(frozen=True)
class Row:
    when: datetime
    description: str
    amount_minor: int
    balance_minor: int


@dataclass(frozen=True)
class Statement:
    account: object
    month: datetime
    opening_minor: int
    closing_minor: int
    rows: list


def build(account, year, month):
    start = datetime(year, month, 1, tzinfo=LONDON)
    end = datetime(year + month // 12, month % 12 + 1, 1, tzinfo=LONDON)
    before = account.postings.filter(created_at__lt=start)
    balance = opening = before.aggregate(total=Sum("amount_minor"))["total"] or 0
    rows = []
    for posting in account.postings.filter(created_at__gte=start, created_at__lt=end).order_by(
        "id"
    ):
        balance += posting.amount_minor
        when = posting.created_at.astimezone(LONDON)
        rows.append(Row(when, posting.description, posting.amount_minor, balance))
    return Statement(account, start, opening, balance, rows)


def pounds(amount_minor):
    """Whole numbers all the way: dividing by 100 as a float is how pennies go missing."""
    sign = "-" if amount_minor < 0 else ""
    return f"{sign}{abs(amount_minor) // 100}.{abs(amount_minor) % 100:02d}"


def as_csv(statement):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Date", "Description", "Amount", "Balance", "Currency"])
    for row in statement.rows:
        writer.writerow(
            [
                row.when.date().isoformat(),
                row.description,
                pounds(row.amount_minor),
                pounds(row.balance_minor),
                statement.account.currency,
            ]
        )
    # The mark at the start makes Excel read it as UTF-8
    return out.getvalue().encode("utf-8-sig")


def as_pdf(statement):
    out, styles, account = io.BytesIO(), getSampleStyleSheet(), statement.account
    title = f"Statement for {statement.month:%B %Y}"
    document = SimpleDocTemplate(out, pagesize=A4, title=title, author="Ledgerly")
    table = Table(
        [
            ["Date", "Description", "Amount", "Balance"],
            ["", "Opening balance", "", pounds(statement.opening_minor)],
            *[
                [
                    f"{row.when:%d %b}",
                    Paragraph(_escape(row.description), styles["BodyText"]),
                    pounds(row.amount_minor),
                    pounds(row.balance_minor),
                ]
                for row in statement.rows
            ],
            ["", "Closing balance", "", pounds(statement.closing_minor)],
        ],
        colWidths=[55, 250, 75, 75],
        repeatRows=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, 0), 1, colors.black),
                ("LINEBELOW", (0, 1), (-1, -2), 0.25, colors.lightgrey),
            ]
        )
    )
    numbers = f"Sort code {SORT_CODE} · Account {account.account_number} · {account.currency}"
    document.build(
        [
            Paragraph("Ledgerly", styles["Title"]),
            Paragraph(title, styles["Heading2"]),
            Paragraph(f"{_escape(account.name)}<br/>{numbers}", styles["BodyText"]),
            Spacer(1, 16),
            table,
            Spacer(1, 16),
            Paragraph("A portfolio project with pretend money. Not a real bank.", styles["Italic"]),
        ]
    )
    return out.getvalue()


def _escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
