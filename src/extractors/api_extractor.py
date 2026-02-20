import requests
import pandas as pd
from typing import Dict, List, Optional
import time
from src.utils.logger import setup_logger

logger = setup_logger('APIExtractor')


class APIExtractor:
    """Extract data from REST APIs with retry logic"""

    def __init__(self, base_url: str, timeout: int = 30, max_retries: int = 3):
        self.base_url = base_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()

    def extract(self, endpoint: str, params: Optional[Dict] = None) -> List[Dict]:
        """
        Extract data from API endpoint with retry logic

        Args:
            endpoint: API endpoint path
            params: Query parameters

        Returns:
            List of dictionaries containing the data
        """
        url = f"{self.base_url}{endpoint}"

        for attempt in range(self.max_retries):
            try:
                logger.info(f"Fetching data from {url} (Attempt {attempt + 1})")
                response = self.session.get(url, params=params, timeout=self.timeout)
                response.raise_for_status()

                data = response.json()
                logger.info(f"Successfully fetched {len(data) if isinstance(data, list) else 1} records")
                return data

            except requests.exceptions.RequestException as e:
                logger.error(f"Error fetching data: {e}")
                if attempt < self.max_retries - 1:
                    wait_time = 2 ** attempt  # Exponential backoff
                    logger.info(f"Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                else:
                    logger.error("Max retries reached. Extraction failed.")
                    raise

    def extract_to_dataframe(self, endpoint: str, params: Optional[Dict] = None) -> pd.DataFrame:
        """Extract data and convert to DataFrame"""
        data = self.extract(endpoint, params)
        return pd.DataFrame(data)

    def extract_paginated(self, endpoint: str, limit_per_page: int = 100) -> pd.DataFrame:
        """Extract paginated data (interview question!)"""
        all_data = []
        page = 1

        while True:
            params = {'page': page, 'limit': limit_per_page}
            data = self.extract(endpoint, params)

            if not data:
                break

            all_data.extend(data)
            logger.info(f"Extracted page {page}: {len(data)} records")

            if len(data) < limit_per_page:
                break

            page += 1

        return pd.DataFrame(all_data)