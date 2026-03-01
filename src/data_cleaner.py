import pandas as pd
import re
import sys
import io

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')


def clean_data():
    print("[*] Starting data cleaning for JoSAA 2023/2024")

    # Load raw data
    df_2023 = pd.read_csv("data/raw/2023Round6.csv")
    df_2024 = pd.read_csv("data/raw/2024Round5.csv")

    # Add year and round tags
    df_2023['year'] = 2023
    df_2023['round'] = 6
    df_2024['year'] = 2024
    df_2024['round'] = 5

    # Combine both years
    df = pd.concat([df_2023, df_2024], ignore_index=True)
    print(f"[OK] Loaded {len(df)} total rows")

    # --------------------------
    # Standardize Column Names
    # --------------------------
    df = df.rename(columns={
        'Institute': 'college_name',
        'Academic Program Name': 'branch',
        'Quota': 'quota',
        'Seat Type': 'category',
        'Closing Rank': 'closing_rank',
        'Opening Rank': 'opening_rank',
        'Gender': 'gender'
    })

    # --------------------------
    # Tag Exam Type: IIT = JEE Advanced, rest = JEE Main
    # --------------------------
    def classify_exam(name):
        if 'Indian Institute of Technology' in name:
            return 'JEE Advanced'
        return 'JEE Main'

    df['exam_type'] = df['college_name'].apply(classify_exam)

    # --------------------------
    # Tag College Tier: IIT / NIT / IIIT / GFTI
    # --------------------------
    def classify_tier(name):
        if 'Indian Institute of Technology' in name:
            return 'IIT'
        elif 'National Institute of Technology' in name:
            return 'NIT'
        elif 'Indian Institute of Information Technology' in name:
            return 'IIIT'
        else:
            return 'GFTI'

    df['college_tier'] = df['college_name'].apply(classify_tier)

    print(f"  IIT rows: {len(df[df.college_tier == 'IIT'])}")
    print(f"  NIT rows: {len(df[df.college_tier == 'NIT'])}")
    print(f"  IIIT rows: {len(df[df.college_tier == 'IIIT'])}")
    print(f"  GFTI rows: {len(df[df.college_tier == 'GFTI'])}")

    # --------------------------
    # Clean Ranks — handle 'P' suffix (preparatory) and non-numeric
    # --------------------------
    df['closing_rank'] = pd.to_numeric(df['closing_rank'], errors='coerce')
    df['opening_rank'] = pd.to_numeric(df['opening_rank'], errors='coerce')
    df = df[df['closing_rank'] > 0]
    df = df.dropna(subset=['closing_rank'])
    df['closing_rank'] = df['closing_rank'].astype(int)
    df['opening_rank'] = df['opening_rank'].fillna(0).astype(int)

    # --------------------------
    # Clean Quota
    # --------------------------
    quota_mapping = {
        'AI': 'AI',
        'HS': 'HOME',
        'OS': 'OTHER',
        'GO': 'OTHER',
        'JK': 'SPECIAL',
        'LA': 'SPECIAL'
    }
    df['quota'] = df['quota'].map(quota_mapping)
    df = df[df['quota'].isin(['HOME', 'OTHER', 'AI'])]

    # --------------------------
    # Clean Category / Seat Type
    # --------------------------
    category_mapping = {
        'OPEN': 'GEN',
        'EWS': 'EWS',
        'OBC-NCL': 'OBC',
        'SC': 'SC',
        'ST': 'ST',
        'OPEN (PwD)': 'GEN-PwD',
        'OBC-NCL (PwD)': 'OBC-PwD',
        'EWS (PwD)': 'EWS-PwD',
        'ST (PwD)': 'ST-PwD',
        'SC (PwD)': 'SC-PwD'
    }
    df['category'] = df['category'].map(category_mapping)
    df = df.dropna(subset=['category'])

    # --------------------------
    # Clean Gender
    # --------------------------
    def clean_gender(g):
        if isinstance(g, str):
            g = g.strip()
            if 'Female' in g:
                return 'FEMALE'
        return 'NEUTRAL'

    df['gender'] = df['gender'].apply(clean_gender)

    # --------------------------
    # Clean Branch Names
    # --------------------------
    def clean_branch_name(full_name):
        full_name_clean = re.sub(r'\(.*\)', '', full_name).strip()
        branch_map = {
            'Computer Science and Engineering': 'CSE',
            'Computer Science': 'CSE',
            'Artificial Intelligence': 'AI',
            'Artificial Intelligence and Data Science': 'AI/DS',
            'Artificial Intelligence and Machine Learning': 'AI/ML',
            'Data Science and Engineering': 'DS',
            'Data Science': 'DS',
            'Electronics and Communication Engineering': 'ECE',
            'Electronics and Electrical Engineering': 'EEE',
            'Electrical Engineering': 'EE',
            'Electrical and Electronics Engineering': 'EEE',
            'Mechanical Engineering': 'ME',
            'Civil Engineering': 'CE',
            'Chemical Engineering': 'ChE',
            'Mathematics and Computing': 'MnC',
            'Information Technology': 'IT',
            'Aerospace Engineering': 'Aerospace',
            'Biotechnology': 'Biotech',
            'Biotechnology and Biochemical Engineering': 'Biotech',
            'Bio Engineering': 'BioEngg',
            'Metallurgical and Materials Engineering': 'MME',
            'Metallurgical Engineering and Materials Science': 'MME',
            'Materials Engineering': 'Materials',
            'Production and Industrial Engineering': 'PIE',
            'Industrial Engineering and Operations Research': 'IEOR',
            'Instrumentation Engineering': 'Instrumentation',
            'Mining Engineering': 'Mining',
            'Architecture': 'Architecture',
            'Engineering Physics': 'EP',
            'Environmental Science and Engineering': 'EnvSci',
            'Energy Engineering': 'Energy',
            'Textile Technology': 'Textile',
            'Chemistry': 'Chemistry',
            'Economics': 'Economics',
            'Engineering and Computational Mechanics': 'ECM',
            'Mathematics': 'Math',
            'Physics': 'Physics',
            'Applied Geology': 'Geology',
            'Agricultural and Food Engineering': 'AgriFood',
            'Ocean Engineering and Naval Architecture': 'Naval',
            'Ceramic Engineering': 'Ceramic',
            'Pharmaceutical Engineering': 'Pharma',
            'Biomedical Engineering': 'BME',
        }
        for long, short in branch_map.items():
            if long in full_name_clean:
                return short

        # Check for dual degree / integrated markers
        if '5 Years' in full_name or 'Dual Degree' in full_name:
            return clean_branch_name(full_name_clean) + ' (DD)'

        return full_name_clean[:30]

    df['branch'] = df['branch'].apply(clean_branch_name)

    # --------------------------
    # Shorten College Names
    # --------------------------
    def shorten_college_name(name):
        name = name.strip()
        # IITs
        if 'Indian Institute of Technology' in name:
            short = name.replace('Indian Institute of Technology ', 'IIT ')
            return short
        # NITs
        if 'National Institute of Technology' in name:
            short = name.replace('National Institute of Technology ', 'NIT ')
            short = short.replace('National Institute of Technology,', 'NIT')
            return short
        # IIITs
        if 'Indian Institute of Information Technology' in name:
            short = name.replace('Indian Institute of Information Technology,', 'IIIT')
            short = short.replace('Indian Institute of Information Technology ', 'IIIT ')
            short = short.replace('Indian Institute of Information Technology', 'IIIT')
            return short
        # Trim long names
        if len(name) > 50:
            return name[:47] + '...'
        return name

    df['college_short'] = df['college_name'].apply(shorten_college_name)

    # --------------------------
    # Extract College State
    # --------------------------
    def get_college_state(college_name):
        state_map = {
            'Tiruchirappalli': 'Tamil Nadu', 'Trichy': 'Tamil Nadu',
            'Surathkal': 'Karnataka', 'Karnataka': 'Karnataka',
            'Warangal': 'Telangana',
            'Calicut': 'Kerala', 'Kozhikode': 'Kerala',
            'Rourkela': 'Odisha',
            'Nagpur': 'Maharashtra', 'Bombay': 'Maharashtra', 'Mumbai': 'Maharashtra',
            'Bhopal': 'Madhya Pradesh', 'Indore': 'Madhya Pradesh',
            'Jaipur': 'Rajasthan', 'Jodhpur': 'Rajasthan',
            'Kurukshetra': 'Haryana',
            'Allahabad': 'Uttar Pradesh', 'Kanpur': 'Uttar Pradesh',
            'Lucknow': 'Uttar Pradesh', 'Varanasi': 'Uttar Pradesh',
            'Durgapur': 'West Bengal', 'Kharagpur': 'West Bengal',
            'Jamshedpur': 'Jharkhand', 'Ranchi': 'Jharkhand',
            'Dhanbad': 'Jharkhand',
            'Patna': 'Bihar',
            'Raipur': 'Chhattisgarh',
            'Hamirpur': 'Himachal Pradesh', 'Mandi': 'Himachal Pradesh',
            'Jalandhar': 'Punjab',
            'Goa': 'Goa',
            'Delhi': 'Delhi',
            'Madras': 'Tamil Nadu', 'Chennai': 'Tamil Nadu',
            'Roorkee': 'Uttarakhand',
            'Guwahati': 'Assam',
            'Hyderabad': 'Telangana',
            'Gandhinagar': 'Gujarat', 'Gujarat': 'Gujarat',
            'Agartala': 'Tripura',
            'Silchar': 'Assam',
            'Srinagar': 'Jammu and Kashmir',
            'Bhubaneswar': 'Odisha',
            'Ropar': 'Punjab', 'Rupnagar': 'Punjab',
            'Dharwad': 'Karnataka',
            'Palakkad': 'Kerala',
            'Tirupati': 'Andhra Pradesh',
            'Bhilai': 'Chhattisgarh',
            'Surat': 'Gujarat',
            'Kurnool': 'Andhra Pradesh',
            'Kottayam': 'Kerala',
            'Sonepat': 'Haryana',
            'Nagaland': 'Nagaland',
            'Manipur': 'Manipur',
            'Mizoram': 'Mizoram',
            'Meghalaya': 'Meghalaya',
            'Una': 'Himachal Pradesh',
            'Srirangam': 'Tamil Nadu',
        }
        for keyword, state in state_map.items():
            if keyword.lower() in college_name.lower():
                return state
        return 'Other'

    df['state'] = df['college_name'].apply(get_college_state)

    # --------------------------
    # Deduplication: keep only the highest round per unique combo per year
    # --------------------------
    key_cols = ['college_name', 'branch', 'quota', 'category', 'gender', 'year']
    df = df.sort_values('round', ascending=False)
    df = df.drop_duplicates(subset=key_cols, keep='first')

    # --------------------------
    # Keep relevant columns
    # --------------------------
    df = df[[
        'college_name', 'college_short', 'college_tier', 'branch',
        'quota', 'category', 'closing_rank', 'opening_rank',
        'gender', 'year', 'round', 'exam_type', 'state'
    ]]

    # --------------------------
    # Save Output
    # --------------------------
    output_path = "data/processed/cleaned_cutoffs_v2.csv"
    df.to_csv(output_path, index=False)
    print(f"\n[DONE] Saved to {output_path}")
    print(f"[OK] Final Rows: {len(df)}")
    print(f"[OK] IIT Rows: {len(df[df.college_tier == 'IIT'])}")
    print(f"[OK] NIT Rows: {len(df[df.college_tier == 'NIT'])}")
    print(f"[OK] IIIT Rows: {len(df[df.college_tier == 'IIIT'])}")
    print(f"[OK] GFTI Rows: {len(df[df.college_tier == 'GFTI'])}")
    print(f"[OK] Total Colleges: {df.college_name.nunique()}")
    print(f"[OK] Years: {sorted(df.year.unique())}")
    print(f"[OK] Categories: {sorted(df.category.unique())}")
    print(f"[OK] Branches: {df.branch.nunique()} unique")

    return df


if __name__ == "__main__":
    clean_data()