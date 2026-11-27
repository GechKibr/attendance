# Import pydantic eagerly, before anything can import PySide6.
#
# pydantic loads many submodules lazily. If PySide6 (shiboken) is imported
# first, its import hook inspects pydantic modules while they are only
# partially initialised and fails with:
#   ImportError: cannot import name 'import_string' from partially
#   initialized module 'pydantic._internal._validators'
# Importing these names here forces pydantic to finish loading first.
from pydantic import (  # noqa: F401
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict  # noqa: F401
