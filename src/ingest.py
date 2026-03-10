from pathlib import Path
import pandas as pd


REQUIRED_COLUMNS = [
    "Contact Name",
    "Organization",
    "Org Type",
    "Role",
    "Email",
    "Region",
    "Contact Status",
    "Relationship Depth",
]


def load_contacts(csv_path: str | Path) -> pd.DataFrame:
    """
    Load the raw contacts CSV and validate that required columns exist.
    """
    csv_path = Path(csv_path)

    if not csv_path.exists():
        raise FileNotFoundError(f"Input file not found: {csv_path}")

    df = pd.read_csv(csv_path)

    # Normalize headers by trimming whitespace
    df.columns = df.columns.str.strip()

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}\n"
            f"Found columns: {list(df.columns)}"
        )

    return df


def preview_dataframe(df: pd.DataFrame, n: int = 5) -> None:
    """
    Print a quick preview for debugging.
    """
    print("Columns:")
    print(df.columns)
    print("\nFirst rows:")
    print(df.head(n))
    print("\nShape:")
    print(df.shape)


if __name__ == "__main__":
    input_path = Path("data/raw/challenge_contacts.csv")

    df = load_contacts(input_path)
    preview_dataframe(df)