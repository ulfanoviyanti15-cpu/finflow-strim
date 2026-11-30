import io
import json
import os
import re

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from google import genai

try:
    from fpdf import FPDF
    FPDF_AVAILABLE = True
except ImportError:
    FPDF_AVAILABLE = False

# =====================================================
# 1. PAGE CONFIGURATION & PINK THEME STYLING
# =====================================================

st.set_page_config(
    page_title="FinFlow Pink — Budget vs. Actuals AI",
    page_icon="🌸",
    layout="wide",
)

st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(135deg, #fff5fa 0%, #fff0f6 55%, #fff8fb 100%);
            color: #3b2330;
        }
        div[data-testid="stMetric"] {
            background-color: #ffffff;
            border: 1px solid #ffd1e3;
            border-radius: 18px;
            padding: 14px 18px;
            box-shadow: 0 6px 20px rgba(190, 24, 93, 0.06);
        }
        div[data-testid="stMetricValue"] {
            color: #be185d;
        }
        .stButton > button[kind="primary"] {
            background-color: #db2777;
            border: 1px solid #be185d;
            color: #ffffff;
            border-radius: 12px;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: #be185d;
            border-color: #9d174d;
        }
        .finflow-note {
            background: #ffffff;
            border: 1px solid #ffd1e3;
            border-left: 5px solid #db2777;
            border-radius: 14px;
            padding: 12px 16px;
            margin-bottom: 12px;
            font-size: 0.92rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# =====================================================
# 2. LOAD GEMINI API KEY
# =====================================================

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

try:
    if "GEMINI_API_KEY" in st.secrets:
        GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
except Exception:
    pass

if not GEMINI_API_KEY:
    st.error(
        "🚨 Gemini API Key is missing! "
        "Set GEMINI_API_KEY in Streamlit Secrets or .env file."
    )
    st.stop()

# =====================================================
# 3. INITIALIZE GEMINI CLIENT
# =====================================================

client = genai.Client(api_key=GEMINI_API_KEY)
MODEL_NAME = "gemini-2.5-flash"

# =====================================================
# 4. SAMPLE DATA & HELPER FUNCTIONS
# =====================================================

SAMPLE_DATA = {
    "apbd": pd.DataFrame(
        [
            {"Periode": "2024", "Akun": "Pendapatan Asli Daerah (PAD)", "Anggaran": 1_200_000_000, "Realisasi": 1_140_000_000},
            {"Periode": "2024", "Akun": "Transfer ke Daerah (TKDD)", "Anggaran": 2_500_000_000, "Realisasi": 2_450_000_000},
            {"Periode": "2024", "Akun": "Belanja Operasi", "Anggaran": 2_100_000_000, "Realisasi": 1_980_000_000},
            {"Periode": "2024", "Akun": "Belanja Modal", "Anggaran": 1_300_000_000, "Realisasi": 1_120_000_000},
            {"Periode": "2025", "Akun": "Pendapatan Asli Daerah (PAD)", "Anggaran": 1_350_000_000, "Realisasi": 1_310_000_000},
            {"Periode": "2025", "Akun": "Transfer ke Daerah (TKDD)", "Anggaran": 2_600_000_000, "Realisasi": 2_580_000_000},
            {"Periode": "2025", "Akun": "Belanja Operasi", "Anggaran": 2_200_000_000, "Realisasi": 2_110_000_000},
            {"Periode": "2025", "Akun": "Belanja Modal", "Anggaran": 1_500_000_000, "Realisasi": 1_395_000_000},
        ]
    ),
    "corporate": pd.DataFrame(
        [
            {"Periode": "2024", "Akun": "Pendapatan Usaha", "Kategori": "Pendapatan", "Jumlah": 4_800_000_000},
            {"Periode": "2024", "Akun": "Beban Pokok & Operasional", "Kategori": "Beban", "Jumlah": 3_250_000_000},
            {"Periode": "2024", "Akun": "Kas & Setara Kas", "Kategori": "Aset", "Jumlah": 950_000_000},
            {"Periode": "2024", "Akun": "Liabilitas Jangka Pendek", "Kategori": "Utang", "Jumlah": 720_000_000},
            {"Periode": "2025", "Akun": "Pendapatan Usaha", "Kategori": "Pendapatan", "Jumlah": 5_400_000_000},
            {"Periode": "2025", "Akun": "Beban Pokok & Operasional", "Kategori": "Beban", "Jumlah": 3_580_000_000},
            {"Periode": "2025", "Akun": "Kas & Setara Kas", "Kategori": "Aset", "Jumlah": 1_210_000_000},
            {"Periode": "2025", "Akun": "Liabilitas Jangka Pendek", "Kategori": "Utang", "Jumlah": 640_000_000},
        ]
    ),
    "umkm": pd.DataFrame(
        [
            {"Tanggal": "2025-01-15", "Jenis": "Penjualan", "Keterangan": "Penjualan Produk Utama", "Jumlah": 42_000_000},
            {"Tanggal": "2025-01-20", "Jenis": "HPP", "Keterangan": "Bahan Baku & Kemasan", "Jumlah": 19_500_000},
            {"Tanggal": "2025-01-25", "Jenis": "Biaya", "Keterangan": "Operasional & Pemasaran", "Jumlah": 8_500_000},
            {"Tanggal": "2025-02-15", "Jenis": "Penjualan", "Keterangan": "Penjualan Produk Utama", "Jumlah": 49_500_000},
            {"Tanggal": "2025-02-20", "Jenis": "HPP", "Keterangan": "Bahan Baku & Kemasan", "Jumlah": 22_000_000},
            {"Tanggal": "2025-02-25", "Jenis": "Biaya", "Keterangan": "Operasional & Pemasaran", "Jumlah": 9_200_000},
        ]
    ),
}

MODE_LABELS = {
    "apbd": "APBD / Pemerintah Daerah",
    "corporate": "Perusahaan",
    "umkm": "UMKM",
}


def norm_key(name: str) -> str:
    return re.sub(r"[\s_-]+", "", str(name).strip().lower())


def find_col(df: pd.DataFrame, aliases: list[str]) -> str | None:
    col_map = {norm_key(c): c for c in df.columns}
    for alias in aliases:
        match = col_map.get(norm_key(alias))
        if match is not None:
            return match
    return None


def extract_year(filename: str) -> str:
    match = re.search(r"20\d{2}", str(filename or ""))
    return match.group(0) if match else "Periode tidak dicantumkan"


def classify_apbd(account: str) -> str:
    key = norm_key(account)
    if "pendapatan" in key or key in ("pad", "tkdd") or "transfer" in key:
        return "Pendapatan"
    if "belanja" in key:
        return "Belanja"
    if "pembiayaan" in key:
        return "Pembiayaan"
    return "Lainnya"


def read_uploaded_file(uploaded_file) -> pd.DataFrame:
    name = uploaded_file.name.lower()
    raw_bytes = uploaded_file.getvalue()

    if name.endswith(".xlsx"):
        return pd.read_excel(io.BytesIO(raw_bytes))

    if name.endswith(".csv"):
        for sep in (",", ";", "\t"):
            try:
                text = raw_bytes.decode("utf-8-sig")
                df_try = pd.read_csv(io.StringIO(text), sep=sep)
                if len(df_try.columns) > 1 or sep == "\t":
                    return df_try
            except Exception:
                continue
        return pd.read_csv(io.BytesIO(raw_bytes))

    if name.endswith(".json"):
        parsed = json.loads(raw_bytes.decode("utf-8-sig"))
        rows = parsed if isinstance(parsed, list) else parsed.get("data", [])
        if not isinstance(rows, list) or not rows:
            raise ValueError("JSON harus berupa array objek atau objek dengan kunci 'data' berisi list.")
        return pd.DataFrame(rows)

    raise ValueError("Format file tidak didukung. Gunakan .xlsx, .csv, atau .json.")


def normalize_dataframe(raw_df: pd.DataFrame, mode: str, source_name: str) -> pd.DataFrame:
    df = raw_df.copy()
    fallback_period = extract_year(source_name)

    col_budget = find_col(df, ["Budget", "Anggaran"])
    col_actual = find_col(df, ["Actual", "Realisasi"])
    col_category = find_col(df, ["Category", "Kategori", "Jenis"])
    col_account = find_col(df, ["Account", "Akun", "Nama Akun", "Keterangan"])
    col_period = find_col(df, ["Period", "Periode", "Tahun", "Tanggal", "Date"])
    col_amount = find_col(df, ["Amount", "Jumlah", "Nilai"])

    if col_account is None and col_category is None:
        raise ValueError("File harus memiliki kolom 'Category' / 'Akun' (atau 'Keterangan' / 'Jenis').")

    if mode == "apbd" or (col_budget is not None and col_actual is not None):
        if col_budget is None or col_actual is None:
            raise ValueError("Mode APBD membutuhkan kolom 'Budget'/'Anggaran' dan 'Actual'/'Realisasi'.")

        acc_series = df[col_account] if col_account else df[col_category]
        per_series = df[col_period].astype(str).str.strip() if col_period else pd.Series([fallback_period] * len(df))
        budget_series = pd.to_numeric(df[col_budget], errors="coerce")
        actual_series = pd.to_numeric(df[col_actual], errors="coerce")

        if budget_series.isna().any() or actual_series.isna().any():
            raise ValueError("Kolom Anggaran/Budget dan Realisasi/Actual mengandung nilai numerik tidak valid.")

        cat_series = (
            df[col_category].astype(str).str.strip()
            if col_category
            else acc_series.astype(str).apply(classify_apbd)
        )

        out = pd.DataFrame(
            {
                "Period": per_series.replace("", fallback_period),
                "Account": acc_series.astype(str).str.strip(),
                "Category": cat_series.replace("", "Lainnya"),
                "Budget": budget_series,
                "Actual": actual_series,
                "Source": source_name,
            }
        )
        out = out[out["Account"] != ""].drop_duplicates(
            subset=["Period", "Account", "Category", "Budget", "Actual"]
        )
        out["Variance"] = out["Actual"] - out["Budget"]
        out["Variance %"] = (out["Variance"] / out["Budget"].replace(0, float("nan"))) * 100
        out["Amount"] = out["Actual"]
        return out.reset_index(drop=True)

    if col_amount is None:
        raise ValueError("File membutuhkan kolom 'Amount'/'Jumlah'/'Nilai' atau pasangan 'Budget'/'Actual'.")

    amount_series = pd.to_numeric(df[col_amount], errors="coerce")
    if amount_series.isna().any():
        raise ValueError("Kolom Jumlah/Amount mengandung nilai numerik tidak valid.")

    if col_period:
        raw_per = df[col_period].astype(str).str.strip()
        if mode == "umkm":
            per_series = raw_per.apply(lambda v: v[:7] if len(v) >= 7 and "-" in v else (v or fallback_period))
        else:
            per_series = raw_per.replace("", fallback_period)
    else:
        per_series = pd.Series([fallback_period] * len(df))

    cat_series = (
        df[col_category].astype(str).str.strip()
        if col_category
        else pd.Series(["Umum"] * len(df))
    )
    acc_series = (
        df[col_account].astype(str).str.strip()
        if col_account
        else cat_series
    )

    out = pd.DataFrame(
        {
            "Period": per_series,
            "Account": acc_series.where(acc_series != "", cat_series),
            "Category": cat_series.replace("", "Umum"),
            "Amount": amount_series,
            "Source": source_name,
        }
    )
    out = out[out["Account"] != ""].reset_index(drop=True)
    return out


def to_excel_bytes(df: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="FinFlow_Analysis")
    return buffer.getvalue()


def _ascii_safe(text: str) -> str:
    return str(text or "").encode("latin-1", errors="replace").decode("latin-1")


def to_pdf_bytes(
    mode_label: str,
    period_label: str,
    kpi_lines: list[tuple[str, str]],
    df: pd.DataFrame,
    ai_text: str = "",
) -> bytes:
    if not FPDF_AVAILABLE:
        lines = [
            f"FinFlow Pink - {mode_label}",
            f"Periode: {period_label}",
            "--- KPI ---",
            *[f"{k}: {v}" for k, v in kpi_lines],
            "--- DATA ---",
            df.head(40).to_string(index=False),
        ]
        if ai_text:
            lines.extend(["--- AI ANALYSIS ---", ai_text])
        return "\n".join(lines).encode("utf-8")

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 15)
    pdf.set_text_color(190, 24, 93)
    pdf.cell(0, 9, _ascii_safe(f"FinFlow Pink - {mode_label}"), ln=True)

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(60, 40, 50)
    pdf.cell(0, 6, _ascii_safe(f"Periode Utama: {period_label}"), ln=True)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Ringkasan KPI & Rasio", ln=True)
    pdf.set_font("Helvetica", "", 10)
    for label, val in kpi_lines:
        pdf.cell(0, 6, _ascii_safe(f"- {label}: {val}"), ln=True)
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Cuplikan Tabel Data (Maks. 30 Baris)", ln=True)
    pdf.set_font("Courier", "", 8)
    table_preview = df.head(30).to_string(index=False)
    for line in table_preview.splitlines():
        pdf.multi_cell(0, 4.5, _ascii_safe(line[:115]))

    if ai_text:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(190, 24, 93)
        pdf.cell(0, 7, "Analisis AI Gemini", ln=True)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(40, 30, 35)
        for paragraph in ai_text.splitlines():
            if paragraph.strip():
                pdf.multi_cell(0, 5, _ascii_safe(paragraph))

    out = pdf.output(dest="S")
    return bytes(out) if isinstance(out, (bytes, bytearray)) else out.encode("latin-1")


