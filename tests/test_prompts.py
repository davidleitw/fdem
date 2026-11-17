"""Prompt texts are part of the released models: each model must be called with the exact prompt it was trained on.

Run from the repository root: python -m pytest tests
A new model needs a new prompt version with its own hash here; never edit an existing entry.
"""

import hashlib
import json
import unittest

from fdem import extract

FROZEN = {
    "general-v7-en": "5ffdbddf993f830a11a66827aa67ffe66c6f3e02afcc9f53aee97d4e8a419809",
    "general-v8-en": "1f21e41144b12ba6180a1dd2c2a90a884bc6158839e803fd9ab6dab34db90e48",
}


class FrozenPrompts(unittest.TestCase):
    def test_every_version_is_registered_and_unchanged(self):
        self.assertEqual(set(extract.PROMPTS), set(FROZEN))
        for name, prompt in extract.PROMPTS.items():
            digest = hashlib.sha256(json.dumps(prompt, ensure_ascii=False).encode()).hexdigest()
            self.assertEqual(digest, FROZEN[name], f"prompt {name} changed; add a new version instead")


if __name__ == "__main__":
    unittest.main()
