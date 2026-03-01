"""
Trend Analyzer: Computes year-over-year trends and predicted cutoffs.
Uses 2023 + 2024 data to forecast 2026 cutoffs.
"""
import pandas as pd
import numpy as np


def compute_trends(df):
    """
    For each (college, branch, category, gender, quota) combination,
    compute the year-over-year change and predict next year's cutoff.

    Returns a DataFrame with columns:
        - key columns (college_name, branch, category, gender, quota)
        - cutoff_2023, cutoff_2024 (closing ranks)
        - or_2023, or_2024 (opening ranks)
        - yoy_change (absolute change: 2024 - 2023)
        - yoy_pct (percentage change)
        - trend ('rising' / 'falling' / 'stable' / 'new')
        - predicted_cutoff (forecast for 2026)
        - avg_cutoff (average of available years)
    """
    key_cols = ['college_name', 'college_short', 'college_tier',
                'branch', 'category', 'gender', 'quota', 'exam_type', 'state']

    # Pivot by year
    df_2023 = df[df['year'] == 2023].copy()
    df_2024 = df[df['year'] == 2024].copy()

    # Merge on key columns
    merge_cols = ['college_name', 'branch', 'category', 'gender', 'quota']
    meta_cols = ['college_short', 'college_tier', 'exam_type', 'state']

    df_2023_slim = df_2023[merge_cols + ['closing_rank', 'opening_rank']].rename(columns={
        'closing_rank': 'cutoff_2023',
        'opening_rank': 'or_2023'
    })

    df_2024_slim = df_2024[merge_cols + meta_cols + ['closing_rank', 'opening_rank']].rename(columns={
        'closing_rank': 'cutoff_2024',
        'opening_rank': 'or_2024'
    })

    # Outer merge to keep all entries
    merged = pd.merge(df_2024_slim, df_2023_slim, on=merge_cols, how='outer')

    # Fill missing meta columns from either side
    for col in meta_cols:
        if col not in merged.columns:
            continue
        # For rows only in 2023 (no 2024), we need meta from 2023
        if col in df_2023.columns:
            meta_from_2023 = df_2023[merge_cols + [col]].drop_duplicates(subset=merge_cols)
            temp = merged.drop(columns=[col]).merge(meta_from_2023, on=merge_cols, how='left')
            merged[col] = merged[col].fillna(temp[col]) if col in temp.columns else merged[col]

    # Calculate trends
    both_years = merged['cutoff_2023'].notna() & merged['cutoff_2024'].notna()

    merged['yoy_change'] = np.nan
    merged['yoy_pct'] = np.nan
    merged['trend'] = 'new'

    # Where both years exist
    merged.loc[both_years, 'yoy_change'] = (
        merged.loc[both_years, 'cutoff_2024'] - merged.loc[both_years, 'cutoff_2023']
    )

    merged.loc[both_years, 'yoy_pct'] = (
        merged.loc[both_years, 'yoy_change'] / merged.loc[both_years, 'cutoff_2023'] * 100
    ).round(1)

    # Trend direction
    # Rising cutoff = rank number going UP = harder to get in (worse for student)
    # Falling cutoff = rank number going DOWN = easier to get in (better for student)
    merged.loc[both_years & (merged['yoy_pct'] > 5), 'trend'] = 'rising'
    merged.loc[both_years & (merged['yoy_pct'] < -5), 'trend'] = 'falling'
    merged.loc[both_years & (merged['yoy_pct'].between(-5, 5)), 'trend'] = 'stable'

    # Predicted cutoff for 2026
    # Strategy: weighted average + trend extrapolation
    # - If both years: predicted = 0.6 * cutoff_2024 + 0.4 * cutoff_2023 + trend_adjustment
    # - If only one year: use that year + 5% buffer
    merged['predicted_cutoff'] = np.nan
    merged['avg_cutoff'] = np.nan

    # Both years available
    mask_both = both_years
    if mask_both.any():
        avg = merged.loc[mask_both, 'cutoff_2024'] * 0.6 + merged.loc[mask_both, 'cutoff_2023'] * 0.4
        trend_adj = merged.loc[mask_both, 'yoy_change'] * 0.3  # gentle extrapolation
        merged.loc[mask_both, 'predicted_cutoff'] = (avg + trend_adj).round(0)
        merged.loc[mask_both, 'avg_cutoff'] = avg.round(0)

    # Only 2024
    mask_2024_only = merged['cutoff_2024'].notna() & merged['cutoff_2023'].isna()
    if mask_2024_only.any():
        merged.loc[mask_2024_only, 'predicted_cutoff'] = (merged.loc[mask_2024_only, 'cutoff_2024'] * 1.05).round(0)
        merged.loc[mask_2024_only, 'avg_cutoff'] = merged.loc[mask_2024_only, 'cutoff_2024']

    # Only 2023
    mask_2023_only = merged['cutoff_2023'].notna() & merged['cutoff_2024'].isna()
    if mask_2023_only.any():
        merged.loc[mask_2023_only, 'predicted_cutoff'] = (merged.loc[mask_2023_only, 'cutoff_2023'] * 1.05).round(0)
        merged.loc[mask_2023_only, 'avg_cutoff'] = merged.loc[mask_2023_only, 'cutoff_2023']

    # Ensure no negative predictions
    merged['predicted_cutoff'] = merged['predicted_cutoff'].clip(lower=1)

    # Clean up NaN meta columns
    for col in meta_cols:
        if col in merged.columns:
            # For rows without meta, try to fill from original data
            pass

    # Drop rows without any valid cutoff
    merged = merged.dropna(subset=['predicted_cutoff'])
    merged['predicted_cutoff'] = merged['predicted_cutoff'].astype(int)

    return merged
