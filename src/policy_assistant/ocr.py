"""Offline OCR for scanned PDF pages, with bounded CPU and image memory."""
from functools import lru_cache
from pathlib import Path
from statistics import median
from threading import Lock
import shutil
from .schemas import AssistantError

_OCR_LOCK = Lock()
_PDFIUM_LOCK = Lock()
MODELS = {
    "det": "ch_PP-OCRv4_det_infer.onnx",
    "cls": "ch_ppocr_mobile_v2.0_cls_infer.onnx",
    "rec": "ch_PP-OCRv4_rec_infer.onnx",
}

def prepare_ocr_models(root: Path) -> Path:
    """Copy the OCR weights shipped by the installed package; no network calls."""
    import rapidocr_onnxruntime
    bundled = Path(rapidocr_onnxruntime.__file__).parent / "models"
    target = root / "models/ocr"
    target.mkdir(parents=True, exist_ok=True)
    for name in MODELS.values():
        source = bundled / name
        destination = target / name
        if not source.is_file():
            raise AssistantError("The OCR package is incomplete. Run the project setup again.")
        if not destination.is_file() or destination.stat().st_size != source.stat().st_size:
            shutil.copy2(source, destination)
    return target

@lru_cache(maxsize=1)
def _engine(model_path: str):
    from rapidocr_onnxruntime import RapidOCR
    root = Path(model_path)
    if not all((root / name).is_file() for name in MODELS.values()):
        raise AssistantError("Local OCR models are missing. Run scripts/download_models.py.")
    return RapidOCR(
        det_model_path=str(root / MODELS["det"]),
        cls_model_path=str(root / MODELS["cls"]),
        rec_model_path=str(root / MODELS["rec"]),
        intra_op_num_threads=2, inter_op_num_threads=1,
        det_limit_side_len=1280, det_limit_type="max", max_side_len=2400,
    )

def format_ocr_rows(results, minimum_confidence=0.5) -> str:
    """Keep nearby table cells on the same row, ordered left to right."""
    regions = []
    for box, text, confidence, *_ in results or []:
        text = " ".join(str(text).split())
        if not text or float(confidence) < minimum_confidence:
            continue
        xs, ys = [float(point[0]) for point in box], [float(point[1]) for point in box]
        regions.append({"text": text, "x": min(xs), "y": (min(ys) + max(ys)) / 2,
                        "height": max(1.0, max(ys) - min(ys))})
    if not regions:
        return ""
    tolerance = max(3.0, median(region["height"] for region in regions) * 0.45)
    rows = []
    for region in sorted(regions, key=lambda item: (item["y"], item["x"])):
        if not rows or abs(region["y"] - median(item["y"] for item in rows[-1])) > tolerance:
            rows.append([region])
        else:
            rows[-1].append(region)
    return "\n".join(" | ".join(item["text"] for item in sorted(row, key=lambda item: item["x"]))
                     for row in rows)

def _deskew(pixels):
    """Straighten slightly tilted scans without cropping their page edges."""
    import cv2
    import numpy as np
    from math import atan2, degrees
    height, width = pixels.shape[:2]
    edges = cv2.Canny(cv2.cvtColor(pixels, cv2.COLOR_BGR2GRAY), 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 1800, threshold=100,
                           minLineLength=max(100, width // 3), maxLineGap=30)
    angles = [] if lines is None else [
        degrees(atan2(y2 - y1, x2 - x1)) for x1, y1, x2, y2 in np.asarray(lines).reshape(-1, 4)
        if x2 > x1 and abs(degrees(atan2(y2 - y1, x2 - x1))) <= 5
    ]
    angle = median(angles) if angles else 0.0
    if abs(angle) < 0.1:
        return pixels
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1)
    cosine, sine = abs(matrix[0, 0]), abs(matrix[0, 1])
    new_width, new_height = int(height * sine + width * cosine), int(height * cosine + width * sine)
    matrix[0, 2] += (new_width - width) / 2
    matrix[1, 2] += (new_height - height) / 2
    return cv2.warpAffine(pixels, matrix, (new_width, new_height), borderValue=(255, 255, 255))

class ScannedPageReader:
    """Render one page at a time; cache OCR boxes for reindexing and table recovery."""
    def __init__(self, content: bytes, settings):
        import hashlib
        import json
        self.content, self.settings = content, settings
        self._pdf, self.last_regions = None, None
        signature = json.dumps({
            "version": 2, "model": "rapidocr-1.4.4", "deskew": True,
            "digest": hashlib.sha256(content).hexdigest(),
            "scale": settings.ocr_scale, "max_dimension": settings.ocr_max_dimension,
        }, sort_keys=True)
        self.cache = settings.project_root / "cache/ocr" / hashlib.sha256(signature.encode()).hexdigest()

    def _render(self, page_index):
        import cv2
        import numpy as np
        import pypdfium2 as pdfium
        with _PDFIUM_LOCK:
            if self._pdf is None:
                self._pdf = pdfium.PdfDocument(self.content)
            page = self._pdf[page_index]
            bitmap = None
            try:
                width, height = page.get_size()
                scale = min(self.settings.ocr_scale, self.settings.ocr_max_dimension / max(width, height))
                bitmap = page.render(scale=scale)
                image = bitmap.to_pil().convert("RGB")
            finally:
                if bitmap is not None:
                    bitmap.close()
                page.close()
        try:
            return _deskew(cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR))
        finally:
            image.close()

    def read_regions(self, page_index):
        import json
        from filelock import FileLock
        self.cache.mkdir(parents=True, exist_ok=True)
        path = self.cache / f"page-{page_index + 1:04d}.json"
        with FileLock(str(path) + ".lock", timeout=600):
            if path.is_file():
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                    if payload.get("version") == 2 and isinstance(payload.get("regions"), list):
                        self.last_regions = payload["regions"]
                        return self.last_regions
                except (ValueError, OSError):
                    pass
            pixels = self._render(page_index)
            with _OCR_LOCK:
                results, _ = _engine(str(self.settings.project_root / "models/ocr"))(pixels, text_score=0.35)
            self.last_regions = results or []
            payload = {"version": 2, "page": page_index + 1, "regions": self.last_regions}
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(payload, ensure_ascii=False, default=lambda x: x.tolist()), encoding="utf-8")
            temporary.replace(path)
            return self.last_regions

    def read(self, page_index: int) -> str:
        return format_ocr_rows(self.read_regions(page_index), self.settings.ocr_min_confidence)

    def close(self):
        with _PDFIUM_LOCK:
            if self._pdf is not None:
                self._pdf.close()
                self._pdf = None
