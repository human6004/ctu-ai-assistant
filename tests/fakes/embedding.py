from hashlib import sha256

from ctu_assistant.models import EmbeddingProfile


class Embeddings:
    def __init__(self, model: str = "local", dimension: int = 3, normalization: str = "none"):
        self.profile = EmbeddingProfile.model_validate(
            {
                "model_id": model,
                "dimension": dimension,
                "normalization": normalization,
            }
        )
        self.dimension = dimension
        self.texts: list[str] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.texts.extend(texts)
        return [
            [float(byte) / 255 for byte in sha256(text.encode()).digest()[: self.dimension]]
            for text in texts
        ]
