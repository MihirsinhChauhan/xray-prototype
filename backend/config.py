import os
from dataclasses import dataclass

@dataclass
class BackendConfig:
    """Configuration for X-Ray backend."""
    database_path: str = "xray.db"
    host: str = "0.0.0.0"
    port: int = 8000
    api_key: str | None = None  # Simple auth if needed
    
    @classmethod
    def from_env(cls) -> "BackendConfig":
        return cls(
            database_path=os.getenv("XRAY_DB_PATH", "xray.db"),
            host=os.getenv("XRAY_HOST", "0.0.0.0"),
            port=int(os.getenv("XRAY_PORT", "8000")),
            api_key=os.getenv("XRAY_API_KEY")
        )

