"""
Custom Presidio recognizer for Polish NIP (tax identification) numbers.
NIP = 10-digit tax ID with checksum validation.
Format: XXX-XXX-XX-XX or XXX-XX-XX-XXX or 10 consecutive digits
Weights: [6, 5, 7, 2, 3, 4, 5, 6, 7]
"""

from presidio_analyzer import RecognizerResult, LocalRecognizer
import re
from typing import List


class NipRecognizer(LocalRecognizer):
    """Recognizer for Polish NIP tax identification numbers."""

    EXPECTED_CONFIDENCE_LEVEL = 0.80

    # NIP patterns: with dashes, with spaces, or plain 10 digits
    NIP_PATTERNS = [
        r"\b\d{3}[-\s]\d{3}[-\s]\d{2}[-\s]\d{2}\b",   # XXX-XXX-XX-XX
        r"\b\d{3}[-\s]\d{2}[-\s]\d{2}[-\s]\d{3}\b",    # XXX-XX-XX-XXX
        r"\b\d{10}\b",                                    # plain 10 digits
    ]

    NIP_WEIGHTS = [6, 5, 7, 2, 3, 4, 5, 6, 7]

    CONTEXT_WORDS = [
        "nip", "NIP", "nr nip", "numer nip",
        "tax id", "tax identification", "podatkowy",
        "identyfikacji podatkowej", "faktura", "invoice",
        "vat", "VAT",
    ]

    def __init__(
        self,
        supported_language: str = "pl",
        supported_entity: str = "PL_NIP",
    ):
        self.supported_entity = supported_entity
        super().__init__(
            supported_entities=[supported_entity],
            supported_language=supported_language,
            name="Polish NIP Recognizer",
        )

    def load(self) -> None:
        pass

    def analyze(
        self, text: str, entities: List[str], nlp_artifacts=None
    ) -> List[RecognizerResult]:
        results = []

        for pattern in self.NIP_PATTERNS:
            for match in re.finditer(pattern, text):
                candidate = match.group()
                digits_only = re.sub(r"[\s\-]", "", candidate)

                if self._validate_nip(digits_only):
                    confidence = self.EXPECTED_CONFIDENCE_LEVEL

                    # Plain 10 digits without context = lower confidence
                    # (could be phone number, PESEL fragment, etc.)
                    has_dashes = "-" in candidate or " " in candidate
                    if not has_dashes:
                        confidence = 0.55  # ambiguous without format

                    # Context boost
                    ctx_start = max(0, match.start() - 60)
                    ctx_end = min(len(text), match.end() + 30)
                    context = text[ctx_start:ctx_end].lower()

                    if any(w.lower() in context for w in self.CONTEXT_WORDS):
                        confidence = min(confidence + 0.20, 0.99)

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
    def _validate_nip(nip: str) -> bool:
        """Validate NIP checksum."""
        if len(nip) != 10 or not nip.isdigit():
            return False

        digits = [int(d) for d in nip]
        weights = [6, 5, 7, 2, 3, 4, 5, 6, 7]

        checksum = sum(d * w for d, w in zip(digits[:9], weights)) % 11

        # Checksum of 10 is invalid
        if checksum == 10:
            return False

        return digits[9] == checksum
