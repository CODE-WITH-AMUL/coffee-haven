"""Page 5: Data Quality, Validation, and Processing Transparency."""

from __future__ import annotations

import streamlit as st

from src.config import PALETTE
from src.utils.helpers import format_integer
from src.utils.ui import (
    load_cached_warehouse,
    render_insight_box,
    render_kpi_card,
    render_page_header,
    render_sidebar_branding_and_filters,
)


def _get_context():
    if "warehouse" not in st.session_state:
        wh = load_cached_warehouse(None)
        filtered, meta = render_sidebar_branding_and_filters(wh)
        st.session_state["warehouse"] = wh
        st.session_state["filtered_sales"] = filtered
        st.session_state["filter_meta"] = meta
    return (
        st.session_state["warehouse"],
        st.session_state["filtered_sales"],
        st.session_state["filter_meta"],
    )


def render() -> None:
    """Render Data Quality & Processing transparency page."""
    warehouse, filtered_df, filter_meta = _get_context()

    render_page_header(
        title="Data Quality & ETL Processing Audit",
        subtitle="Full transparency into raw ingestion, schema validation, deduplication, orphan records, and integration status.",
        warehouse=warehouse,
        filter_meta=filter_meta,
        filtered_df=filtered_df,
    )

    summaries_df = warehouse.cleaned.summaries_dataframe()
    val_df = warehouse.validation.to_dataframe()
    missing_df = warehouse.cleaned.missing_value_audit

    total_raw = int(summaries_df["raw_rows"].sum())
    total_clean = int(summaries_df["cleaned_rows"].sum())
    total_quarantined = int(summaries_df["dropped_or_quarantined_rows"].sum())
    warn_checks = int((val_df["status"] == "WARN").sum()) if not val_df.empty else 0
    header_duplicate_count = len(warehouse.cleaned.pos_header_duplicates)
    orphan_line_count = len(warehouse.cleaned.pos_line_orphan)
    naive_join_rows = len(
        warehouse.raw.pos_line.merge(warehouse.raw.pos_header, on="pos_receipt_id", how="inner")
    )
    safely_integrated_pos_rows = len(warehouse.cleaned.pos_line_matched)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Source Tables Loaded", format_integer(len(summaries_df)), f"Total raw rows: {total_raw:,}", PALETTE["accent_secondary"])
    with c2:
        render_kpi_card("Cleaned Records Retained", format_integer(total_clean), f"Integrated sales rows: {len(warehouse.sales):,}", PALETTE["accent_tertiary"])
    with c3:
        render_kpi_card("Quarantined / Deduplicated", format_integer(total_quarantined), f"{header_duplicate_count:,} duplicate headers | {orphan_line_count:,} orphan lines", PALETTE["accent_amber"])
    with c4:
        render_kpi_card("Validation Warnings", format_integer(warn_checks), f"{len(val_df)} automated checks executed", PALETTE["accent_primary"])

    st.markdown("<div class='ch-section-label'>Raw vs Cleaned Table Summary</div>", unsafe_allow_html=True)
    st.dataframe(
        summaries_df.rename(
            columns={
                "dataset": "Dataset",
                "raw_rows": "Raw Rows",
                "cleaned_rows": "Clean Rows",
                "dropped_or_quarantined_rows": "Quarantined",
                "missing_values_raw": "Raw Blanks/Nulls",
                "missing_values_cleaned": "Clean Nulls",
                "duplicate_keys_resolved": "Dups Resolved",
                "notes": "Cleaning Actions",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

    tab_val, tab_miss, tab_quar, tab_logs = st.tabs(
        ["Validation Checks", "Missing Value Profile", "Quarantined Records", "Pipeline Processing Logs"]
    )
    with tab_val:
        st.dataframe(val_df, use_container_width=True, hide_index=True)

    with tab_miss:
        if missing_df.empty:
            st.success("No missing values detected across source tables.")
        else:
            st.dataframe(missing_df, use_container_width=True, hide_index=True)

    with tab_quar:
        st.markdown(f"**Quarantined Duplicate POS Headers ({len(warehouse.cleaned.pos_header_duplicates):,} rows)**")
        st.caption(
            "These excess rows shared an existing pos_receipt_id with conflicting store/timestamp/loyalty metadata. "
            f"Quarantining them prevents many-to-many inflation: an un-deduplicated raw join would yield {naive_join_rows:,} rows, "
            f"while the validated matching process retains {safely_integrated_pos_rows:,} POS lines."
        )
        st.dataframe(warehouse.cleaned.pos_header_duplicates.head(50), use_container_width=True, hide_index=True)

        st.markdown(f"**Orphan POS Line Items ({len(warehouse.cleaned.pos_line_orphan):,} rows)**")
        st.caption(
            "Line items whose pos_receipt_id does not appear in pos_transactions_header_1000_v2.csv. "
            "Excluded from integrated store/date/channel KPIs because timestamp, store, and loyalty attributes are unknown."
        )
        st.dataframe(warehouse.cleaned.pos_line_orphan.head(50), use_container_width=True, hide_index=True)

    with tab_logs:
        st.code("\n".join(warehouse.pipeline_logs), language="text")

    st.download_button(
        "Download filtered integrated sales (CSV)",
        data=filtered_df.to_csv(index=False).encode("utf-8"),
        file_name="coffee_haven_filtered_sales.csv",
        mime="text/csv",
        use_container_width=True,
    )

    render_insight_box(
        "Integration Integrity Guarantee",
        (
            "Original CSV files in this project's data/raw/ folder are read without in-place changes. "
            "Every merge in the integration layer enforces strict pandas validate='many_to_one' contracts so "
            "duplicate keys raise errors immediately rather than silently inflating revenue."
        ),
        PALETTE["accent_tertiary"],
    )


render()
