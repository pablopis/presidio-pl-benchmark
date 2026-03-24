"""
Custom Presidio recognizer for Polish phone numbers.
Formats:
  +48 XXX XXX XXX
  +48XXXXXXXXX
  48 XXX XXX XXX
  XXX XXX XXX (9 digits, mobile)
  XXX-XXX-XXX
"""

from presidio_analyzer import RecognizerResult, LocalRecognizer
import re
from typing import List


class PolishPhoneRecognizer(LocalRecognizer):
    """Recognizer for Polish phone numbers."""

    EXPECTED_CONFIDENCE_LEVEL = 0.75

    PHONE_PATTERNS = [
        # International format with +48
        r"\+48[\s\-]?\d{3}[\s\-]?\d{3}[\s\-]?\d{3}\b",
        # With 48 prefix (no +)
        r"\b48[\s\-]\d{3}[\s\-]?\d{3}[\s\-]?\d{3}\b",
        # 9-digit with spaces/dashes (mobile)
        r"\b[4-9]\d{2}[\s\-]\d{3}[\s\-]\d{3}\b",
    ]

    CONTEXT_WORDS = [
        "tel", "telefon", "phone", "mobile", "komórka",
        "nr tel", "numer telefonu", "zadzwoń", "call",
        "kontakt", "contact", "sms",
    ]

    def __init__(
        self,
        supported_language: str = "pl",
        supported_entity: str = "PL_PHONE",
    ):
        self.supported_entity = supported_entity
        super().__init__(
            supported_entities=[supported_entity],
            supported_language=supported_language,
            name="Polish Phone Number Recognizer",
        )

    def load(self) -> None:
        pass

    def analyze(
        self, text: str, entities: List[str], nlp_artifacts=None
    ) -> List[RecognizerResult]:
        results = []

        for pattern in self.PHONE_PATTERNS:
            for match in re.finditer(pattern, text):
                confidence = self.EXPECTED_CONFIDENCE_LEVEL

                ctx_start = max(0, match.start() - 50)
                ctx_end = min(len(text), match.end() + 20)
                context = text[ctx_start:ctx_end].lower()

                if any(w.lower() in context for w in self.CONTEXT_WORDS):
                    confidence = min(confidence + 0.15, 0.95)

                results.append(
                    RecognizerResult(
                        entity_type=self.supported_entity,
                        start=match.start(),
                        end=match.end(),
                        score=confidence,
                    )
                )
        return results
