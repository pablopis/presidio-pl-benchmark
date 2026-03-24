"""
Custom Presidio recognizer for Polish IBAN numbers.
Polish IBAN format: PL XX XXXX XXXX XXXX XXXX XXXX XXXX (28 chars)
  - "PL" country code
  - 2 check digits
  - 24 digits (8-digit bank code + 16-digit account number)
Supports both spaced and unspaced formats.
"""

from presidio_analyzer import RecognizerResult, LocalRecognizer
import re
from typing import List


class PolishIbanRecognizer(LocalRecognizer):
    """Recognizer for Polish IBAN bank account numbers."""

    EXPECTED_CONFIDENCE_LEVEL = 0.90

    # Match PL + 26 digits, with optional spaces every 4 digits
    IBAN_PATTERNS = [
        # With PL prefix (spaced): PL 61 1090 1014 0000 0712 1981 2874
        r"\bPL\s?\d{2}[\s]?\d{4}[\s]?\d{4}[\s]?\d{4}[\s]?\d{4}[\s]?\d{4}[\s]?\d{4}\b",
        # With PL prefix (no spaces): PL61109010140000071219812874
        r"\bPL\d{26}\b",
        # Without prefix but 26 digits (lower confidence): 61 1090 1014 0000 0712 1981 2874
        r"\b\d{2}[\s]\d{4}[\s]\d{4}[\s]\d{4}[\s]\d{4}[\s]\d{4}[\s]\d{4}\b",
    ]

    CONTEXT_WORDS = [
        "iban", "IBAN", "konto", "rachunek", "bankowy", "numer konta",
        "nr konta", "przelew", "bank account", "account number",
        "transfer to", "payment to",
    ]

    def __init__(
        self,
        supported_language: str = "pl",
        supported_entity: str = "PL_IBAN",
    ):
        self.supported_entity = supported_entity
        super().__init__(
            supported_entities=[supported_entity],
            supported_language=supported_language,
            name="Polish IBAN Recognizer",
        )

    def load(self) -> None:
        pass

    def analyze(
        self, text: str, entities: List[str], nlp_artifacts=None
    ) -> List[RecognizerResult]:
        results = []

        for i, pattern in enumerate(self.IBAN_PATTERNS):
            for match in re.finditer(pattern, text):
                candidate = match.group()
                normalized = candidate.replace(" ", "").upper()

                # Ensure it starts with PL for full validation
                if not normalized.startswith("PL"):
                    # Pattern 3 (no prefix) — lower base confidence
                    confidence = 0.60
                    normalized = "PL" + normalized
                else:
                    confidence = self.EXPECTED_CONFIDENCE_LEVEL

                if self._validate_iban_checksum(normalized):
                    # Boost if context words nearby
                    ctx_start = max(0, match.start() - 60)
                    ctx_end = min(len(text), match.end() + 30)
                    context = text[ctx_start:ctx_end].lower()

                    if any(w.lower() in context for w in self.CONTEXT_WORDS):
                        confidence = min(confidence + 0.08, 0.99)

                    results.append(
                        RecognizerResult(
                            entity_type=self.supported_entity,
                            start=match.start(),
                            end=match.end(),
                            score=confidence,
                        )
                    )
        return results

    @staticmethod
    def _validate_iban_checksum(iban: str) -> bool:
        """Validate IBAN using ISO 13616 mod-97 checksum."""
        iban = iban.replace(" ", "").upper()
        if len(iban) != 28 or not iban.startswith("PL"):
            return False

        # Move first 4 chars to end
        rearranged = iban[4:] + iban[:4]

        # Convert letters to numbers (A=10, B=11, ..., Z=35)
        numeric = ""
        for char in rearranged:
            if char.isdigit():
                numeric += char
            else:
                numeric += str(ord(char) - 55)

        # Mod 97 check
        return int(numeric) % 97 == 1
