"""
Custom Presidio recognizer for Polish PESEL numbers.
PESEL = 11-digit national ID with checksum validation.
Format: YYMMDDZZZXQ where:
  YYMMDD = date of birth (with month offset for century)
  ZZZ = serial number
  X = sex digit (even=female, odd=male)
  Q = checksum digit
"""

from presidio_analyzer import Pattern, PatternRecognizer, RecognizerResult
from presidio_analyzer import LocalRecognizer
import re
from typing import List, Optional


class PeselRecognizer(LocalRecognizer):
    """Recognizer for Polish PESEL national identification numbers."""

    EXPECTED_CONFIDENCE_LEVEL = 0.85
    PESEL_REGEX = r"\b\d{11}\b"
    PESEL_WEIGHTS = [1, 3, 7, 9, 1, 3, 7, 9, 1, 3]

    # Context words that boost confidence
    CONTEXT_WORDS = [
        "pesel", "PESEL", "nr pesel", "numer pesel",
        "identyfikacyjny", "dowód", "osobisty",
        "personal id", "national id", "identification number",
    ]

    def __init__(
        self,
        supported_language: str = "pl",
        supported_entity: str = "PL_PESEL",
    ):
        self.supported_entity = supported_entity
        super().__init__(
            supported_entities=[supported_entity],
            supported_language=supported_language,
            name="Polish PESEL Recognizer",
        )

    def load(self) -> None:
        """No loading required."""
        pass

    def analyze(
        self, text: str, entities: List[str], nlp_artifacts=None
    ) -> List[RecognizerResult]:
        results = []
        for match in re.finditer(self.PESEL_REGEX, text):
            candidate = match.group()
            if self._validate_pesel(candidate):
                confidence = self.EXPECTED_CONFIDENCE_LEVEL

                # Boost confidence if context words are nearby
                context_start = max(0, match.start() - 60)
                context_end = min(len(text), match.end() + 30)
                context = text[context_start:context_end].lower()

                if any(word.lower() in context for word in self.CONTEXT_WORDS):
                    confidence = min(confidence + 0.10, 0.99)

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
    def _validate_pesel(pesel: str) -> bool:
        """Validate PESEL checksum and date components."""
        if len(pesel) != 11 or not pesel.isdigit():
            return False

        digits = [int(d) for d in pesel]

        # Checksum validation
        weights = [1, 3, 7, 9, 1, 3, 7, 9, 1, 3]
        checksum = sum(d * w for d, w in zip(digits[:10], weights)) % 10
        expected = (10 - checksum) % 10
        if digits[10] != expected:
            return False

        # Basic date validation
        year = digits[0] * 10 + digits[1]
        month_raw = digits[2] * 10 + digits[3]
        day = digits[4] * 10 + digits[5]

        # Decode century from month offset
        if 1 <= month_raw <= 12:
            month = month_raw  # 1900s
        elif 21 <= month_raw <= 32:
            month = month_raw - 20  # 2000s
        elif 41 <= month_raw <= 52:
            month = month_raw - 40  # 2100s
        elif 61 <= month_raw <= 72:
            month = month_raw - 60  # 2200s
        elif 81 <= month_raw <= 92:
            month = month_raw - 80  # 1800s
        else:
            return False

        if not (1 <= month <= 12 and 1 <= day <= 31):
            return False

        return True
