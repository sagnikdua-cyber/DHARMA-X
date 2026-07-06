"""
New Incident Reporting Page for DHARMA-X.

Normal Mode  — Two input pathways:
  1. Upload a structured dataset file (PDF / Excel / CSV) with incident rows.
  2. Fill a live manual-entry table directly in the browser.

Hackathon Mode — Locked; demo data is auto-generated, no manual entry needed.
"""

import io
import streamlit as st
import pandas as pd
from utils.helpers import render_page_header, render_card
from utils.incident_manager import create_incident_record

# ── Constants ────────────────────────────────────────────────────────────────
VALID_CATEGORIES = ["infrastructure", "medical", "fire", "communication",
                    "cyber", "supply_chain", "cloud", "financial"]

REQUIRED_COLUMNS = {
    "title":               "Incident Title",
    "category":            "Category",
    "location":            "Location",
    "severity":            "Severity (1–10)",
    "affected_population": "Affected Population",
    "resources_required":  "Resources Required",
    "description":         "Description / Context",
}

COLUMN_NOTE = (
    "Your file must contain the following columns "
    "(exact names or mapped below after upload):\n\n"
    "| Column | Description |\n"
    "|--------|-------------|\n"
    "| **title** | Short incident name |\n"
    "| **category** | One of: `infrastructure`, `medical`, `fire`, `communication`, `cyber`, `supply_chain` |\n"
    "| **location** | Geographic zone / sector (e.g. Sector 4) |\n"
    "| **severity** | Integer 1–10 (10 = most critical) |\n"
    "| **affected_population** | Estimated civilians / personnel impacted |\n"
    "| **resources_required** | Personnel / unit resources needed |\n"
    "| **description** | Contextual situation notes |\n\n"
    "🤖 **Priority will be predicted automatically** by the AI Triage Engine "
    "after submission — you do not need to supply it."
)

# ── Page header ───────────────────────────────────────────────────────────────
render_page_header(
    title="Incident Data Entry",
    subtitle="Upload a structured dataset or fill the manual entry table to log incidents into the triage queue."
)

