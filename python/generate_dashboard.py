import pandas as pd
from sqlalchemy import create_engine
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
import tempfile
import os
import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter
from pathlib import Path

# ---- 1) Connect to Postgres ----
DB_USER = "postgres"
DB_PASS = "your_password"
DB_HOST = "127.0.0.1"
DB_PORT = "5432"
DB_NAME = "ecommerce_etl"

if not DB_PASS:
    raise ValueError(
        "DB_PASS is not set. Set it as an environment variable before running.\n"
        "PowerShell:\n"
        '  $env:DB_PASS="your_password"\n'
        "CMD:\n"
        "  set DB_PASS=your_password\n"
    )

engine = create_engine(f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}")


def comma_formatter(x, pos):
    return f"{x:,.0f}"


# ============================
# 1) EXTRACT
# ============================
sales_monthly = pd.read_sql("SELECT * FROM mart.sales_monthly ORDER BY month_start_date;", engine)
category_perf = pd.read_sql("SELECT * FROM mart.category_performance ORDER BY revenue DESC;", engine)
vs_target = pd.read_sql("SELECT * FROM mart.sales_vs_target ORDER BY month_start_date, category;", engine)

# Normalize date columns
sales_monthly["month_start_date"] = pd.to_datetime(sales_monthly["month_start_date"], errors="coerce")
vs_target["month_start_date"] = pd.to_datetime(vs_target["month_start_date"], errors="coerce")

# Drop rows with no month (prevents blank chart points/lines)
sales_monthly = sales_monthly.dropna(subset=["month_start_date"])
vs_target = vs_target.dropna(subset=["month_start_date"])

# ============================
# 2) CHART HELPERS
# ============================
tmpdir = tempfile.mkdtemp()


def _save_current_fig(filename, dpi=200):
    path = os.path.join(tmpdir, filename)
    plt.tight_layout()
    plt.savefig(path, dpi=dpi)
    plt.close()
    return path


def save_line_chart(df, xcol, ycol, title, y_label, filename):
    d = df[[xcol, ycol]].copy()
    d[xcol] = pd.to_datetime(d[xcol], errors="coerce")
    d = d.dropna(subset=[xcol])

    plt.figure(figsize=(10, 6))
    plt.plot(d[xcol], d[ycol])
    plt.title(title)
    plt.xlabel("Month")
    plt.ylabel(y_label)

    ax = plt.gca()
    ax.yaxis.set_major_formatter(FuncFormatter(comma_formatter))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
    plt.xticks(rotation=45, ha="right")

    return _save_current_fig(filename)


def save_category_rev_profit_margin_chart(df, filename, top_n=10):
    """
    Grouped bars (Revenue & Profit) + Profit Margin points on 2nd axis (0–100).
    """
    d = df.copy()

    # Basic cleanup
    d["category"] = d["category"].astype(str)
    d["revenue"] = pd.to_numeric(d["revenue"], errors="coerce")
    d["profit"] = pd.to_numeric(d["profit"], errors="coerce")

    d = d.dropna(subset=["category"])
    d = d.sort_values("revenue", ascending=False).head(top_n)

    # Compute margin if absent/empty
    if "profit_margin" not in d.columns or pd.to_numeric(d["profit_margin"], errors="coerce").isna().all():
        d["profit_margin"] = d["profit"] / d["revenue"]
    else:
        d["profit_margin"] = pd.to_numeric(d["profit_margin"], errors="coerce")

    x = list(range(len(d)))
    bar_width = 0.4

    fig, ax1 = plt.subplots(figsize=(10, 6))

    ax1.bar([i - bar_width / 2 for i in x], d["revenue"], width=bar_width, label="Revenue")
    ax1.bar([i + bar_width / 2 for i in x], d["profit"], width=bar_width, label="Profit")

    ax1.set_title("Revenue & Profit by Category + Profit Margin (Top 10)")
    ax1.set_xlabel("Category")
    ax1.set_ylabel("Revenue / Profit")
    ax1.set_xticks(x)
    ax1.set_xticklabels(d["category"].tolist(), rotation=45, ha="right")
    ax1.yaxis.set_major_formatter(FuncFormatter(comma_formatter))

    ax2 = ax1.twinx()
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("Profit Margin (%)")
    ax2.scatter(
        x,
        (d["profit_margin"] * 100).astype(float),
        s=60,
        label="Profit Margin (%)"
    )
    ax2.set_yticks(range(0, 101, 10))

    # Combined legend
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="best")

    return _save_current_fig(filename)


