import pandas as pd
import numpy as np
from typing import List, Dict, Optional
from src.utils.logger import setup_logger

logger = setup_logger('DataCleaner')


class DataCleaner:
    """Clean and transform data"""

    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
        self.original_shape = df.shape
        logger.info(f"Initialized cleaner with {self.original_shape[0]} rows, {self.original_shape[1]} columns")

    def remove_duplicates(self, subset: Optional[List[str]] = None, keep: str = 'first') -> 'DataCleaner':
        """Remove duplicate rows"""
        before = len(self.df)
        self.df = self.df.drop_duplicates(subset=subset, keep=keep)
        after = len(self.df)
        logger.info(f"Removed {before - after} duplicate rows")
        return self

    def handle_missing_values(self, strategy: Dict[str, any]) -> 'DataCleaner':
        """
        Handle missing values with different strategies

        Args:
            strategy: Dict mapping column names to strategy
                     e.g., {'age': 'mean', 'name': 'Unknown', 'score': 'median'}
        """
        for column, method in strategy.items():
            if column not in self.df.columns:
                logger.warning(f"Column {column} not found")
                continue

            missing_count = self.df[column].isna().sum()

            if missing_count == 0:
                logger.info(f"No missing values in {column}")
                continue

            # FIX: Use proper assignment instead of inplace
            if method == 'drop':
                self.df = self.df.dropna(subset=[column])
            elif method == 'mean':
                self.df[column] = self.df[column].fillna(self.df[column].mean())
            elif method == 'median':
                self.df[column] = self.df[column].fillna(self.df[column].median())
            elif method == 'mode':
                self.df[column] = self.df[column].fillna(self.df[column].mode()[0])
            elif method == 'ffill':  # Forward fill
                self.df[column] = self.df[column].fillna(method='ffill')
            elif method == 'bfill':  # Backward fill
                self.df[column] = self.df[column].fillna(method='bfill')
            else:
                # Fill with specific value
                self.df[column] = self.df[column].fillna(method)

            logger.info(f"Handled {missing_count} missing values in {column} using {method}")

        return self

    def convert_datatypes(self, dtype_map: Dict[str, str]) -> 'DataCleaner':
        """Convert column datatypes"""
        for column, dtype in dtype_map.items():
            try:
                self.df[column] = self.df[column].astype(dtype)
                logger.info(f"Converted {column} to {dtype}")
            except Exception as e:
                logger.error(f"Error converting {column} to {dtype}: {e}")
        return self

    def remove_outliers(self, column: str, method: str = 'iqr', threshold: float = 1.5) -> 'DataCleaner':
        """
        Remove outliers using IQR or Z-score method
        Common interview question!
        """
        before = len(self.df)

        if method == 'iqr':
            Q1 = self.df[column].quantile(0.25)
            Q3 = self.df[column].quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - threshold * IQR
            upper_bound = Q3 + threshold * IQR
            self.df = self.df[
                (self.df[column] >= lower_bound) &
                (self.df[column] <= upper_bound)
                ]

        elif method == 'zscore':
            from scipy import stats
            z_scores = np.abs(stats.zscore(self.df[column].dropna()))
            self.df = self.df[(z_scores < threshold)]

        after = len(self.df)
        logger.info(f"Removed {before - after} outliers from {column}")
        return self

    def standardize_text(self, columns: List[str]) -> 'DataCleaner':
        """Standardize text columns"""
        for column in columns:
            if column in self.df.columns:
                self.df[column] = (
                    self.df[column]
                    .astype(str)
                    .str.strip()
                    .str.lower()
                    .str.replace(r'\s+', ' ', regex=True)
                )
                logger.info(f"Standardized text in {column}")
        return self

    def create_date_features(self, date_column: str) -> 'DataCleaner':
        """
        Extract date features (year, month, day, etc.)
        Very useful for analytics!
        """
        self.df[date_column] = pd.to_datetime(self.df[date_column], errors='coerce')

        self.df[f'{date_column}_year'] = self.df[date_column].dt.year
        self.df[f'{date_column}_month'] = self.df[date_column].dt.month
        self.df[f'{date_column}_day'] = self.df[date_column].dt.day
        self.df[f'{date_column}_dayofweek'] = self.df[date_column].dt.dayofweek
        self.df[f'{date_column}_quarter'] = self.df[date_column].dt.quarter

        logger.info(f"Created date features from {date_column}")
        return self

    def apply_custom_transformation(self, func, column: str, new_column: Optional[str] = None):
        """Apply custom transformation function"""
        target_column = new_column if new_column else column
        self.df[target_column] = self.df[column].apply(func)
        logger.info(f"Applied custom transformation to {column}")
        return self

    def get_cleaned_data(self) -> pd.DataFrame:
        """Return cleaned DataFrame"""
        final_shape = self.df.shape
        logger.info(f"Cleaning complete: {self.original_shape} -> {final_shape}")
        return self.df


# ADVANCED: Method chaining example (interview gold!)
def clean_ecommerce_data(df: pd.DataFrame) -> pd.DataFrame:
    """Example pipeline using method chaining"""
    return (
        DataCleaner(df)
        .remove_duplicates(subset=['id'])
        .handle_missing_values({
            'price': 'median',
            'description': 'Unknown',
            'rating': 'mean'
        })
        .convert_datatypes({
            'price': 'float',
            'quantity': 'int'
        })
        .standardize_text(['category', 'title'])
        .get_cleaned_data()
    )