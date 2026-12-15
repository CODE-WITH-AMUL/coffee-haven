"""Page 3: Customer Loyalty Behaviour Analytics."""

from __future__ import annotations

import streamlit as st

from src.analytics.customers import (
    category_preference_by_loyalty,
    channel_preference_by_loyalty,
    loyalty_tier_summary,
    loyalty_vs_non_loyalty_summary,
    online_repeat_frequency_comparison,
    points_activity_summary,
)
from src.config import PALETTE
from src.utils.helpers import format_currency, format_integer, format_percent
from src.utils.ui import (
    load_cached_warehouse,
    render_insight_box,
    render_kpi_card,
    render_page_header,
    render_sidebar_branding_and_filters,
)
from src.visualization.loyalty_charts import (
    plot_category_preference_by_loyalty,
    plot_channel_preference_by_loyalty,
    plot_loyalty_spend_and_aov,
    plot_loyalty_tier_performance,
)

LOYALTY_SEGMENT = "Loyalty Member"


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
    """Render Customer Loyalty Analytics page."""
    warehouse, filtered_df, filter_meta = _get_context()

    render_page_header(
        title="Customer Loyalty Programme Analytics",
        subtitle="Evaluates spending, order frequency, channel preference, and tier engagement across loyalty and non-loyalty cohorts.",
        warehouse=warehouse,
        filter_meta=filter_meta,
        filtered_df=filtered_df,
    )

    if filtered_df.empty:
        st.warning("No transactions match the active sidebar filters.")
        return

    loy_summary = loyalty_vs_non_loyalty_summary(filtered_df)
    online_freq = online_repeat_frequency_comparison(filtered_df)
    channel_pref = channel_preference_by_loyalty(filtered_df)
    cat_pref = category_preference_by_loyalty(filtered_df)
    tier_df = loyalty_tier_summary(warehouse.loyalty_members, filtered_df)
    pts_summary = points_activity_summary(warehouse.loyalty_points)

    loy_row = loy_summary[loy_summary["customer_segment"] == LOYALTY_SEGMENT]
    non_row = loy_summary[loy_summary["customer_segment"] == "Non-Loyalty"]

    loy_aov = float(loy_row["aov"].iloc[0]) if not loy_row.empty else 0.0
    non_aov = float(non_row["aov"].iloc[0]) if not non_row.empty else 0.0
    loy_rev_share = float(loy_row["revenue_share_pct"].iloc[0]) if not loy_row.empty else 0.0
    enrolled_total = len(warehouse.loyalty_members)
    pts_active_members = int(warehouse.loyalty_points["loyalty_member_id"].nunique())
    opt_in_rate = (
        float(warehouse.loyalty_members["consent_marketing"].mean() * 100.0)
        if not warehouse.loyalty_members.empty
        else 0.0
    )
    online_loyalty_orders = int(
        online_freq.loc[online_freq["customer_segment"] == LOYALTY_SEGMENT, "total_orders"].sum()
    ) if not online_freq.empty else 0
    online_non_loyalty_orders = int(
        online_freq.loc[online_freq["customer_segment"] == "Non-Loyalty", "total_orders"].sum()
    ) if not online_freq.empty else 0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Enrolled Loyalty Members", format_integer(enrolled_total), f"{pts_active_members:,} active in points ledger ({pts_active_members / enrolled_total * 100:.1f}%)", PALETTE["accent_secondary"])
    with c2:
        render_kpi_card("Loyalty Revenue Share", format_percent(loy_rev_share), f"Loyalty AOV: {format_currency(loy_aov)} vs Non-Loyalty {format_currency(non_aov)}", PALETTE["accent_primary"])
    with c3:
        loy_onl = online_freq[online_freq["customer_segment"] == LOYALTY_SEGMENT]
        non_onl = online_freq[online_freq["customer_segment"] == "Non-Loyalty"]
        l_freq = float(loy_onl["avg_orders_per_customer"].iloc[0]) if not loy_onl.empty else 0.0
        n_freq = float(non_onl["avg_orders_per_customer"].iloc[0]) if not non_onl.empty else 0.0
        render_kpi_card("Online Repeat Frequency", f"{l_freq:.2f}x vs {n_freq:.2f}x", "Loyalty vs Non-Loyalty online orders/customer", PALETTE["accent_tertiary"])
    with c4:
        render_kpi_card("Marketing Opt-In Rate", format_percent(opt_in_rate), f"Across {enrolled_total:,} enrolled profiles", PALETTE["accent_amber"])

    st.markdown("<div class='ch-section-label'>Visualisation 2: Loyalty vs Non-Loyalty Customer Behaviour</div>", unsafe_allow_html=True)
    st.plotly_chart(plot_loyalty_spend_and_aov(loy_summary, online_freq), use_container_width=True)

    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(plot_channel_preference_by_loyalty(channel_pref), use_container_width=True)
    with col_b:
        st.plotly_chart(plot_category_preference_by_loyalty(cat_pref), use_container_width=True)

    st.markdown("<div class='ch-section-label'>Loyalty Engagement Tiers & Points Ledger</div>", unsafe_allow_html=True)
    st.plotly_chart(plot_loyalty_tier_performance(tier_df), use_container_width=True)

    tab_seg, tab_tier, tab_pts = st.tabs(["Segment Comparison", "Loyalty Tier Table", "Points Ledger Breakdown"])
    with tab_seg:
        st.dataframe(loy_summary, use_container_width=True, hide_index=True)
        if not online_freq.empty:
            st.markdown("**Within-Online Customer Frequency (Individual Customer IDs)**")
            st.dataframe(online_freq, use_container_width=True, hide_index=True)
    with tab_tier:
        st.dataframe(tier_df, use_container_width=True, hide_index=True)
    with tab_pts:
        st.dataframe(pts_summary, use_container_width=True, hide_index=True)

    render_insight_box(
        "Scientific Interpretation — Correlation vs Causality",
        (
            "Observed transaction-level AOV is higher for Loyalty-tagged orders than Non-Loyalty orders, but this "
            "difference is descriptive and cannot establish programme impact. In this extract, only "
            f"{warehouse.sales['loyalty_member_id'].nunique():,} distinct loyalty IDs link to transactions, while "
            f"{online_loyalty_orders:,} loyalty-tagged and {online_non_loyalty_orders:,} non-loyalty online orders "
            "are available for within-channel frequency comparisons. Limited checkout linkage and channel mix are important confounders."
        ),
        PALETTE["accent_secondary"],
    )


render()
