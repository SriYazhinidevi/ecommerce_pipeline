import pandas as pd
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, String, Float, DateTime, inspect
from sqlalchemy.dialects.postgresql import insert
from typing import List, Dict
import os
from datetime import datetime
from src.utils.logger import setup_logger

logger = setup_logger('DataLoader')


class DataLoader:
    """Load data to various destinations"""

    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self.engine = create_engine(connection_string)
        self.metadata = MetaData()

    def load_to_database(self, df: pd.DataFrame, table_name: str,
                         if_exists: str = 'append', index: bool = False) -> int:
        """
        Load DataFrame to database table

        Args:
            df: DataFrame to load
            table_name: Target table name
            if_exists: 'fail', 'replace', or 'append'
            index: Whether to write DataFrame index

        Returns:
            Number of rows loaded
        """
        try:
            logger.info(f"Loading {len(df)} rows to table {table_name}")
            df.to_sql(table_name, self.engine, if_exists=if_exists, index=index)
            logger.info(f"Successfully loaded {len(df)} rows to {table_name}")
            return len(df)
        except Exception as e:
            logger.error(f"Error loading data to {table_name}: {e}")
            raise

    def upsert_data(self, df: pd.DataFrame, table_name: str,
                    primary_keys: List[str]) -> int:
        """
        Upsert (INSERT or UPDATE) data - IMPORTANT INTERVIEW CONCEPT!

        Args:
            df: DataFrame to upsert
            table_name: Target table
            primary_keys: Columns that form primary key

        Returns:
            Number of rows affected
        """
        try:
            logger.info(f"Upserting {len(df)} rows to {table_name}")

            # Convert DataFrame to list of dicts
            records = df.to_dict('records')

            with self.engine.begin() as conn:
                # For PostgreSQL, use ON CONFLICT
                # For SQLite, use INSERT OR REPLACE

                if 'postgresql' in self.connection_string:
                    stmt = insert(Table(table_name, self.metadata, autoload_with=self.engine))
                    update_dict = {
                        c.name: c for c in stmt.excluded
                        if c.name not in primary_keys
                    }
                    stmt = stmt.on_conflict_do_update(
                        index_elements=primary_keys,
                        set_=update_dict
                    )
                    conn.execute(stmt, records)
                else:
                    # For SQLite, use replace
                    df.to_sql(table_name, conn, if_exists='replace', index=False)

            logger.info(f"Successfully upserted {len(df)} rows")
            return len(df)

        except Exception as e:
            logger.error(f"Error during upsert: {e}")
            raise

    def load_in_batches(self, df: pd.DataFrame, table_name: str,
                        batch_size: int = 1000) -> int:
        """
        Load data in batches - prevents memory issues
        CRITICAL for large datasets!
        """
        total_rows = len(df)
        rows_loaded = 0

        logger.info(f"Loading {total_rows} rows in batches of {batch_size}")

        for i in range(0, total_rows, batch_size):
            batch = df.iloc[i:i + batch_size]
            try:
                batch.to_sql(table_name, self.engine, if_exists='append', index=False)
                rows_loaded += len(batch)
                logger.info(f"Loaded batch {i // batch_size + 1}: {rows_loaded}/{total_rows} rows")
            except Exception as e:
                logger.error(f"Error loading batch at index {i}: {e}")
                raise

        logger.info(f"Completed loading {rows_loaded} rows")
        return rows_loaded

    def load_to_csv(self, df: pd.DataFrame, file_path: str,
                    append: bool = False) -> str:
        """Export DataFrame to CSV"""
        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            mode = 'a' if append else 'w'
            header = not append

            df.to_csv(file_path, mode=mode, header=header, index=False)
            logger.info(f"Exported {len(df)} rows to {file_path}")
            return file_path
        except Exception as e:
            logger.error(f"Error exporting to CSV: {e}")
            raise

    def load_to_parquet(self, df: pd.DataFrame, file_path: str,
                        compression: str = 'snappy') -> str:
        """
        Export to Parquet format - efficient columnar storage
        Good interview topic!
        """
        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            df.to_parquet(file_path, compression=compression, index=False)
            logger.info(f"Exported {len(df)} rows to Parquet: {file_path}")
            return file_path
        except Exception as e:
            logger.error(f"Error exporting to Parquet: {e}")
            raise

    def create_table_from_dataframe(self, df: pd.DataFrame, table_name: str) -> bool:
        """Create database table from DataFrame schema"""
        try:
            df.head(0).to_sql(table_name, self.engine, if_exists='replace', index=False)
            logger.info(f"Created table {table_name} with schema from DataFrame")
            return True
        except Exception as e:
            logger.error(f"Error creating table: {e}")
            return False

    def table_exists(self, table_name: str) -> bool:
        """Check if table exists in database"""
        inspector = inspect(self.engine)
        return table_name in inspector.get_table_names()