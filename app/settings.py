'''
Configuration settings for linkedin-scraper
'''

__all__ = ["settings"]

from pathlib import Path
import dotenv
from pydantic_settings import BaseSettings
import colorama
from colorama import Fore, Style, Back

# Load environment variables from .env file
dotenv.load_dotenv()

# Initialize Colorama to ensure compatibility accross different platforms
colorama.init()

# Define the configuration settings
class Settings(BaseSettings):
    '''
    Application settings
    '''
    # Database Settings
    database_host: str = "localhost" # By default set to localhost
    database_port: int = 5432 # Default Postgres port
    database_name: str = "linkedin"
    database_user: str = "postgres" # Default user config
    database_password: str


    # Scraping settings
    scrapeops_api_key: str # For valid user agents
    proxy_source_file: str
    rapid_api_key: str # For fallback apis'
    apyflux_api_key: str # For fallback apis'


    # Logging settings
    log_level: str = "INFO"
    log_file: str = r"worker.log"


    # Environment settings
    debug: bool = True
    environment: str = "development"

    # Github Personal Access Token
    github_token: str

    # Proxy Settings
    proxy_username: str
    proxy_password: str

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    
    def __repr__(self):
        return f'''
        SETTINGS :-
        DATABASE SETTINGS :-
        host = {settings.database_host}
        port = {settings.database_port}
        user = {settings.database_user}
        password = {settings.database_password}
       \n\n
        SCRAPING SETTINGS :-
        scrapeops_api_key = {settings.scrapeops_api_key}
        proxy_source_file = {settings.proxy_source_file}
        rapid_api_key = {settings.rapid_api_key}
        \n\n
        ENVIRONMENT SETTINGS :-
        debug = {settings.debug}
        environment = {settings.environment}
        \n\n
        PROXY SETTINGS :-
        proxy_username = {settings.proxy_username}
        proxy_password = {settings.proxy_password}
        \n\n
    '''
    @property
    def db_url(self) -> str:
        '''
        Get the database url dynamically. Ensure that the database is pre-existing.
        '''
        db_url = f"postgresql://{self.database_user}:{self.database_password}@{self.database_host}:{self.database_port}/{self.database_name}"
        return db_url
    
    # Pydantic class config
    class config:
        env_file = ".env"
        case_sensetive = False

# __main__ segment
settings = Settings()