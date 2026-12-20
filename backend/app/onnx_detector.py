"""Pinned, CPU-only ONNX detector for dense YOLO exports."""

import logging
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image
from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from .vision import DetectionResult, DetectorUnavailable, ImageInput
from .yolo_boxes import Frame, decode

log = logging.getLogger(__name__)


class ModelSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WASTE_VISION_")
    path: Path
    digest: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    version: str = Field(min_length=1, max_length=100)
    labels: tuple[str, ...] = Field(min_length=1, max_length=256)
    threshold: float = Field(default=0.35, gt=0, le=1)


class OnnxYolo:
    def __init__(self, settings: ModelSettings) -> None:
        try:
            with settings.path.open("rb") as handle:
                data = handle.read(256 * 1024 * 1024 + 1)
            if len(data) > 256 * 1024 * 1024 or sha256(data).hexdigest() != settings.digest.lower():
                raise DetectorUnavailable("Model size limit or digest check failed")
            options = ort.SessionOptions()
            options.intra_op_num_threads = 2
            options.inter_op_num_threads = 1
            self.session = ort.InferenceSession(
                data, sess_options=options, providers=["CPUExecutionProvider"]
            )
            (input_node,) = self.session.get_inputs()
            batch, channels, height, width = input_node.shape
            (output_node,) = self.session.get_outputs()
            if (
                batch != 1
                or channels != 3
                or not all(isinstance(size, int) and 32 <= size <= 1280 for size in (height, width))
                or input_node.type not in {"tensor(float)", "tensor(float16)"}
                or len(set(settings.labels)) != len(settings.labels)
            ):
                raise DetectorUnavailable("Unsupported input signature or duplicate labels")
            self.input_name = input_node.name
            self.output_name = output_node.name
            self.shape = (width, height)
            self.dtype = np.float16 if input_node.type == "tensor(float16)" else np.float32
        except DetectorUnavailable:
            raise
        except Exception as error:
            raise DetectorUnavailable("Cannot initialize the configured ONNX model") from error
        self.settings = settings

    def detect(self, image: ImageInput) -> DetectionResult:
        pixels = image.pixels
        width, height = self.shape
        scale = min(width / pixels.width, height / pixels.height)
        resized = (max(1, round(pixels.width * scale)), max(1, round(pixels.height * scale)))
        left, top = (width - resized[0]) // 2, (height - resized[1]) // 2
        canvas = Image.new("RGB", self.shape, (114, 114, 114))
        canvas.paste(pixels.resize(resized, Image.Resampling.BILINEAR), (left, top))
        pixels_chw = np.asarray(canvas).transpose(2, 0, 1)[None]
        tensor = np.ascontiguousarray(np.divide(pixels_chw, 255, dtype=self.dtype))
        try:
            (output,) = self.session.run([self.output_name], {self.input_name: tensor})
        except Exception as error:
            raise DetectorUnavailable("ONNX inference failed") from error
        frame = Frame(pixels.width, pixels.height, scale, left, top)
        detections = decode(output, self.settings.labels, frame, self.settings.threshold)
        return DetectionResult(
            detections=detections,
            waste_present=True if detections else None,
            model_version=self.settings.version,
            model_sha256=self.settings.digest.lower(),
            evidence_type="model_detection",
        )


@lru_cache(maxsize=1)
def configured_detector() -> OnnxYolo:
    try:
        return OnnxYolo(ModelSettings())  # type: ignore[call-arg]
    except (ValidationError, DetectorUnavailable) as error:
        log.warning("Vision configuration or initialization failed")
        raise DetectorUnavailable("No usable vision model configured") from error
