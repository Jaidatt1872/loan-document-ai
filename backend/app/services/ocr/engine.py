import logging
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import fitz  # PyMuPDF
import numpy as np
import pdfplumber

from app.core.config import get_settings
from app.services.ocr.preprocessor import preprocess_image_for_ocr

logger = logging.getLogger(__name__)

MIN_NATIVE_TEXT_CHARS = 30


@dataclass
class OCRPageResult:
    page_number: int
    extraction_method: str  # "native_pdf" | "ocr"
    raw_text: str
    ocr_confidence: float | None
    bounding_boxes: list[dict]
    processing_duration_ms: float


class OCREngine:
    """Document text extraction engine supporting native PDF parsing and image OCR."""

    def __init__(self, backend: str | None = None) -> None:
        settings = get_settings()
        self.backend = (backend or settings.ocr_backend).lower()
        self._rapidocr = None

    def _get_rapidocr(self):
        if self._rapidocr is None:
            from rapidocr_onnxruntime import RapidOCR

            self._rapidocr = RapidOCR()
        return self._rapidocr

    def _run_ocr_on_image(self, image_bgr: np.ndarray) -> tuple[str, float, list[dict]]:
        processed = preprocess_image_for_ocr(image_bgr)

        if self.backend == "tesseract":
            return self._run_tesseract(processed)

        # Default: RapidOCR (PaddleOCR ONNX models, works cross-platform without system binaries)
        return self._run_rapidocr(processed)

    def _run_rapidocr(self, image: np.ndarray) -> tuple[str, float, list[dict]]:
        ocr = self._get_rapidocr()
        result, _ = ocr(image)
        if not result:
            return "", 0.0, []

        lines: list[str] = []
        confidences: list[float] = []
        boxes: list[dict] = []

        for item in result:
            bbox_points, text, score = item[0], str(item[1]), float(item[2])
            if text.strip():
                lines.append(text.strip())
                confidences.append(score)
                boxes.append(
                    {
                        "text": text.strip(),
                        "confidence": round(score, 4),
                        "bbox": [[float(pt[0]), float(pt[1])] for pt in bbox_points],
                    }
                )

        avg_conf = round(sum(confidences) / len(confidences), 4) if confidences else 0.0
        return "\n".join(lines), avg_conf, boxes

    def _run_tesseract(self, image: np.ndarray) -> tuple[str, float, list[dict]]:
        import pytesseract
        from pytesseract import Output

        settings = get_settings()
        if settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd

        data = pytesseract.image_to_data(image, output_type=Output.DICT)
        words: list[str] = []
        confidences: list[float] = []
        boxes: list[dict] = []

        for i, word in enumerate(data["text"]):
            cleaned = word.strip()
            conf = float(data["conf"][i])
            if cleaned and conf >= 0:
                words.append(cleaned)
                confidences.append(conf / 100.0)
                boxes.append(
                    {
                        "text": cleaned,
                        "confidence": round(conf / 100.0, 4),
                        "bbox": [
                            data["left"][i],
                            data["top"][i],
                            data["width"][i],
                            data["height"][i],
                        ],
                    }
                )

        avg_conf = round(sum(confidences) / len(confidences), 4) if confidences else 0.0
        return " ".join(words), avg_conf, boxes

    def process_file(self, file_path: Path) -> list[OCRPageResult]:
        """Extract text from a PDF (native first, OCR fallback) or an image file."""
        ext = file_path.suffix.lower()
        if ext == ".pdf":
            return self._process_pdf(file_path)
        if ext in {".png", ".jpg", ".jpeg"}:
            return [self._process_image_file(file_path, page_number=1)]
        raise ValueError(f"Unsupported file extension for OCR: {ext}")

    def _process_image_file(self, file_path: Path, page_number: int = 1) -> OCRPageResult:
        start = time.perf_counter()
        image_bgr = cv2.imread(str(file_path))
        if image_bgr is None:
            raise ValueError(f"Failed to decode image file: {file_path.name}")

        text, confidence, boxes = self._run_ocr_on_image(image_bgr)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        return OCRPageResult(
            page_number=page_number,
            extraction_method="ocr",
            raw_text=text,
            ocr_confidence=confidence,
            bounding_boxes=boxes,
            processing_duration_ms=duration_ms,
        )

    def _process_pdf(self, file_path: Path) -> list[OCRPageResult]:
        results: list[OCRPageResult] = []
        pdf_doc = fitz.open(str(file_path))
        try:
            with pdfplumber.open(str(file_path)) as plumber_pdf:
                for idx in range(len(pdf_doc)):
                    page_num = idx + 1
                    start = time.perf_counter()
                    fitz_page = pdf_doc[idx]
                    native_text = (fitz_page.get_text("text") or "").strip()

                    if len(native_text) < MIN_NATIVE_TEXT_CHARS and idx < len(plumber_pdf.pages):
                        plumber_text = (plumber_pdf.pages[idx].extract_text() or "").strip()
                        if len(plumber_text) > len(native_text):
                            native_text = plumber_text

                    if len(native_text) >= MIN_NATIVE_TEXT_CHARS:
                        duration_ms = round((time.perf_counter() - start) * 1000, 2)
                        results.append(
                            OCRPageResult(
                                page_number=page_num,
                                extraction_method="native_pdf",
                                raw_text=native_text,
                                ocr_confidence=1.0,
                                bounding_boxes=[],
                                processing_duration_ms=duration_ms,
                            )
                        )
                    else:
                        # Scanned PDF page: render to image and run OCR
                        pix = fitz_page.get_pixmap(dpi=250)
                        img_arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                            pix.height, pix.width, pix.n
                        )
                        if pix.n == 4:
                            img_bgr = cv2.cvtColor(img_arr, cv2.COLOR_RGBA2BGR)
                        elif pix.n == 3:
                            img_bgr = cv2.cvtColor(img_arr, cv2.COLOR_RGB2BGR)
                        else:
                            img_bgr = img_arr

                        text, confidence, boxes = self._run_ocr_on_image(img_bgr)
                        duration_ms = round((time.perf_counter() - start) * 1000, 2)
                        results.append(
                            OCRPageResult(
                                page_number=page_num,
                                extraction_method="ocr",
                                raw_text=text,
                                ocr_confidence=confidence,
                                bounding_boxes=boxes,
                                processing_duration_ms=duration_ms,
                            )
                        )
        finally:
            pdf_doc.close()

        return results
