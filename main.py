import pandas as pd
from datetime import datetime
import os
from src.extractors.api_extractor import APIExtractor
from src.extractors.csv_extractor import CSVExtractor
from src.extractors.db_extractor import DBExtractor
from src.transformers.data_cleaner import DataCleaner
from src.transformers.data_validator import DataValidator
from src.loaders.data_loader import DataLoader
from src.utils.config import Config
from src.utils.logger import setup_logger
from src.utils.schema_manager import SchemaManager, safe_load_with_schema_check

logger = setup_logger('ETLPipeline')


class EcommercePipeline:
    """Main ETL Pipeline orchestrator"""

    def __init__(self, config_path='config.yaml'):
        self.config = Config(config_path)
        self.api_extractor = APIExtractor(
            base_url=self.config.get('api', {}).get('base_url')
        )
        self.csv_extractor = CSVExtractor(
            data_dir=self.config.get('file_paths', {}).get('raw_data')
        )
        self.db_loader = DataLoader(
            connection_string=self.config.db_url
        )
        self.schema_manager = SchemaManager(self.config.db_url)
        self.run_timestamp = datetime.now()

    def extract_products(self) -> pd.DataFrame:
        """Extract product data from API"""
        logger.info("=" * 50)
        logger.info("EXTRACTION PHASE: Products")
        logger.info("=" * 50)

        try:
            endpoint = self.config.get('api', {}).get('endpoints', {}).get('products')
            df = self.api_extractor.extract_to_dataframe(endpoint)
            logger.info(f"Extracted {len(df)} products")
            return df
        except Exception as e:
            logger.error(f"Failed to extract products: {e}")
            return pd.DataFrame()

    def transform_products(self, df: pd.DataFrame) -> pd.DataFrame:
        """Transform and clean product data"""
        logger.info("=" * 50)
        logger.info("TRANSFORMATION PHASE: Products")
        logger.info("=" * 50)

        if df.empty:
            logger.warning("Empty DataFrame, skipping transformation")
            return df

        # Flatten nested 'rating' dictionary
        if 'rating' in df.columns:
            if isinstance(df['rating'].iloc[0], dict):
                df['rating_rate'] = df['rating'].apply(
                    lambda x: x.get('rate') if isinstance(x, dict) else None
                )
                df['rating_count'] = df['rating'].apply(
                    lambda x: x.get('count') if isinstance(x, dict) else None
                )
                df = df.drop('rating', axis=1)
                logger.info("✓ Flattened nested rating dictionary")

        # Clean data
        cleaner = DataCleaner(df)
        cleaned_df = (
            cleaner
            .remove_duplicates(subset=['id'])
            .handle_missing_values({
                'price': 'median',
                'description': 'No description',
                'category': 'Uncategorized',
                'rating_rate': 'mean',
                'rating_count': 0
            })
            .standardize_text(['title', 'category', 'description'])
            .get_cleaned_data()
        )

        # Add derived columns
        cleaned_df['price_category'] = pd.cut(
            cleaned_df['price'],
            bins=[0, 20, 50, 100, float('inf')],
            labels=['Budget', 'Mid-range', 'Premium', 'Luxury']
        )

        # Calculate popularity score
        if 'rating_rate' in cleaned_df.columns and 'rating_count' in cleaned_df.columns:
            max_count = cleaned_df['rating_count'].max()
            if max_count > 0:
                cleaned_df['popularity_score'] = (
                        cleaned_df['rating_rate'] * 0.7 +
                        (cleaned_df['rating_count'] / max_count) * 100 * 0.3
                )
            else:
                cleaned_df['popularity_score'] = cleaned_df['rating_rate'] * 0.7

        cleaned_df['extraction_timestamp'] = self.run_timestamp

        # Validate
        validator = DataValidator(cleaned_df)
        validator.validate_required_columns(['id', 'title', 'price', 'category'])
        validator.validate_no_nulls(['id'])
        validator.validate_uniqueness(['id'])
        validator.validate_range('price', 0, 10000)

        if not validator.all_validations_passed():
            logger.error("Data validation failed!")
            print(validator.get_validation_report())
            raise ValueError("Data quality checks failed")

        logger.info("✓ Data validation passed")
        return cleaned_df

    def load_products(self, df: pd.DataFrame) -> bool:
        """Load product data to database"""
        logger.info("=" * 50)
        logger.info("LOADING PHASE: Products")
        logger.info("=" * 50)

        if df.empty:
            logger.warning("Empty DataFrame, skipping load")
            return False

        try:
            # Use safe load with schema checking
            safe_load_with_schema_check(
                self.db_loader, df, 'products',
                self.config.db_url, if_exists='replace'
            )

            # Also save to Parquet for backup
            parquet_path = f"data/processed/products_{datetime.now().strftime('%Y%m%d')}.parquet"
            self.db_loader.load_to_parquet(df, parquet_path)

            logger.info("✓ Data loaded successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to load data: {e}")
            raise

    def generate_analytics(self):
        """Generate analytics from loaded data"""
        logger.info("=" * 50)
        logger.info("ANALYTICS PHASE")
        logger.info("=" * 50)

        try:
            db_extractor = DBExtractor(self.config.db_url)
            df = db_extractor.extract_table('products')

            if df.empty:
                logger.warning("No data in products table")
                return {}

            # Analytics
            analytics = {
                'total_products': len(df),
                'average_price': round(df['price'].mean(), 2),
                'median_price': round(df['price'].median(), 2),
                'categories': df['category'].nunique(),
                'price_range': f"${df['price'].min():.2f} - ${df['price'].max():.2f}",
                'top_category': df['category'].mode()[0] if not df.empty else 'N/A',
                'avg_rating': round(df['rating_rate'].mean(), 2) if 'rating_rate' in df.columns else None,
                'most_popular_product': df.nlargest(1, 'popularity_score')['title'].iloc[
                    0] if 'popularity_score' in df.columns else 'N/A'
            }

            logger.info("📊 ANALYTICS RESULTS:")
            logger.info("-" * 50)
            for key, value in analytics.items():
                logger.info(f"  {key.replace('_', ' ').title()}: {value}")
            logger.info("-" * 50)

            # Save analytics with schema management
            analytics_df = pd.DataFrame([analytics])
            analytics_df['run_date'] = self.run_timestamp

            # Use safe load - handles schema changes automatically
            safe_load_with_schema_check(
                self.db_loader, analytics_df, 'analytics',
                self.config.db_url, if_exists='append'
            )

            return analytics
        except Exception as e:
            logger.error(f"Error generating analytics: {e}")
            raise

    def run(self):
        """Run the complete ETL pipeline"""
        logger.info("🚀 Starting E-commerce ETL Pipeline")
        logger.info(f"Run timestamp: {self.run_timestamp}")

        try:
            # ETL Process
            products_df = self.extract_products()

            if not products_df.empty:
                transformed_df = self.transform_products(products_df)
                self.load_products(transformed_df)
                self.generate_analytics()
            else:
                logger.error("No data extracted, pipeline aborted")

            logger.info("=" * 50)
            logger.info("✅ Pipeline completed successfully!")
            logger.info("=" * 50)

        except Exception as e:
            logger.error(f"❌ Pipeline failed: {e}")
            raise


def main():
    """Entry point"""
    pipeline = EcommercePipeline()
    pipeline.run()


if __name__ == "__main__":
    main()