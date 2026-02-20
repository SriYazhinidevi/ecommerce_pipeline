import pandas as pd
from typing import List, Dict, Callable
from src.utils.logger import setup_logger

logger = setup_logger('DataValidator')


class DataValidator:
    """Validate data quality - CRITICAL for interviews!"""

    def __init__(self, df: pd.DataFrame):
        self.df = df
        self.validation_results = []

    def validate_required_columns(self, required_columns: List[str]) -> bool:
        """Check if required columns exist"""
        missing = set(required_columns) - set(self.df.columns)
        if missing:
            msg = f"Missing required columns: {missing}"
            logger.error(msg)
            self.validation_results.append(('FAIL', msg))
            return False

        logger.info("All required columns present")
        self.validation_results.append(('PASS', 'Required columns check'))
        return True

    def validate_no_nulls(self, columns: List[str]) -> bool:
        """Validate specific columns have no null values"""
        for column in columns:
            null_count = self.df[column].isna().sum()
            if null_count > 0:
                msg = f"Column {column} has {null_count} null values"
                logger.error(msg)
                self.validation_results.append(('FAIL', msg))
                return False

        logger.info("No null values in critical columns")
        self.validation_results.append(('PASS', 'Null check'))
        return True

    def validate_data_types(self, dtype_map: Dict[str, type]) -> bool:
        """Validate column data types"""
        for column, expected_type in dtype_map.items():
            if column not in self.df.columns:
                continue

            if not pd.api.types.is_dtype_equal(self.df[column].dtype, expected_type):
                msg = f"Column {column} has incorrect type: {self.df[column].dtype}"
                logger.error(msg)
                self.validation_results.append(('FAIL', msg))
                return False

        logger.info("Data types validated")
        self.validation_results.append(('PASS', 'Data type check'))
        return True

    def validate_uniqueness(self, columns: List[str]) -> bool:
        """Check if specified columns have unique values"""
        for column in columns:
            duplicates = self.df[column].duplicated().sum()
            if duplicates > 0:
                msg = f"Column {column} has {duplicates} duplicate values"
                logger.error(msg)
                self.validation_results.append(('FAIL', msg))
                return False

        logger.info("Uniqueness validated")
        self.validation_results.append(('PASS', 'Uniqueness check'))
        return True

    def validate_range(self, column: str, min_val: float, max_val: float) -> bool:
        """Validate numeric column is within range"""
        out_of_range = self.df[
            (self.df[column] < min_val) | (self.df[column] > max_val)
            ]

        if len(out_of_range) > 0:
            msg = f"Column {column} has {len(out_of_range)} values out of range [{min_val}, {max_val}]"
            logger.error(msg)
            self.validation_results.append(('FAIL', msg))
            return False

        logger.info(f"Range validation passed for {column}")
        self.validation_results.append(('PASS', f'Range check: {column}'))
        return True

    def validate_custom(self, name: str, validation_func: Callable[[pd.DataFrame], bool]) -> bool:
        """Run custom validation function"""
        try:
            result = validation_func(self.df)
            if result:
                logger.info(f"Custom validation '{name}' passed")
                self.validation_results.append(('PASS', name))
            else:
                logger.error(f"Custom validation '{name}' failed")
                self.validation_results.append(('FAIL', name))
            return result
        except Exception as e:
            logger.error(f"Error in custom validation '{name}': {e}")
            self.validation_results.append(('ERROR', f'{name}: {e}'))
            return False

    def get_validation_report(self) -> pd.DataFrame:
        """Generate validation report"""
        return pd.DataFrame(self.validation_results, columns=['Status', 'Check'])

    def all_validations_passed(self) -> bool:
        """Check if all validations passed"""
        return all(status == 'PASS' for status, _ in self.validation_results)