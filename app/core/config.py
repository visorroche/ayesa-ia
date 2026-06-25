from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # AWS (token com acesso ao Bedrock por enquanto)
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_session_token: str = ""
    aws_default_region: str = "us-east-1"
    aws_s3_bucket: str = ""

    # Bedrock
    bedrock_model_id: str = "eu.anthropic.claude-haiku-4-5-20251001-v1:0"

    # Langfuse (opcional)
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Worker
    pasta_local: str = ""               # raiz das amostras locais (ex: .../amostras)
    pasta_saida: str = "./resultados"   # onde o TxtSink grava os .txt
    pasta_instrucoes: str = "./instrucoes.json"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