def save_variance_lines_one_chart(vs_target_df, categories, filename="variance_by_category.png"):
    """
    ONE chart with ONE line per category: monthly variance with points.
    """
    d = vs_target_df.copy()
    d["category"] = d["category"].astype(str)
    d["month_start_date"] = pd.to_datetime(d["month_start_date"], errors="coerce")
    d = d.dropna(subset=["month_start_date", "category"])
    d = d.sort_values("month_start_date")

    plt.figure(figsize=(10, 6))

    for cat in categories:
        sub = d[d["category"] == cat].sort_values("month_start_date")
        if sub.empty:
            continue
        plt.plot(
            sub["month_start_date"],
            pd.to_numeric(sub["variance"], errors="coerce"),
            marker="o",
            markersize=5,
            label=cat
        )

    plt.title("Variance vs Target by Month (Selected Categories)")
    plt.xlabel("Month")
    plt.ylabel("Variance (Actual - Target)")

    ax = plt.gca()
    ax.axhline(0, linewidth=1, alpha=0.6)
    ax.yaxis.set_major_formatter(FuncFormatter(comma_formatter))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%y"))
    plt.xticks(rotation=45, ha="right")
    plt.legend(title="Category")

    return _save_current_fig(filename)


# ============================
# 3) BUILD CHARTS
# ============================
rev_chart = save_line_chart(sales_monthly, "month_start_date", "revenue", "Monthly Revenue", "Revenue", "rev.png")
profit_chart = save_line_chart(sales_monthly, "month_start_date", "profit", "Monthly Profit", "Profit", "profit.png")
cat_chart = save_category_rev_profit_margin_chart(category_perf, "cat_rev_profit_margin.png", top_n=10)

variance_categories = ["Clothing", "Electronics", "Furniture"]
variance_chart = save_variance_lines_one_chart(vs_target, variance_categories, filename="variance_lines.png")


# ============================
# 4) PDF HELPERS
# ============================
PROJECT_ROOT = Path(r"C:\SQL Projects\End_to_End_Pipeline")
OUTPUTS = PROJECT_ROOT / "outputs"
OUTPUTS.mkdir(parents=True, exist_ok=True)

pdf_path = OUTPUTS / "ecommerce_dashboard.pdf"
c = canvas.Canvas(str(pdf_path), pagesize=letter)
width, height = letter


def add_title(text):
    c.setFont("Helvetica-Bold", 16)
    c.drawString(0.75 * inch, height - 0.75 * inch, text)


def add_subtitle(text):
    c.setFont("Helvetica", 10)
    c.drawString(0.75 * inch, height - 1.05 * inch, text)


def add_image(img_path, y_top, img_width=7.0 * inch, img_height=4.5 * inch):
    c.drawImage(
        img_path,
        0.75 * inch,
        y_top - img_height,
        width=img_width,
        height=img_height,
        preserveAspectRatio=True,
        mask="auto",
    )


def add_table(df, title, cols, max_rows=26):
    add_title(title)
    c.setFont("Helvetica", 9)
    c.drawString(0.75 * inch, height - 1.05 * inch, "Sample rows from mart.sales_vs_target")

    # Header
    c.setFont("Helvetica-Bold", 8)
    y = height - 1.3 * inch
    c.drawString(0.75 * inch, y, " | ".join(cols))

    # Rows
    c.setFont("Helvetica", 7.5)
    y -= 0.18 * inch

    sample = df[cols].head(max_rows).copy()

    # formatting
    if "month_start_date" in sample.columns:
        sample["month_start_date"] = pd.to_datetime(sample["month_start_date"], errors="coerce").dt.strftime("%m/%Y")

    for col in ["actual_sales", "target_sales", "variance"]:
        if col in sample.columns:
            sample[col] = pd.to_numeric(sample[col], errors="coerce")

    if "variance_pct" in sample.columns:
        sample["variance_pct"] = pd.to_numeric(sample["variance_pct"], errors="coerce")

    for _, row in sample.iterrows():
        parts = []
        for col in cols:
            val = row[col]
            if col in ["actual_sales", "target_sales", "variance"] and pd.notna(val):
                val = f"{float(val):,.2f}"
            elif col == "variance_pct" and pd.notna(val):
                val = f"{float(val):.2%}"
            elif pd.isna(val):
                val = ""
            parts.append(str(val))

        line = " | ".join(parts)
        c.drawString(0.75 * inch, y, line[:160])
        y -= 0.18 * inch
        if y < 0.8 * inch:
            break


# ============================
# 5) BUILD PDF PAGES
# ============================
# Page 1
add_title("E-Commerce Dashboard (SQL mart → Python PDF)")
add_subtitle("Source: mart.sales_monthly, mart.category_performance, mart.sales_vs_target")
add_image(rev_chart, y_top=height - 1.35 * inch)
c.showPage()

# Page 2
add_title("Monthly Profit")
add_image(profit_chart, y_top=height - 1.0 * inch)
c.showPage()

# Page 3
add_title("Revenue & Profit by Category + Profit Margin (Top 10)")
add_image(cat_chart, y_top=height - 1.0 * inch)
c.showPage()

# Page 5 (last): one chart, 3 variance lines
add_title("Monthly Variance vs Target (Clothing, Electronics, Furniture)")
add_subtitle("Variance = Actual Sales - Target Sales")
add_image(variance_chart, y_top=height - 1.05 * inch)
c.showPage()

c.save()
print(f"Saved PDF: {pdf_path.resolve()}")
