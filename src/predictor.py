"""
College Predictor: Filters and ranks colleges based on student inputs.
Supports both CRL rank and Category rank inputs.
Uses trend-based predicted cutoffs for better accuracy.
"""
import pandas as pd
from src.trend_analyzer import compute_trends


def calculate_confidence(student_rank, closing_rank, opening_rank=0, trend='stable'):
    """
    Calculate admission confidence using rank ratio + trend adjustment.
    Returns: (emoji, confidence_percent, tag, tier)
    """
    if closing_rank <= 0 or student_rank <= 0:
        return None, 0, "INVALID", None

    ratio = student_rank / closing_rank

    # Trend adjustment: if cutoffs are rising (harder), be more conservative
    trend_bonus = 0
    if trend == 'falling':
        trend_bonus = 5   # cutoffs getting easier
    elif trend == 'rising':
        trend_bonus = -5  # cutoffs getting harder

    # Base confidence from ratio
    if ratio <= 0.40:
        emoji, conf, tag, tier = "🟢🟢🟢", 99, "CONFIRMED", "safe"
    elif ratio <= 0.60:
        emoji, conf, tag, tier = "🟢🟢", 95, "VERY SAFE", "safe"
    elif ratio <= 0.75:
        emoji, conf, tag, tier = "🟢", 85, "SAFE", "safe"
    elif ratio <= 0.90:
        emoji, conf, tag, tier = "🟡🟢", 72, "HIGH CHANCE", "target"
    elif ratio <= 1.00:
        emoji, conf, tag, tier = "🟡", 55, "MODERATE", "target"
    elif ratio <= 1.05:
        emoji, conf, tag, tier = "🟠", 40, "BORDERLINE", "target"
    elif ratio <= 1.15:
        emoji, conf, tag, tier = "🔴", 20, "RISKY", "dream"
    elif ratio <= 1.25:
        emoji, conf, tag, tier = "🔴🔴", 8, "VERY UNLIKELY", "dream"
    else:
        return None, 0, "OUT OF REACH", None

    # Apply trend bonus
    conf = max(1, min(99, conf + trend_bonus))

    # Opening rank bonus: if student rank < opening rank -> extra safe
    if opening_rank > 0 and student_rank < opening_rank:
        conf = min(99, conf + 5)

    return emoji, conf, tag, tier