# ── Hackathon mode guard ──────────────────────────────────────────────────────
if st.session_state.get("hackathon_mode", False):
    st.markdown(
        """
        <div style="background:linear-gradient(135deg,#B22222 0%,#8B0000 100%);
                    border-radius:12px; padding:30px 28px; margin:20px 0;
                    border: 2px solid #D4AF37; text-align:center;">
            <div style="font-size:3rem; margin-bottom:10px;">🔒</div>
            <h2 style="color:#D4AF37; margin:0 0 10px 0; font-family:'Outfit',sans-serif;">
                HACKATHON MODE IS ACTIVE
            </h2>
            <p style="color:rgba(255,255,255,0.9); font-size:1rem; margin:0 0 8px 0;">
                Manual data entry is <b>disabled</b> in Hackathon Mode.
            </p>
            <p style="color:rgba(255,255,255,0.7); font-size:0.88rem; margin:0;">
                DHARMA-X auto-generates a fresh randomised city-wide emergency scenario
                on every page refresh to showcase the full AI triage pipeline to judges.
            </p>
            <div style="margin-top:18px; padding:10px 16px; background:rgba(212,175,55,0.15);
                        border:1px solid #D4AF37; border-radius:8px; display:inline-block;">
                <span style="color:#D4AF37; font-weight:700; font-size:0.9rem;">
                    👈 Uncheck <b>🚀 HACKATHON MODE</b> in the sidebar to unlock this page
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # One-click switch: pressing this turns hackathon mode OFF immediately
    col_btn = st.columns([1, 2, 1])[1]
    with col_btn:
        if st.button(
            "✅ Switch to Normal Mode",
            key="unlock_normal_mode_btn",
            use_container_width=True,
            type="primary"
        ):
            st.session_state.hackathon_mode = False
            st.session_state.demo_mode = False
            st.session_state.pop("hackathon_demo_incidents", None)
            st.rerun()

    st.stop()

# ── Helper: process a DataFrame of incidents ─────────────────────────────────
def _submit_dataframe(df: pd.DataFrame, source_label: str) -> dict:
    """
    Validates and submits every row in *df* as a new incident record.
    Shows a live progress bar while running.
    Returns a result dict: {success_count, total, errors_summary, source_label}.
    The result is also stored in st.session_state.triage_submission_result
    so the Dashboard can display it after the redirect.
    """
    empty_result = {"success_count": 0, "total": 0, "errors_summary": [], "source_label": source_label}

    if df.empty:
        st.warning("No data rows found to submit.")
        return empty_result

    # Normalise column names to lowercase / stripped
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    # Check required columns
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        st.error(
            f"❌ Missing required columns: **{', '.join(missing)}**. "
            "Please check the column mapping guide above."
        )
        return empty_result

    total = len(df)
    success_count = 0
    errors_summary = []

    progress = st.progress(0, text=f"Running AI triage on 0 / {total} incidents…")

    for idx, row in df.iterrows():
        payload = {
            "title":               str(row.get("title", "")).strip(),
            "category":            str(row.get("category", "infrastructure")).strip().lower(),
            "location":            str(row.get("location", "Unknown")).strip(),
            "severity":            int(float(str(row.get("severity", 5)))),
            "affected_population": int(float(str(row.get("affected_population", 0)))),
            "resources_required":  int(float(str(row.get("resources_required", 0)))),
            "description":         str(row.get("description", "")).strip(),
            "reported_by":         source_label,
        }
        record_id, errs = create_incident_record(payload)
        if errs:
            errors_summary.append(f"Row {idx + 1} ({payload['title'][:30]}): {'; '.join(errs)}")
        else:
            success_count += 1

        progress.progress((idx + 1) / total,
                          text=f"Triaging incident {idx + 1} / {total}…")

    progress.empty()

    result = {
        "success_count":  success_count,
        "total":          total,
        "errors_summary": errors_summary,
        "source_label":   source_label,
    }
    # Store result so Dashboard can pick it up after redirect
    st.session_state.triage_submission_result = result
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 1 — FILE UPLOAD
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown(
    """
    <div style="background:linear-gradient(135deg,#D4AF37 0%,#B8940A 100%);
                border-radius:10px; padding:12px 20px; margin-bottom:20px;">
        <h3 style="color:#fff; margin:0; font-family:'Outfit',sans-serif;">
            📎 Section 1 — Upload Dataset File
        </h3>
        <p style="color:rgba(255,255,255,0.85); margin:4px 0 0 0; font-size:0.9rem;">
            Upload a <b>PDF</b>, <b>Excel (.xlsx/.xls)</b>, or <b>CSV</b> file containing
            your incident dataset.  The AI will predict priority for every row.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

col_upload, col_note = st.columns([3, 2])

with col_note:
    st.markdown("##### 📋 Required Column Reference")
    st.markdown(COLUMN_NOTE)

with col_upload:
    uploaded_file = st.file_uploader(
        "Drop your incident dataset here",
        type=["csv", "xlsx", "xls", "pdf"],
        help="Accepted formats: CSV, Excel (xlsx/xls), PDF with a data table",
        key="incident_file_upload",
        label_visibility="collapsed"
    )

    if uploaded_file is not None:
        file_name  = uploaded_file.name
        file_bytes = uploaded_file.read()
        df_uploaded: pd.DataFrame | None = None

        # ── Parse based on file type ─────────────────────────────────────────
        if file_name.endswith(".csv"):
            try:
                df_uploaded = pd.read_csv(io.BytesIO(file_bytes))
            except Exception as e:
                st.error(f"Could not parse CSV: {e}")

        elif file_name.endswith((".xlsx", ".xls")):
            try:
                df_uploaded = pd.read_excel(io.BytesIO(file_bytes))
            except Exception as e:
                st.error(
                    f"Could not parse Excel file: {e}. "
                    "Make sure **openpyxl** is installed (`pip install openpyxl`)."
                )

        elif file_name.endswith(".pdf"):
            try:
                import pdfplumber
                all_rows = []
                headers  = None
                with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                    for page in pdf.pages:
                        for table in page.extract_tables():
                            if headers is None and table:
                                headers = [str(h).strip() for h in table[0]]
                                for row in table[1:]:
                                    all_rows.append(row)
                            elif table:
                                for row in table[1:]:
                                    all_rows.append(row)
                if headers and all_rows:
                    df_uploaded = pd.DataFrame(all_rows, columns=headers)
                else:
                    st.error(
                        "No table found in the PDF. Please ensure the PDF contains "
                        "a properly formatted table, or use CSV/Excel instead."
                    )
            except ImportError:
                st.error(
                    "PDF parsing requires **pdfplumber**. "
                    "Run: `pip install pdfplumber` and restart the app."
                )
            except Exception as e:
                st.error(f"Could not parse PDF: {e}")

        # ── Show preview & column mapper if we have data ─────────────────────
        if df_uploaded is not None and not df_uploaded.empty:
            st.success(f"✅ Loaded **{len(df_uploaded)} rows** from `{file_name}`")

            # Column name normaliser
            df_uploaded.columns = [c.strip().lower().replace(" ", "_")
                                    for c in df_uploaded.columns]

            detected_cols   = list(df_uploaded.columns)
            missing_cols    = [c for c in REQUIRED_COLUMNS if c not in detected_cols]
            auto_mapped     = {c: c for c in REQUIRED_COLUMNS if c in detected_cols}

            if missing_cols:
                st.markdown("##### 🔗 Column Mapping")
                st.info(
                    "Some required columns were not automatically detected. "
                    "Map your file's columns to the expected names below."
                )
                mapping_updates = {}
                map_cols = st.columns(min(3, len(missing_cols)))
                for i, req_col in enumerate(missing_cols):
                    with map_cols[i % 3]:
                        chosen = st.selectbox(
                            f"Map → **{REQUIRED_COLUMNS[req_col]}**",
                            options=["(skip)"] + detected_cols,
                            key=f"colmap_{req_col}"
                        )
                        if chosen != "(skip)":
                            mapping_updates[chosen] = req_col

                if mapping_updates:
                    df_uploaded = df_uploaded.rename(columns=mapping_updates)

            # Preview table
            st.markdown("##### 👁️ Data Preview (first 10 rows)")
            st.dataframe(df_uploaded.head(10), use_container_width=True, hide_index=True)

            # Submit button
            if st.button(
                "🚀 Submit Entire Dataset to Triage Queue",
                key="upload_submit_btn",
                use_container_width=True,
                type="primary"
            ):
                with st.spinner("Running AI triage on all uploaded incidents…"):
                    result = _submit_dataframe(df_uploaded.copy(), source_label=f"File Upload: {file_name}")

                if result["success_count"] > 0:
                    # Redirect to Dashboard to see the triage report
                    st.switch_page("pages/Dashboard.py")
                elif result["errors_summary"]:
                    for e in result["errors_summary"]:
                        st.error(e)


st.markdown("<br>", unsafe_allow_html=True)
st.markdown("<hr style='margin:10px 0;'>", unsafe_allow_html=True)
st.markdown("<br>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 2 — MANUAL DATA ENTRY TABLE
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown(
    """
    <div style="background:linear-gradient(135deg,#1F1E1A 0%,#3A3830 100%);
                border-radius:10px; padding:12px 20px; margin-bottom:20px;">
        <h3 style="color:#D4AF37; margin:0; font-family:'Outfit',sans-serif;">
            ✏️ Section 2 — Manual Incident Entry Table
        </h3>
        <p style="color:rgba(255,255,255,0.7); margin:4px 0 0 0; font-size:0.9rem;">
            Type incident data directly into the table below.  Add as many rows as needed,
            then click <b>Submit Table</b> to queue all of them for AI triage.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Column guidance note ──────────────────────────────────────────────────────
with st.expander("📋 Column Guide — what to fill in each column", expanded=False):
    st.markdown(COLUMN_NOTE)

# ── Build the editable data table ────────────────────────────────────────────
# IMPORTANT: manual_entry_df is the STABLE BASE — only changed by Add Row / Clear.
# The data_editor widget tracks its own edits internally via a versioned key.
# We never save edited_df back to manual_entry_df on normal reruns — that was
# causing the double-apply bug where data appeared to get deleted.

_BLANK_DF = lambda n=3: pd.DataFrame({
    "title":               [""] * n,
    "category":            ["infrastructure"] * n,
    "location":            [""] * n,
    "severity":            [5] * n,
    "affected_population": [0] * n,
    "resources_required":  [0] * n,
    "description":         [""] * n,
})

if "manual_entry_df" not in st.session_state:
    st.session_state.manual_entry_df = _BLANK_DF()
if "manual_entry_key_ver" not in st.session_state:
    st.session_state.manual_entry_key_ver = 0

# Helper: build the current versioned widget key
def _editor_key() -> str:
    return f"manual_entry_editor_v{st.session_state.manual_entry_key_ver}"

# Helper: extract current table state (base + edits tracked by widget key)
def _get_current_edited_df() -> pd.DataFrame:
    """Applies the widget's tracked edits to the base DF and returns the result."""
    key = _editor_key()
    widget_state = st.session_state.get(key, {})
    df = st.session_state.manual_entry_df.copy()
    # Apply edited_rows (dict of {row_index_str: {col: value}})
    for row_idx_str, changes in widget_state.get("edited_rows", {}).items():
        row_idx = int(row_idx_str)
        if row_idx < len(df):
            for col, val in changes.items():
                if col in df.columns:
                    df.at[row_idx, col] = val
    # Apply added_rows (list of {col: value} dicts)
    for added in widget_state.get("added_rows", []):
        new_row = {c: added.get(c, _BLANK_DF(1)[c].iloc[0]) for c in df.columns}
        df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    # Apply deleted_rows (list of row indices)
    deleted = widget_state.get("deleted_rows", [])
    if deleted:
        df = df.drop(index=deleted).reset_index(drop=True)
    return df

# ── Row control strip ─────────────────────────────────────────────────────────
ctrl_col1, ctrl_col2, ctrl_col3 = st.columns([2, 2, 6])

with ctrl_col1:
    if st.button("➕ Add Row", key="add_row_btn", use_container_width=True):
        # Capture ALL current edits first, then add the new row
        current = _get_current_edited_df()
        new_row = _BLANK_DF(1)
        st.session_state.manual_entry_df = pd.concat(
            [current, new_row], ignore_index=True
        )
        # Bump key so the widget resets its tracked edits against the new base
        st.session_state.manual_entry_key_ver += 1
        st.rerun()

with ctrl_col2:
    if st.button("🗑️ Clear Table", key="clear_table_btn", use_container_width=True):
        st.session_state.manual_entry_df = _BLANK_DF()
        st.session_state.manual_entry_key_ver += 1
        st.rerun()

# ── Interactive editable table ────────────────────────────────────────────────
# Pass the stable BASE (not edited_df) — the widget tracks its own edits via key.
edited_df = st.data_editor(
    st.session_state.manual_entry_df,
    use_container_width=True,
    num_rows="dynamic",
    hide_index=True,
    key=_editor_key(),           # versioned key — only resets on structural changes
    column_config={
        "title": st.column_config.TextColumn(
            "Incident Title ✱",
            help="A concise name for the incident (required)",
            max_chars=120,
            width="large",
        ),
        "category": st.column_config.SelectboxColumn(
            "Category ✱",
            options=VALID_CATEGORIES,
            help="Operational category of the incident",
            width="medium",
        ),
        "location": st.column_config.TextColumn(
            "Location ✱",
            help="Geographic zone or sector (e.g. Sector 4, Building B)",
            width="medium",
        ),
        "severity": st.column_config.NumberColumn(
            "Severity (1–10) ✱",
            min_value=1,
            max_value=10,
            step=1,
            help="1 = minimal, 10 = catastrophic",
            width="small",
        ),
        "affected_population": st.column_config.NumberColumn(
            "Affected Population ✱",
            min_value=0,
            step=100,
            help="Estimated number of civilians / personnel impacted",
            width="medium",
        ),
        "resources_required": st.column_config.NumberColumn(
            "Resources Required ✱",
            min_value=0,
            step=10,
            help="Number of personnel / unit resources needed",
            width="medium",
        ),
        "description": st.column_config.TextColumn(
            "Description / Context",
            help="Situation notes, systems damaged, perimeter status, etc.",
            width="large",
        ),
    }
)
# NOTE: We do NOT save edited_df back to manual_entry_df here.
# That was the source of the double-apply data-loss bug.

# ── Live preview of priority prediction hint ─────────────────────────────────
st.markdown(
    "<p style='font-size:0.82rem; color:#757268; margin-top:4px;'>"
    "✱ Required fields. "
    "🤖 <b>Priority Score & Rank</b> are predicted automatically by the AI Triage Engine upon submission — "
    "you do not need to fill them."
    "</p>",
    unsafe_allow_html=True
)

st.markdown("<br>", unsafe_allow_html=True)

# ── Submit button ─────────────────────────────────────────────────────────────
if st.button(
    "🚀 Submit Table to AI Triage Queue",
    key="manual_submit_btn",
    use_container_width=True,
    type="primary"
):
    # edited_df already reflects base + all tracked widget edits
    clean_df = edited_df[edited_df["title"].astype(str).str.strip() != ""].copy()

    if clean_df.empty:
        st.warning("⚠️ Please fill in at least one incident row (Title is required).")
    else:
        with st.spinner(f"Running AI triage on {len(clean_df)} incident(s)…"):
            result = _submit_dataframe(clean_df, source_label="Manual Table Entry")

        if result["success_count"] > 0:
            # Reset table, then redirect to Dashboard to see the triage report
            st.session_state.manual_entry_df = _BLANK_DF()
            st.session_state.manual_entry_key_ver += 1
            st.switch_page("pages/Dashboard.py")
        elif result["errors_summary"]:
            with st.expander(f"⚠️ {len(result['errors_summary'])} submission error(s) — click to view"):
                for e in result["errors_summary"]:
                    st.markdown(f"- {e}")
