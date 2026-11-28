"""FDEM: field-level structured extraction from documents and page images with a fine-tuned small model."""

from typing import TYPE_CHECKING

__all__ = ["Extractor", "ExtractionError", "fields_from_json_schema", "fields_from_pydantic"]

if TYPE_CHECKING:
    from fdem.schema import fields_from_json_schema, fields_from_pydantic
    from fdem.serve import ExtractionError, Extractor


def __getattr__(name):
    # Keep `import fdem` light and `python -m fdem.serve` free of import-order warnings.
    if name in __all__:
        if name in ("fields_from_json_schema", "fields_from_pydantic"):
            from fdem.schema import fields_from_json_schema, fields_from_pydantic

            return {"fields_from_json_schema": fields_from_json_schema,
                    "fields_from_pydantic": fields_from_pydantic}[name]
        from fdem.serve import Extractor, ExtractionError

        return {"Extractor": Extractor, "ExtractionError": ExtractionError}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
