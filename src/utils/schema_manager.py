from sqlalchemy import create_engine, inspect, MetaData, Table, Column, Integer, String, Float, DateTime, Text, text
from sqlalchemy.schema import CreateTable
import pandas as pd
from src.utils.logger import setup_logger

logger = setup_logger('SchemaManager')


class SchemaManager:
    """
    Manage database schema evolution
    CRITICAL for production data pipelines!
    """

    def __init__(self, connection_string: str):
        self.engine = create_engine(connection_string)
        self.inspector = inspect(self.engine)
        self.metadata = MetaData()

    def table_exists(self, table_name: str) -> bool:
        """Check if table exists"""
        return table_name in self.inspector.get_table_names()

    def get_table_columns(self, table_name: str) -> list:
        """Get list of columns in a table"""
        if not self.table_exists(table_name):
            return []
        return [col['name'] for col in self.inspector.get_columns(table_name)]

    def columns_match(self, table_name: str, expected_columns: list) -> bool:
        """Check if table columns match expected columns"""
        if not self.table_exists(table_name):
            return False

        existing_columns = set(self.get_table_columns(table_name))
        expected_columns_set = set(expected_columns)

        return existing_columns == expected_columns_set

    def get_missing_columns(self, table_name: str, expected_columns: list) -> list:
        """Get columns that are in expected but not in table"""
        existing = set(self.get_table_columns(table_name))
        expected = set(expected_columns)
        return list(expected - existing)

    def add_columns(self, table_name: str, columns: dict):
        """
        Add new columns to existing table
        columns: dict like {'column_name': 'VARCHAR(255)', 'age': 'INTEGER'}

        INTERVIEW GOLD: This is how you handle schema evolution!
        """
        if not self.table_exists(table_name):
            logger.error(f"Table {table_name} does not exist")
            return False

        try:
            with self.engine.begin() as conn:  # Use begin() for auto-commit
                for col_name, col_type in columns.items():
                    # Check if column already exists
                    if col_name not in self.get_table_columns(table_name):
                        alter_sql = f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}"
                        conn.execute(text(alter_sql))  # FIX: Wrap in text()
                        logger.info(f"✓ Added column {col_name} to {table_name}")
                    else:
                        logger.info(f"Column {col_name} already exists in {table_name}")
            return True
        except Exception as e:
            logger.error(f"Error adding columns: {e}")
            return False

    def recreate_table_if_schema_mismatch(self, table_name: str, df: pd.DataFrame) -> bool:
        """
        Compare DataFrame columns with table schema
        Recreate table if mismatch (for analytics/summary tables)

        WARNING: This drops the table! Only use for non-critical data.
        """
        df_columns = set(df.columns)

        if not self.table_exists(table_name):
            logger.info(f"Table {table_name} does not exist, will be created")
            return False

        table_columns = set(self.get_table_columns(table_name))

        if df_columns != table_columns:
            logger.warning(f"Schema mismatch for {table_name}")
            logger.warning(f"  Expected: {df_columns}")
            logger.warning(f"  Existing: {table_columns}")
            logger.warning(f"  Missing: {df_columns - table_columns}")
            logger.warning(f"  Extra: {table_columns - df_columns}")

            logger.info(f"Recreating table {table_name}...")
            self.drop_table(table_name)
            return True

        return False

    def drop_table(self, table_name: str):
        """Drop a table"""
        try:
            with self.engine.begin() as conn:
                conn.execute(text(f"DROP TABLE IF EXISTS {table_name}"))  # FIX: Wrap in text()
                logger.info(f"Dropped table {table_name}")
        except Exception as e:
            logger.error(f"Error dropping table: {e}")

    def backup_table(self, table_name: str, backup_name: str = None):
        """
        Create a backup of a table before schema changes
        PRODUCTION BEST PRACTICE!
        """
        if not self.table_exists(table_name):
            logger.warning(f"Table {table_name} does not exist, nothing to backup")
            return False

        backup_name = backup_name or f"{table_name}_backup_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}"

        try:
            with self.engine.begin() as conn:
                conn.execute(text(f"CREATE TABLE {backup_name} AS SELECT * FROM {table_name}"))  # FIX: Wrap in text()
                logger.info(f"✓ Created backup table: {backup_name}")
            return True
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return False

    def migrate_table_with_new_columns(self, table_name: str, df: pd.DataFrame,
                                       backup: bool = True):
        """
        Smart migration: adds new columns, preserves existing data
        PRODUCTION-READY approach!
        """
        if not self.table_exists(table_name):
            logger.info(f"Table {table_name} doesn't exist, will be created fresh")
            return False

        # Backup first
        if backup:
            backup_result = self.backup_table(table_name)
            if not backup_result:
                logger.warning("Backup failed, proceeding without backup...")

        # Get missing columns
        missing_cols = self.get_missing_columns(table_name, df.columns.tolist())

        if missing_cols:
            logger.info(f"Found {len(missing_cols)} new columns to add: {missing_cols}")

            # Map pandas dtypes to SQL types
            dtype_map = {
                'int64': 'INTEGER',
                'float64': 'REAL',
                'object': 'TEXT',
                'bool': 'INTEGER',
                'datetime64[ns]': 'TIMESTAMP',
                'category': 'TEXT'  # Added category type
            }

            columns_to_add = {}
            for col in missing_cols:
                pandas_dtype = str(df[col].dtype)
                sql_type = dtype_map.get(pandas_dtype, 'TEXT')
                columns_to_add[col] = sql_type

            return self.add_columns(table_name, columns_to_add)

        logger.info("No schema changes needed")
        return True


# Helper function for use in pipeline
def safe_load_with_schema_check(loader, df: pd.DataFrame, table_name: str,
                                connection_string: str, if_exists: str = 'append'):
    """
    Wrapper function to safely load data with schema checking
    USE THIS in production pipelines!
    """
    schema_manager = SchemaManager(connection_string)

    try:
        # Try normal load
        loader.load_to_database(df, table_name, if_exists=if_exists)
        logger.info(f"Successfully loaded data to {table_name}")
    except Exception as e:
        error_str = str(e).lower()
        if 'has no column' in error_str or 'no such column' in error_str or 'table' in error_str:
            logger.warning(f"Schema issue detected: {e}")

            # Check if it's a schema mismatch
            if schema_manager.table_exists(table_name):
                # Try to migrate (add missing columns)
                logger.info("Attempting to migrate schema...")
                migration_success = schema_manager.migrate_table_with_new_columns(table_name, df)

                if migration_success:
                    # Retry load after migration
                    try:
                        loader.load_to_database(df, table_name, if_exists=if_exists)
                        logger.info("✓ Successfully loaded after schema migration")
                        return
                    except Exception as retry_error:
                        logger.error(f"Load failed after migration: {retry_error}")

                # If migration fails, recreate table
                logger.warning("Migration failed, recreating table...")
                loader.load_to_database(df, table_name, if_exists='replace')
                logger.info("✓ Successfully loaded after table recreation")
            else:
                # Table doesn't exist, create it
                loader.load_to_database(df, table_name, if_exists='replace')
                logger.info("✓ Successfully created and loaded new table")
        else:
            raise