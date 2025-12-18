from pydantic_settings import BaseSettings
class Settings(BaseSettings):
    port: int
    host: str = "0.0.0.0"
    api_ai_key:str
    logging_level: str
    class Config:
        env_file = None

settings = Settings()