# =====================================================
# 5. STREAMLIT APP UI & MODE SELECTION
# =====================================================

st.title("🌸 FinFlow Pink — Budget vs. Actuals AI")
st.subheader("Analisis APBD, Perusahaan, & UMKM — Variance Analysis & Financial Commentary")

st.write(
    "Unggah satu atau banyak file (.xlsx, .csv, .json) atau muat data contoh per mode, "
    "lalu dapatkan rasio keuangan, perbandingan antarperiode, ekspor Excel/PDF, dan insight AI Gemini."
)

if "finflow_mode" not in st.session_state:
    st.session_state.finflow_mode = "apbd"
if "finflow_df" not in st.session_state:
    st.session_state.finflow_df = None
if "finflow_sources" not in st.session_state:
    st.session_state.finflow_sources = []
if "finflow_ai_report" not in st.session_state:
    st.session_state.finflow_ai_report = ""

mode_col1, mode_col2, mode_col3 = st.columns(3)
for col, m_key in zip([mode_col1, mode_col2, mode_col3], ["apbd", "corporate", "umkm"]):
    is_active = st.session_state.finflow_mode == m_key
    if col.button(
        f"{'✅ ' if is_active else ''}{MODE_LABELS[m_key]}",
        key=f"btn_mode_{m_key}",
        type="primary" if is_active else "secondary",
        use_container_width=True,
    ):
        st.session_state.finflow_mode = m_key
        st.session_state.finflow_df = None
        st.session_state.finflow_sources = []
        st.session_state.finflow_ai_report = ""
        st.rerun()

