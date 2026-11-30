import os


os.environ.setdefault("DATABASE_URL", "sqlite:///./tmp-agent-tests.db")
os.environ.setdefault("MINIO_SECRET_KEY", "test-minio-secret")
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-test-jwt-secret-123")
os.environ.setdefault("OPENAI_API_KEY", "")
