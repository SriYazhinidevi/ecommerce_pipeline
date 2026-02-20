import yaml
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    def __init__(self, config_path='config.yaml'):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

    def get(self, key, default=None):
        return self.config.get(key, default)

    @property
    def db_url(self):
        return os.getenv('DATABASE_URL', self.config.get('database', {}).get('url'))