current_mode = st.session_state.finflow_mode

# =====================================================
# 6. MULTI-FILE UPLOADER & SAMPLE LOADER
# =====================================================

up_col, ex_col = st.columns([3, 1])

with up_col:
    uploaded_files = st.file_uploader(
        "📂 Upload your datasets (Excel .xlsx, CSV .csv, or JSON .json — multiple files supported)",
        type=["xlsx", "csv", "json"],
        accept_multiple_files=True,
    )

with ex_col:
    st.write("")
    st.write("")
    if st.button(f"✨ Muat Contoh {MODE_LABELS[current_mode]}", use_container_width=True):
        sample_name = f"contoh-{current_mode}.xlsx"
        st.session_state.finflow_df = normalize_dataframe(
            SAMPLE_DATA[current_mode], current_mode, sample_name
        )
        st.session_state.finflow_sources = [sample_name]
        st.session_state.finflow_ai_report = ""

if uploaded_files:
    normalized_frames = []
    loaded_names = []
    errors = []

    for f in uploaded_files:
        try:
            raw_df = read_uploaded_file(f)
            norm_df = normalize_dataframe(raw_df, current_mode, f.name)
            normalized_frames.append(norm_df)
            loaded_names.append(f.name)
        except Exception as e:
            errors.append(f"{f.name}: {str(e)}")

    for err in errors:
        st.warning(f"⚠️ {err}")

    if normalized_frames:
        st.session_state.finflow_df = pd.concat(normalized_frames, ignore_index=True)
        st.session_state.finflow_sources = loaded_names
        st.session_state.finflow_ai_report = ""
    elif errors:
        st.error("Tidak ada file valid yang berhasil diproses.")
        st.stop()