def predict_colleges(df, main_rank_crl=0, main_rank_cat=0,
                     adv_rank_crl=0, adv_rank_cat=0,
                     category='GEN', quota_prefs=None,
                     state='Other', gender='NEUTRAL',
                     branch_prefs=None, tier_prefs=None):
    """
    Main prediction function.

    Rank Logic:
    - For GEN category: CRL = Category Rank (same thing)
    - For reserved categories (OBC/SC/ST/EWS): 
        * The JoSAA cutoff data uses CATEGORY-SPECIFIC ranks
        * So we compare student's category rank against cutoffs
        * CRL is displayed for info but NOT used for comparison with reserved cutoffs
    - Student enters both CRL and Category rank
    - We USE category rank for matching against cutoffs

    Args:
        df: Full cleaned dataframe (all years)
        main_rank_crl: JEE Main CRL rank (for display)
        main_rank_cat: JEE Main Category rank (for matching)
        adv_rank_crl: JEE Advanced CRL rank (for display)
        adv_rank_cat: JEE Advanced Category rank (for matching)
        category: Student's category (GEN, OBC, SC, ST, EWS, etc.)
        quota_prefs: List of quota preferences ['AI', 'HOME', 'OTHER']
        state: Student's home state
        gender: NEUTRAL or FEMALE
        branch_prefs: Optional list of branches to filter
        tier_prefs: Optional list of college tiers ['IIT', 'NIT', 'IIIT', 'GFTI']
    """
    if quota_prefs is None:
        quota_prefs = ['AI', 'HOME', 'OTHER']

    # For GEN category, CRL = category rank
    if category in ['GEN', 'GEN-PwD']:
        if main_rank_cat == 0 and main_rank_crl > 0:
            main_rank_cat = main_rank_crl
        if adv_rank_cat == 0 and adv_rank_crl > 0:
            adv_rank_cat = adv_rank_crl

    # Determine which exams are applicable
    rank_to_use = {}
    rank_crl = {}

    if main_rank_cat > 0:
        rank_to_use['JEE Main'] = main_rank_cat
        rank_crl['JEE Main'] = main_rank_crl if main_rank_crl > 0 else main_rank_cat
    if adv_rank_cat > 0:
        rank_to_use['JEE Advanced'] = adv_rank_cat
        rank_crl['JEE Advanced'] = adv_rank_crl if adv_rank_crl > 0 else adv_rank_cat

    if not rank_to_use:
        return {'dream': [], 'target': [], 'safe': []}

    # Compute trends
    trends = compute_trends(df)

    # Filter by category
    filtered = trends[trends['category'] == category].copy()

    if filtered.empty:
        return {'dream': [], 'target': [], 'safe': []}

    # Filter by exam type
    filtered = filtered[filtered['exam_type'].isin(rank_to_use.keys())]

    # Filter by quota
    filtered = filtered[filtered['quota'].isin(quota_prefs)]

    # Filter by gender
    if gender == 'FEMALE':
        # Female students can see both NEUTRAL and FEMALE seats
        filtered = filtered[filtered['gender'].isin(['NEUTRAL', 'FEMALE'])]
    else:
        filtered = filtered[filtered['gender'] == 'NEUTRAL']

    # HOME quota: only show if college is in student's state
    filtered = filtered[
        (filtered['quota'] != 'HOME') |
        (filtered['state'] == state)
    ]

    # Optional: filter by branch preferences
    if branch_prefs and len(branch_prefs) > 0:
        filtered = filtered[filtered['branch'].isin(branch_prefs)]

    # Optional: filter by college tier
    if tier_prefs and len(tier_prefs) > 0:
        filtered = filtered[filtered['college_tier'].isin(tier_prefs)]

    if filtered.empty:
        return {'dream': [], 'target': [], 'safe': []}

    # Calculate confidence for each row
    results = []
    for _, row in filtered.iterrows():
        exam = row['exam_type']
        if exam not in rank_to_use:
            continue

        student_cat_rank = rank_to_use[exam]
        student_crl = rank_crl[exam]
        predicted_cutoff = row['predicted_cutoff']
        opening = row.get('or_2024', 0) or 0

        emoji, confidence, tag, tier = calculate_confidence(
            student_cat_rank, predicted_cutoff,
            opening_rank=opening,
            trend=row.get('trend', 'stable')
        )

        if emoji is None:
            continue

        # Trend arrow
        trend = row.get('trend', 'stable')
        if trend == 'rising':
            trend_arrow = '↑ Harder'
        elif trend == 'falling':
            trend_arrow = '↓ Easier'
        else:
            trend_arrow = '→ Stable'

        results.append({
            'emoji': emoji,
            'confidence': confidence,
            'college_short': row.get('college_short', row['college_name']),
            'college_name': row['college_name'],
            'college_tier': row.get('college_tier', ''),
            'branch': row['branch'],
            'category': row.get('category', ''),
            'quota': row['quota'],
            'exam': exam,
            'opening_rank': int(row['or_2024']) if pd.notna(row.get('or_2024')) and row.get('or_2024', 0) > 0 else '-',
            'closing_rank': int(row['cutoff_2024']) if pd.notna(row.get('cutoff_2024')) else '-',
            'cutoff_2024': int(row['cutoff_2024']) if pd.notna(row.get('cutoff_2024')) else '-',
            'cutoff_2023': int(row['cutoff_2023']) if pd.notna(row.get('cutoff_2023')) else '-',
            'predicted_cutoff': int(predicted_cutoff),
            'your_cat_rank': student_cat_rank,
            'your_crl': student_crl,
            'margin': int(predicted_cutoff - student_cat_rank),
            'trend': trend_arrow,
            'tag': tag,
            'tier': tier
        })

    # College prestige ranking: IIT > NIT > IIIT > GFTI
    tier_rank = {'IIT': 0, 'NIT': 1, 'IIIT': 2, 'GFTI': 3}

    def sort_key(x):
        return (
            tier_rank.get(x['college_tier'], 4),  # Top tier first
            -x['confidence'],                      # Then by confidence
            -x['margin']                           # Then by margin
        )

    # Categorize and sort: top-tier colleges first, then by confidence
    categorized = {
        'safe': sorted(
            [r for r in results if r['tier'] == 'safe'],
            key=sort_key
        ),
        'target': sorted(
            [r for r in results if r['tier'] == 'target'],
            key=sort_key
        ),
        'dream': sorted(
            [r for r in results if r['tier'] == 'dream'],
            key=sort_key
        ),
    }

    return categorized