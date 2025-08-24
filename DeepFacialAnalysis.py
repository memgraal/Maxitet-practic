from deepface import DeepFace
import numpy as np
import tempfile
import os
from typing import Optional


class Emotion:
    def __init__(self, image_bytes: bytes) -> None:
        self.image_bytes = image_bytes
        self._embedding: Optional[np.ndarray] = None
        self._emotion: Optional[str] = None

    def analyze(self) -> None:
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_file:
                tmp_file.write(self.image_bytes)
                tmp_file.flush()
                temp_path = tmp_file.name

            result = DeepFace.analyze(
                img_path=temp_path,
                actions=["emotion"],
                enforce_detection=False,
                detector_backend='retinaface',
            )
            self._emotion = result[0]["dominant_emotion"]

            embedding_result = DeepFace.represent(
                img_path=temp_path,
                enforce_detection=False,
            )
            self._embedding = np.array(embedding_result[0]["embedding"])

        except Exception as e:
            raise RuntimeError(f"Ошибка анализа лица: {str(e)}")
        finally:
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)

    @property
    def embedding(self) -> bytes:
        if self._embedding is None:
            raise ValueError("Сначала вызовите .analyze()")
        return self._embedding.tobytes()

    @property
    def emotion(self) -> str:
        if self._emotion is None:
            raise ValueError("Сначала вызовите .analyze()")
        return self._emotion
