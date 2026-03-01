import streamlit as st
import pandas as pd
from src.predictor import predict_colleges

# Page config
st.set_page_config(
    page_title="JEE College Predictor 2026",
    page_icon="🎓",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .stApp { }
    div[data-testid="stMetricValue"] { font-size: 1.4rem; }
    .safe-row { background-color: #d4edda; }
    .target-row { background-color: #fff3cd; }
    .dream-row { background-color: #f8d7da; }
</style>
""", unsafe_allow_html=True)


# Load data
@st.cache_data
def load_data():
    try:
        df = pd.read_csv('data/processed/cleaned_cutoffs_v2.csv')
        return df
    except FileNotFoundError:
        try:
            df = pd.read_csv('data/processed/cleaned_cutoffs.csv')
            return df
        except FileNotFoundError:
            st.error("❌ Data file not found! Run `python src/data_cleaner.py` first.")
            return None


def main():
    st.title("🎓 JEE College Predictor 2026")
    st.markdown("### Find your best college matches based on JEE Main / Advanced rank")

    # Load data
    df = load_data()
    if df is None:
        st.stop()

    # ---------- SIDEBAR ----------
    st.sidebar.header("📝 Your Details")

    # Category
    category = st.sidebar.selectbox(
        "Category",
        ["GEN", "OBC", "SC", "ST", "EWS", "GEN-PwD", "OBC-PwD", "SC-PwD", "ST-PwD", "EWS-PwD"],
        help="Select your reservation category"
    )

    st.sidebar.divider()

    # --- JEE Main Ranks ---
    st.sidebar.subheader("📘 JEE Main Rank")

    is_gen = category in ['GEN', 'GEN-PwD']

    main_crl = st.sidebar.number_input(
        "CRL (Common Rank List)",
        min_value=0, max_value=1500000, value=0, step=100,
        help="Your All India CRL rank. Leave 0 if not appeared.",
        key="main_crl"
    )

    if is_gen:
        main_cat = main_crl  # For GEN, CRL = Category rank
        if main_crl > 0:
            st.sidebar.caption("ℹ️ For General category, CRL = Category Rank")
    else:
        main_cat = st.sidebar.number_input(
            f"{category} Category Rank (JEE Main)",
            min_value=0, max_value=500000, value=0, step=100,
            help=f"Your {category} rank as per JEE Main result. This is the rank WITHIN your category.",
            key="main_cat"
        )

    st.sidebar.divider()

    # --- JEE Advanced Ranks ---
    st.sidebar.subheader("📕 JEE Advanced Rank")

    adv_crl = st.sidebar.number_input(
        "CRL (Common Rank List)",
        min_value=0, max_value=50000, value=0, step=50,
        help="Your All India CRL rank in JEE Advanced. Leave 0 if not appeared.",
        key="adv_crl"
    )

    if is_gen:
        adv_cat = adv_crl
        if adv_crl > 0:
            st.sidebar.caption("ℹ️ For General category, CRL = Category Rank")
    else:
        adv_cat = st.sidebar.number_input(
            f"{category} Category Rank (JEE Adv)",
            min_value=0, max_value=50000, value=0, step=50,
            help=f"Your {category} rank in JEE Advanced.",
            key="adv_cat"
        )

    st.sidebar.caption("💡 IITs appear only if you enter JEE Advanced rank")

    st.sidebar.divider()

    # --- Filters ---
    st.sidebar.subheader("🔍 Filters")

    gender = st.sidebar.radio("Gender", ["NEUTRAL", "FEMALE"],
                               help="NEUTRAL = Male/General seats. FEMALE = Female-only supernumerary seats.")

    quota_prefs = st.sidebar.multiselect(
        "Quota Preference",
        ["AI", "HOME", "OTHER"],
        default=["AI", "HOME", "OTHER"],
        help="AI = All India. HOME = Home State quota. OTHER = Other State quota."
    )

    # State
    all_states = sorted(df['state'].dropna().unique().tolist())
    if 'Other' in all_states:
        all_states.remove('Other')
        all_states.append('Other')
    state = st.sidebar.selectbox("Your Home State", all_states)

    # Branch filter
    all_branches = sorted(df['branch'].dropna().unique().tolist())
    branch_prefs = st.sidebar.multiselect(
        "Branch Preferences (optional)",
        all_branches,
        default=[],
        help="Leave empty to see ALL branches, or select specific ones"
    )

    # College tier filter
    tier_prefs = st.sidebar.multiselect(
        "College Type (optional)",
        ["IIT", "NIT", "IIIT", "GFTI"],
        default=[],
        help="Leave empty to see ALL types"
    )

    st.sidebar.divider()
    predict_btn = st.sidebar.button("🔍 Predict Colleges", type="primary", use_container_width=True)

    # ---------- MAIN CONTENT ----------
    if predict_btn:
        # Fallback: if user entered CRL but not category rank, use CRL
        if main_cat == 0 and main_crl > 0:
            main_cat = main_crl
        if adv_cat == 0 and adv_crl > 0:
            adv_cat = adv_crl

        # Validation
        if main_cat == 0 and main_crl == 0 and adv_cat == 0 and adv_crl == 0:
            st.warning("⚠️ Please enter at least one rank (JEE Main or JEE Advanced)")
            return

        if not quota_prefs:
            st.warning("⚠️ Please select at least one quota preference")
            return

        with st.spinner("🔍 Analyzing cutoff trends and finding colleges..."):
            results = predict_colleges(
                df,
                main_rank_crl=main_crl,
                main_rank_cat=main_cat,
                adv_rank_crl=adv_crl,
                adv_rank_cat=adv_cat,
                category=category,
                quota_prefs=quota_prefs,
                state=state,
                gender=gender,
                branch_prefs=branch_prefs if branch_prefs else None,
                tier_prefs=tier_prefs if tier_prefs else None,
            )

        total = sum(len(results[t]) for t in results)

        if total == 0:
            st.warning("😔 No colleges found matching your criteria. Try adjusting filters.")
            return

        # Summary metrics
        st.success(f"✅ Found **{total}** colleges matching your profile!")

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("🟢 Safe", len(results['safe']))
        with col2:
            st.metric("🟡 Target", len(results['target']))
        with col3:
            st.metric("🔴 Dream", len(results['dream']))
        with col4:
            st.metric("📊 Total", total)

        # Show input summary
        with st.expander("📋 Your Input Summary", expanded=False):
            scol1, scol2 = st.columns(2)
            with scol1:
                st.write(f"**Category:** {category}")
                st.write(f"**Gender:** {gender}")
                st.write(f"**Home State:** {state}")
            with scol2:
                if main_cat > 0:
                    st.write(f"**JEE Main CRL:** {main_crl if main_crl > 0 else 'N/A'}")
                    st.write(f"**JEE Main {category} Rank:** {main_cat}")
                if adv_cat > 0:
                    st.write(f"**JEE Adv CRL:** {adv_crl if adv_crl > 0 else 'N/A'}")
                    st.write(f"**JEE Adv {category} Rank:** {adv_cat}")

        st.markdown("---")

        # Display tiers with tabs
        tab_safe, tab_target, tab_dream, tab_all = st.tabs([
            f"🟢 Safe ({len(results['safe'])})",
            f"🟡 Target ({len(results['target'])})",
            f"🔴 Dream ({len(results['dream'])})",
            f"📊 All ({total})"
        ])

        with tab_safe:
            display_results(results['safe'], "Safe colleges — High probability of admission")

        with tab_target:
            display_results(results['target'], "Target colleges — Realistic chances")

        with tab_dream:
            display_results(results['dream'], "Dream colleges — Worth a shot!")

        with tab_all:
            all_results = results['safe'] + results['target'] + results['dream']
            display_results(all_results, "All matching colleges sorted by confidence")

    else:
        # Landing page
        st.info("👈 Enter your details in the sidebar and click **'Predict Colleges'** to get started!")

        st.markdown("---")

        # --- Goal ---
        st.subheader("🎯 Goal")
        st.markdown("""
        This tool helps you **find the best colleges you can get into** based on your **JEE Main / JEE Advanced rank**.
        It analyzes real JoSAA cutoff data from previous years, predicts the expected cutoffs for 2026,
        and matches them against your rank to show which colleges are within your reach.

        Whether you're **General, OBC, SC, ST, or EWS** — this predictor gives you a personalized list
        of **IITs, NITs, IIITs, and GFTIs** sorted by your chances of admission.
        """)

        st.markdown("---")

        # --- How to Use ---
        st.subheader("📖 How to Use")
        st.markdown("""
        1. **Select your Category** — GEN, OBC, SC, ST, EWS (with PwD options available)
        2. **Enter your JEE Main Rank** — Provide your CRL (Common Rank List). If you're from a reserved category, also enter your category-specific rank
        3. **Enter your JEE Advanced Rank** *(optional)* — If you appeared for JEE Advanced, enter the CRL and category rank. **IITs will only appear if you enter an Advanced rank**
        4. **Set Filters** — Choose your gender, quota preference (AI / Home State / Other), home state, preferred branches, and college types
        5. **Click "Predict Colleges"** — The tool will analyze cutoff trends and show your matched colleges

        > **💡 Tip:** For reserved categories (OBC/SC/ST/EWS), the cutoffs in JoSAA data use
        > **category-specific ranks**, not CRL. Make sure you enter your category rank correctly.
        """)

        st.markdown("---")

        # --- Understanding Results ---
        st.subheader("📊 Understanding Your Results")

        st.markdown("#### 🟢🟡🔴 Admission Chance Indicators")
        st.markdown("""
        After prediction, colleges are grouped into **three tiers** based on how your rank compares to the predicted cutoff:

        | Indicator | Tab | Meaning |
        |-----------|-----|---------|
        | 🟢 **Safe** | Green tab | Your rank is **well above** the expected cutoff. **High chance** of getting in |
        | 🟡 **Target** | Yellow tab | Your rank is **close to** the expected cutoff. **Moderate chance** — realistic but not guaranteed |
        | 🔴 **Dream** | Red tab | Your rank is **below or near** the expected cutoff. **Low chance** — worth trying but competitive |
        """)

        st.markdown("#### 📋 Column Descriptions")
        st.markdown("""
        | Column | What It Means |
        |--------|---------------|
        | 🎯 | Emoji showing your admission chance (🟢 Safe / 🟡 Target / 🔴 Dream) |
        | **College** | Short name of the college (e.g., NIT Trichy, IIT Bombay) |
        | **Branch** | The program/branch (e.g., Computer Science, Mechanical) |
        | **Type** | College tier — IIT, NIT, IIIT, or GFTI |
        | **Category** | The reservation category for that seat (GEN, OBC, SC, ST, EWS, etc.) |
        | **Quota** | AI = All India quota, HOME = Home State quota, OTHER = Other State quota |
        | **Exam** | Which exam's rank is used — JEE Main or JEE Advanced |
        | **Your Cat Rank** | Your category-specific rank that was used for comparison |
        | **Your CRL** | Your Common Rank List (All India) rank |
        | **Opening Rank** | The best (lowest) rank that got admitted in previous years |
        | **Closing Rank** | The last (highest) rank that got admitted in previous years |
        | **Predicted Cutoff** | The tool's estimated cutoff rank for 2026 based on trend analysis |
        | **Margin** | Difference between your rank and the predicted cutoff. **Positive = you're above cutoff** ✅, **Negative = you're below** ❌ |
        """)

        st.markdown("---")

        st.markdown("""
        > **⚠️ Disclaimer:** Predictions are based on historical JoSAA data and trend analysis.
        > Actual cutoffs may vary. Use this as a **guidance tool**, not a guarantee.
        """)


def display_results(data, description):
    """Display college results as a formatted table."""
    if not data:
        st.caption("No colleges in this category")
        return

    st.caption(description)

    display_df = pd.DataFrame(data)

    # Select and rename columns for display
    display_cols = [
        'emoji',
        # 'confidence',
        'college_short', 'branch', 'college_tier',
        'category', 'quota', 'exam', 'your_cat_rank', 'your_crl',
        'opening_rank', 'closing_rank', 'predicted_cutoff', 'margin',
        # 'trend',
        # 'tag'
    ]

    # Filter to only existing columns
    display_cols = [c for c in display_cols if c in display_df.columns]
    display_df = display_df[display_cols]

    col_rename = {
        'emoji': '🎯',
        # 'confidence': 'Conf %',
        'college_short': 'College',
        'branch': 'Branch',
        'college_tier': 'Type',
        'category': 'Category',
        'quota': 'Quota',
        'exam': 'Exam',
        'your_cat_rank': 'Your Cat Rank',
        'your_crl': 'Your CRL',
        'opening_rank': 'Opening Rank',
        'closing_rank': 'Closing Rank',
        'predicted_cutoff': 'Predicted Cutoff',
        'margin': 'Margin',
        # 'trend': 'Trend',
        # 'tag': 'Status'
    }
    display_df = display_df.rename(columns={k: v for k, v in col_rename.items() if k in display_df.columns})

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        height=min(600, 35 * len(display_df) + 38)
    )

    st.caption(f"Showing {len(display_df)} results")


if __name__ == "__main__":
    main()