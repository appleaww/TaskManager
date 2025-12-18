from pydantic_settings import BaseSettings
class Settings(BaseSettings):
    port: int
    database_url: str
    host: str = "0.0.0.0"
    secret_key: str
    logging_level:str
    class Config:
        env_file = None

settings = Settings()