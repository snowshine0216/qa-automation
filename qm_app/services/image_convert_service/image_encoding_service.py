import base64


class ImageEncodingService:
    """Base64 encoding/decoding operations"""

    @staticmethod
    def encode_to_base64(image_bytes: bytes) -> str:
        """
        Encode image bytes to base64

        Args:
            image_bytes: Raw image bytes

        Returns:
            Base64 encoded string
        """
        return base64.b64encode(image_bytes).decode('ascii')

    @staticmethod
    def create_data_uri(
        image_bytes: bytes,
        mime_type: str = "image/png"
    ) -> str:
        """
        Create data URI from image bytes

        Args:
            image_bytes: Raw image bytes
            mime_type: MIME type (e.g., 'image/png')

        Returns:
            Data URI string (data:image/png;base64,...)
        """
        b64_encoded = ImageEncodingService.encode_to_base64(image_bytes)
        return f"data:{mime_type};base64,{b64_encoded}"

    @staticmethod
    def decode_from_base64(data_uri: str) -> bytes:
        """
        Decode base64 data URI to bytes

        Args:
            data_uri: Data URI string

        Returns:
            Decoded image bytes
        """
        # Extract base64 part from data URI
        if data_uri.startswith("data:"):
            try:
                b64_data = data_uri.split(",", 1)[1]
            except IndexError:
                # Handle case where data URI format is invalid (no comma)
                b64_data = data_uri
        else:
            b64_data = data_uri

        return base64.b64decode(b64_data)
