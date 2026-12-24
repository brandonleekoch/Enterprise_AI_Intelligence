import os
from typing import Literal

from intelligence.core.contracts import Contract


class Settings(Contract):
    log_level: Literal["INFO", "WARNING", "ERROR"] = "INFO"

    @classmethod
    def load(cls) -> "Settings":
        return cls.model_validate({"log_level": os.getenv("EAI_LOG_LEVEL", "INFO")})
