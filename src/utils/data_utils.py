import pandas as pd
import json
from typing import Any, Dict, List


def flatten_nested_column(df: pd.DataFrame, column: str, prefix: str = None) -> pd.DataFrame:
    """
    Flatten a column containing dictionaries or lists
    VERY COMMON INTERVIEW QUESTION!

    Args:
        df: Input DataFrame
        column: Column name containing nested data
        prefix: Prefix for new column names

    Returns:
        DataFrame with flattened columns
    """
    if column not in df.columns:
        return df

    prefix = prefix or column

    # Check if the column contains dictionaries
    sample_value = df[column].dropna().iloc[0] if not df[column].dropna().empty else None

    if isinstance(sample_value, dict):
        # Flatten dictionary
        flattened = pd.json_normalize(df[column])
        flattened.columns = [f"{prefix}_{col}" for col in flattened.columns]

        # Combine with original DataFrame
        result = pd.concat([df.drop(column, axis=1), flattened], axis=1)
        return result

    elif isinstance(sample_value, list):
        # Handle lists - convert to JSON string
        df[column] = df[column].apply(lambda x: json.dumps(x) if isinstance(x, list) else x)
        return df

    else:
        return df


def convert_dict_columns_to_json(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convert all dictionary/list columns to JSON strings
    Useful when you need to preserve structure but can't store nested data
    """
    df_copy = df.copy()

    for col in df_copy.columns:
        sample = df_copy[col].dropna().iloc[0] if not df_copy[col].dropna().empty else None

        if isinstance(sample, (dict, list)):
            df_copy[col] = df_copy[col].apply(
                lambda x: json.dumps(x) if isinstance(x, (dict, list)) else x
            )

    return df_copy


def explode_nested_data(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """
    Explode a column containing lists into multiple rows
    Example: [1, 2, 3] becomes three separate rows
    """
    if column not in df.columns:
        return df

    return df.explode(column).reset_index(drop=True)


# Example usage scenarios for interviews:
def handle_json_api_response(df: pd.DataFrame) -> pd.DataFrame:
    """
    Common scenario: API returns nested JSON
    Example structure: {'user': {'name': 'John', 'email': 'john@example.com'}}
    """
    # Flatten all nested columns
    for col in df.columns:
        if df[col].apply(lambda x: isinstance(x, dict)).any():
            df = flatten_nested_column(df, col)

    return df