import pandas as pd
from sqlalchemy import create_engine, text
from typing import Optional, List
from contextlib import contextmanager
from src.utils.logger import setup_logger

logger = setup_logger('DBExtractor')


class DBExtractor:
    """Extract data from databases"""

    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self.engine = create_engine(connection_string)

    @contextmanager
    def get_connection(self):
        """Context manager for database connections (interview concept!)"""
        conn = self.engine.connect()
        try:
            yield conn
        finally:
            conn.close()
            logger.debug("Database connection closed")

    def extract_query(self, query: str, params: Optional[dict] = None) -> pd.DataFrame:
        """Execute SQL query and return DataFrame"""
        try:
            logger.info(f"Executing query: {query[:100]}...")
            with self.get_connection() as conn:
                df = pd.read_sql_query(text(query), conn, params=params)
            logger.info(f"Query returned {len(df)} rows")
            return df
        except Exception as e:
            logger.error(f"Error executing query: {e}")
            raise

    def extract_table(self, table_name: str, columns: Optional[List[str]] = None) -> pd.DataFrame:
        """Extract entire table or specific columns"""
        cols = ", ".join(columns) if columns else "*"
        query = f"SELECT {cols} FROM {table_name}"
        return self.extract_query(query)

    def extract_incremental(self, table_name: str, timestamp_column: str,
                            last_extracted: str) -> pd.DataFrame:
        """
        Incremental extraction - only new/updated records
        Very common interview question!
        """
        query = f"""
            SELECT * FROM {table_name}
            WHERE {timestamp_column} > :last_extracted
            ORDER BY {timestamp_column}
        """
        params = {'last_extracted': last_extracted}
        return self.extract_query(query, params)