df = st.session_state.finflow_df

if df is not None and not df.empty:
    sources_str = ", ".join(st.session_state.finflow_sources) if st.session_state.finflow_sources else "-"
    st.markdown(
        f'<div class="finflow-note"><strong>Mode aktif:</strong> {MODE_LABELS[current_mode]} '
        f'&nbsp;|&nbsp; <strong>File ({len(st.session_state.finflow_sources)}):</strong> {sources_str} '
        f'&nbsp;|&nbsp; <strong>Catatan:</strong> Periode berbeda ditampilkan terpisah pada KPI utama.</div>',
        unsafe_allow_html=True,
    )

    # =================================================
    # 7. SCOPE & PERIOD FILTERING
    # =================================================

    periods_sorted = sorted(df["Period"].astype(str).unique().tolist())
    selected_period = st.selectbox(
        "🗓️ Pilih Periode (KPI & Analisis Utama)",
        options=periods_sorted,
        index=len(periods_sorted) - 1,
    )

    scope_col1, scope_col2 = st.columns([1, 2])
    with scope_col1:
        scope_mode = st.selectbox(
            "🎯 Cakupan Akun",
            options=["Seluruh akun", "Satu akun", "Bandingkan akun terpilih"],
        )

    all_accounts = sorted(df["Account"].astype(str).unique().tolist())
    scoped_df = df.copy()

    with scope_col2:
        if scope_mode == "Satu akun" and all_accounts:
            chosen_one = st.selectbox("Pilih satu akun", options=all_accounts)
            scoped_df = df[df["Account"] == chosen_one]
        elif scope_mode == "Bandingkan akun terpilih" and all_accounts:
            chosen_multi = st.multiselect(
                "Pilih akun untuk dibandingkan",
                options=all_accounts,
                default=all_accounts[: min(3, len(all_accounts))],
            )
            if chosen_multi:
                scoped_df = df[df["Account"].isin(chosen_multi)]

    period_df = scoped_df[scoped_df["Period"].astype(str) == selected_period]

    # =================================================
    # 8. KEY PERFORMANCE INDICATORS & RATIOS (PER PERIOD)
    # =================================================

    st.subheader(f"📌 Ringkasan Angka & Rasio — Periode {selected_period}")

    if "Budget" in period_df.columns and "Actual" in period_df.columns:
        total_budget = float(period_df["Budget"].sum())
        total_actual = float(period_df["Actual"].sum())
        total_variance = total_actual - total_budget
        absorption_ratio = (total_actual / total_budget * 100) if total_budget != 0 else 0.0

        kpi_lines = [
            ("Total Budget / Anggaran", f"{total_budget:,.2f}"),
            ("Total Actual / Realisasi", f"{total_actual:,.2f}"),
            ("Total Variance / Selisih", f"{total_variance:,.2f}"),
            ("Rasio Serapan Anggaran", f"{absorption_ratio:.2f}%"),
        ]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric(kpi_lines[0][0], kpi_lines[0][1])
        c2.metric(kpi_lines[1][0], kpi_lines[1][1])
        c3.metric(kpi_lines[2][0], kpi_lines[2][1])
        c4.metric(kpi_lines[3][0], kpi_lines[3][1])
    else:
        rev_mask = period_df["Category"].str.lower().str.contains("pendapatan|penjualan|revenue|sales")
        exp_mask = period_df["Category"].str.lower().str.contains("beban|biaya|hpp|expense")
        inc_or_asset_mask = period_df["Category"].str.lower().str.contains("pendapatan|penjualan|aset|kas|revenue|sales|asset")
        exp_or_debt_mask = period_df["Category"].str.lower().str.contains("beban|biaya|hpp|utang|expense|debt|liabilitas")

        total_rev = float(period_df.loc[rev_mask, "Amount"].sum())
        total_exp = float(period_df.loc[exp_mask, "Amount"].sum())
        total_budget = float(period_df.loc[inc_or_asset_mask, "Amount"].sum())
        total_actual = float(period_df.loc[exp_or_debt_mask, "Amount"].sum())
        total_variance = total_budget - total_actual

        if current_mode == "umkm":
            net_profit = total_rev - total_exp
            margin_pct = (net_profit / total_rev * 100) if total_rev != 0 else 0.0
            kpi_lines = [
                ("Total Penjualan", f"{total_rev:,.2f}"),
                ("Total HPP & Biaya", f"{total_exp:,.2f}"),
                ("Laba / Selisih Indikatif", f"{net_profit:,.2f}"),
                ("Margin Laba Indikatif", f"{margin_pct:.2f}%"),
            ]
        else:
            ratio_pct = (total_budget / total_actual * 100) if total_actual != 0 else 0.0
            kpi_lines = [
                ("Pendapatan / Aset", f"{total_budget:,.2f}"),
                ("Beban / Utang", f"{total_actual:,.2f}"),
                ("Selisih Indikatif", f"{total_variance:,.2f}"),
                ("Rasio Pendapatan/Aset thd Beban/Utang", f"{ratio_pct:.2f}%"),
            ]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric(kpi_lines[0][0], kpi_lines[0][1])
        c2.metric(kpi_lines[1][0], kpi_lines[1][1])
        c3.metric(kpi_lines[2][0], kpi_lines[2][1])
        c4.metric(kpi_lines[3][0], kpi_lines[3][1])

    # =================================================
    # 9. DATA PREVIEW, PERIOD COMPARISON & EXPORTS
    # =================================================

    st.subheader("📊 Data Preview & Analisis Varians")
    st.dataframe(scoped_df, use_container_width=True)

    exp_c1, exp_c2, _ = st.columns([1, 1, 2])
    with exp_c1:
        st.download_button(
            label="📥 Unduh Excel (.xlsx)",
            data=to_excel_bytes(scoped_df),
            file_name=f"finflow-{current_mode}-{selected_period}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    with exp_c2:
        pdf_bytes = to_pdf_bytes(
            mode_label=MODE_LABELS[current_mode],
            period_label=selected_period,
            kpi_lines=kpi_lines,
            df=scoped_df,
            ai_text=st.session_state.finflow_ai_report,
        )
        pdf_ext = "pdf" if FPDF_AVAILABLE else "txt"
        pdf_mime = "application/pdf" if FPDF_AVAILABLE else "text/plain"
        st.download_button(
            label=f"📄 Unduh Laporan (.{pdf_ext})",
            data=pdf_bytes,
            file_name=f"finflow-{current_mode}-{selected_period}.{pdf_ext}",
            mime=pdf_mime,
            use_container_width=True,
        )

    if len(periods_sorted) > 1:
        st.subheader("📑 Perbandingan Akun Antarperiode")
        metric_col = "Actual" if "Actual" in scoped_df.columns else "Amount"
        pivot_df = scoped_df.pivot_table(
            index=["Account", "Category"],
            columns="Period",
            values=metric_col,
            aggfunc="sum",
            fill_value=0,
        ).reset_index()
        st.dataframe(pivot_df, use_container_width=True)

    # =================================================
    # 10. VISUALIZATION
    # =================================================

    st.subheader("📈 Visualisasi Data")

    if "Variance" in period_df.columns:
        fig_bar = px.bar(
            period_df,
            x="Account",
            y="Variance",
            color="Variance",
            title=f"Variance by Account ({selected_period})",
            text_auto=".2s",
            color_continuous_scale=["#f43f5e", "#fbcfe8", "#db2777"],
        )
        st.plotly_chart(fig_bar, use_container_width=True)

        fig_line = px.line(
            period_df,
            x="Account",
            y=["Budget", "Actual"],
            markers=True,
            title=f"Budget vs. Actual Performance ({selected_period})",
            color_discrete_sequence=["#f472b6", "#be185d"],
        )
        st.plotly_chart(fig_line, use_container_width=True)
    else:
        fig_bar = px.bar(
            period_df,
            x="Account",
            y="Amount",
            color="Category",
            title=f"Nilai per Akun ({selected_period})",
            text_auto=".2s",
        )
        st.plotly_chart(fig_bar, use_container_width=True)

        trend_df = scoped_df.groupby(["Period", "Account"], as_index=False)["Amount"].sum()
        fig_line = px.line(
            trend_df,
            x="Period",
            y="Amount",
            color="Account",
            markers=True,
            title="Tren Akun Antarperiode",
        )
        st.plotly_chart(fig_line, use_container_width=True)

    # =================================================
    # 11. AI-POWERED FINANCIAL ANALYSIS
    # =================================================

    st.subheader("🤖 AI-Powered Variance Analysis")

    if st.button("Generate AI Financial Analysis", type="primary"):
        with st.spinner("Gemini is analyzing your financial data..."):
            financial_summary = scoped_df.to_string(index=False)
            kpi_text = "\n".join([f"- {k}: {v}" for k, v in kpi_lines])

            prompt = f"""
            You are an expert financial analyst specializing in budget,
            public finance (APBD), corporate, and small business (UMKM) analysis.

            Analysis Mode: {MODE_LABELS[current_mode]}
            Selected Period for KPIs: {selected_period}

            Analyze the following financial data:

            {financial_summary}

            KPIs & Ratios ({selected_period}):
            {kpi_text}

            Provide your analysis in the following structure:

1. Executive Summary
2. Significant Budget Variances
3. Categories with Overspending
4. Categories with Underspending
5. Possible Causes of Variances
6. Financial Risks
7. Recommendations

            Distinguish between observed data and possible causes.
            Do not invent explanations that cannot be established
            from the supplied data.
            """

            try:
                response = client.models.generate_content(
                    model=MODEL_NAME,
                    contents=prompt,
                )
                st.session_state.finflow_ai_report = response.text or ""
                st.markdown(st.session_state.finflow_ai_report)
            except Exception as e:
                st.error(f"Gemini API Error: {str(e)}")
    elif st.session_state.finflow_ai_report:
        st.markdown(st.session_state.finflow_ai_report)

    # =================================================
    # 12. AI CHAT
    # =================================================

    st.subheader("🗣️ Chat with AI About Variance Analysis")

    user_query = st.text_input("🔍 Ask the AI about your variance data:")

    if st.button("Ask Gemini") and user_query:
        with st.spinner("Gemini is preparing your answer..."):
            prompt = f"""
            You are an AI financial analyst for {MODE_LABELS[current_mode]}.

            Analyze the following financial data:

            {scoped_df.to_string(index=False)}

            User question:
            {user_query}

            Answer based on the provided financial data.
            Explain calculations where relevant.
            Do not invent missing information.
            """

            try:
                chat_response = client.models.generate_content(
                    model=MODEL_NAME,
                    contents=prompt,
                )
                st.markdown(chat_response.text)
            except Exception as e:
                st.error(f"Gemini API Error: {str(e)}")
