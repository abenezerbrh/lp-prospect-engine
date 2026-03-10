from pathlib import Path
import pandas as pd

from ingest import load_contacts


def clean_contacts(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean and standardize the contacts dataframe.
    """
    cleaned = df.copy()

    # Strip whitespace from column names
    cleaned.columns = cleaned.columns.str.strip()

    # Strip whitespace from string cells
    for col in cleaned.select_dtypes(include="object").columns:
        cleaned[col] = cleaned[col].str.strip()

    # Replace common fake-null strings with actual NaN
    cleaned = cleaned.replace(
        {
            "": pd.NA,
            "nan": pd.NA,
            "None": pd.NA,
            "null": pd.NA,
            "NaN": pd.NA,
        }
    )

    # Standardize email
    cleaned["Email"] = cleaned["Email"].str.lower().str.strip()

    # Standardize title-style fields
    title_cols = ["Contact Name", "Organization", "Org Type", "Role", "Region", "Contact Status"]
    for col in title_cols:
        cleaned[col] = cleaned[col].astype("string").str.strip()

    # Convert relationship depth to numeric
    cleaned["Relationship Depth"] = pd.to_numeric(
        cleaned["Relationship Depth"], errors="coerce"
    )

    # Drop rows missing the most important fields
    cleaned = cleaned.dropna(subset=["Contact Name", "Organization"])

    # Optional: drop rows with missing email
    # Uncomment this if email is required for your MVP
    # cleaned = cleaned.dropna(subset=["Email"])

    # Standardize some text fields to make downstream scoring easier
    cleaned["Org Type"] = cleaned["Org Type"].str.title()
    cleaned["Region"] = cleaned["Region"].str.title()
    cleaned["Contact Status"] = cleaned["Contact Status"].str.title()

    # Remove duplicate contacts
    # Preference order:
    # 1. Same email
    # 2. Same name + same organization
    if "Email" in cleaned.columns:
        with_email = cleaned[cleaned["Email"].notna()].drop_duplicates(subset=["Email"], keep="first")
        without_email = cleaned[cleaned["Email"].isna()].drop_duplicates(
            subset=["Contact Name", "Organization"], keep="first"
        )
        cleaned = pd.concat([with_email, without_email], ignore_index=True)
    else:
        cleaned = cleaned.drop_duplicates(subset=["Contact Name", "Organization"], keep="first")

    # Reset index after cleaning
    cleaned = cleaned.reset_index(drop=True)

    return cleaned


def save_cleaned_contacts(df: pd.DataFrame, output_path: str | Path) -> None:
    """
    Save cleaned contacts to disk.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)


if __name__ == "__main__":
    input_path = Path("data/raw/challenge_contacts.csv")
    output_path = Path("data/processed/contacts_clean.csv")

    raw_df = load_contacts(input_path)
    clean_df = clean_contacts(raw_df)
    save_cleaned_contacts(clean_df, output_path)

    print("Cleaned file saved to:")
    print(output_path)
    print("\nCleaned shape:")
    print(clean_df.shape)
    print("\nMissing values:")
    print(clean_df.isnull().sum())
    print("\nPreview:")
    print(clean_df.head())