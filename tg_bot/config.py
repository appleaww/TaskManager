from pydantic_settings import BaseSettings
class Settings(BaseSettings):
    auth_url: str
    bot_token: str
    backend_url: str
    logging_level : str
    class Config:
        env_file = None

settings = Settings()