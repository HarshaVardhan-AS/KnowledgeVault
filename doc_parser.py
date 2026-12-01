import os
import pymupdf
import pymupdf4llm
from PIL import Image
from ocr import ocr_text

MIN_NATIVE_CHARS = 20


def extract_text(file_path: str) -> str:
    fname = os.path.basename(file_path).lower()

    if fname.endswith(".pdf"):
        pages = []
        with pymupdf.open(file_path) as doc:
            md_pages = pymupdf4llm.to_markdown(doc, page_chunks=True)

            for i, page_data in enumerate(md_pages):
                md_text = (page_data.get("text") or "").strip()

                if len(md_text) >= MIN_NATIVE_CHARS:
                    pages.append(md_text)
                else:
                    pix = doc[i].get_pixmap(matrix=pymupdf.Matrix(2, 2))
                    ocr_result = ocr_text(pix.pil_image())
                    if ocr_result and ocr_result.strip():
                        pages.append(ocr_result.strip())

        text = "\n\n".join(pages)
        if not text.strip():
            raise ValueError(f"No readable text extracted from {fname}")
        return text

    elif fname.endswith(".txt"):
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    elif fname.endswith((".jpg", ".jpeg", ".png")):
        image = Image.open(file_path)
        return ocr_text(image)

    else:
        raise ValueError(f"Unsupported file type: {fname}")