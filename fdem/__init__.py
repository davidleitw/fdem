"""FDEM: field-level structured extraction from documents and page images with a fine-tuned small model."""

__all__ = ["Extractor", "ExtractionError"]


def __getattr__(name):
    # Keep `import fdem` light and `python -m fdem.serve` free of import-order warnings.
    if name in __all__:
        from fdem.serve import Extractor, ExtractionError

        return {"Extractor": Extractor, "ExtractionError": ExtractionError}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
