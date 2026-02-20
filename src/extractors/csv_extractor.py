import pandas as pd
import glob
import os
from typing import List, Optional
from src.utils.logger import setup_logger

logger = setup_logger('CSVExtractor')


class CSVExtractor:
    """Extract data from CSV files"""

    def __init__(self, data_dir: str):
        self.data_dir = data_dir

    def extract_single(self, file_path: str, **kwargs) -> pd.DataFrame:
        """Extract single CSV file"""
        try:
            logger.info(f"Reading CSV: {file_path}")
            df = pd.read_csv(file_path, **kwargs)
            logger.info(f"Loaded {len(df)} rows from {file_path}")
            return df
        except Exception as e:
            logger.error(f"Error reading {file_path}: {e}")
            raise

    def extract_multiple(self, pattern: str = "*.csv") -> pd.DataFrame:
        """
        Extract and combine multiple CSV files (common interview question!)

        Args:
            pattern: Glob pattern for files to extract

        Returns:
            Combined DataFrame
        """
        file_pattern = os.path.join(self.data_dir, pattern)
        files = glob.glob(file_pattern)

        if not files:
            logger.warning(f"No files found matching {file_pattern}")
            return pd.DataFrame()

        logger.info(f"Found {len(files)} files to process")

        dfs = []
        for file in files:
            try:
                df = pd.read_csv(file)
                df['source_file'] = os.path.basename(file)
                dfs.append(df)
                logger.info(f"Processed {file}: {len(df)} rows")
            except Exception as e:
                logger.error(f"Error processing {file}: {e}")
                continue

        if not dfs:
            return pd.DataFrame()

        combined_df = pd.concat(dfs, ignore_index=True)
        logger.info(f"Combined total: {len(combined_df)} rows")
        return combined_df

    def extract_with_chunking(self, file_path: str, chunk_size: int = 10000):
        """
        Extract large files in chunks (memory efficient - important!)
        Generator pattern - interview favorite!
        """
        logger.info(f"Reading {file_path} in chunks of {chunk_size}")

        for i, chunk in enumerate(pd.read_csv(file_path, chunksize=chunk_size)):
            logger.debug(f"Processing chunk {i + 1}: {len(chunk)} rows")
            yield chunk