"""
Text Normalizer & Encoding Decoder.
Unpacks obfuscated, encoded (Base64, Hex, URL), and zero-width characters.
"""

import re
import base64
import urllib.parse


class TextNormalizer:
    """
    Decodes obfuscation attempts to expose underlying intent to security scanners.
    """

    # Invisible characters (Zero-width space, non-joiner, soft hyphens)
    ZERO_WIDTH_PATTERN = re.compile(r"[\u200B\u200C\u200D\uFEFF\u00AD]")
    
    # Base64 string heuristic (minimum 16 chars of standard base64)
    BASE64_PATTERN = re.compile(
        r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{16,}={0,2}(?![A-Za-z0-9+/=])"
    )
    
    # Hex encoded strings (e.g. \x48\x65\x6c\x6c\x6f or 48656c6c6f)
    HEX_PATTERN = re.compile(r"(?:\\x[0-9a-fA-F]{2}){4,}")

    def strip_invisible_characters(self, text: str) -> str:
        """Removes zero-width and hidden unicode characters used to split words."""
        return self.ZERO_WIDTH_PATTERN.sub("", text)
    
    def decode_url_encoding(self, text: str) -> str:
        """Decodes URL percent-encoding (e.g. %20 -> space)."""
        return urllib.parse.unquote(text)
    
    def decode_base64_payloads(self, text: str) -> tuple[str, bool]:
        """
        Detects and decodes hidden Base64 payloads into plaintext.
        Returns: (decoded_text, was_decoded_bool)
        """
        was_decoded = False
        decoded_text = text
        for match in self.BASE64_PATTERN.findall(text):
            try:
                decoded_bytes = base64.b64decode(match, validate=True)
                # Check if decoded bytes represent readable ASCII / UTF-8 text
                decoded_str = decoded_bytes.decode("utf-8")
                if decoded_str.isprintable() and len(decoded_str.strip()) > 3:
                    decoded_text = decoded_text.replace(match, f"[DECODED_BASE64: {decoded_str}]")
                    was_decoded = True
            except Exception:
                pass  # Not valid base64, leave unchanged
        return decoded_text, was_decoded
    
    def normalize(self, text: str) -> tuple[str, dict]:
        """
        Runs the full normalization pipeline.
        Returns cleaned text and a telemetry dict of transformations performed.
        """
        telemetry = {
            "had_invisible_chars": bool(self.ZERO_WIDTH_PATTERN.search(text)),
            "had_url_encoding": "%" in text and urllib.parse.unquote(text) != text,
            "had_base64": False
        }

        # 1. Strip zero-width invisible spaces
        cleaned = self.strip_invisible_characters(text)

        # 2. URL decode
        cleaned = self.decode_url_encoding(cleaned)

        # 3. Base64 unpack
        cleaned, had_64 = self.decode_base64_payloads(cleaned)
        telemetry["had_base64"] = had_64

        return cleaned, telemetry
    
    