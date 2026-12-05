import re
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import List, Tuple, Dict
from pypdf import PdfReader


class DocumentTextExtractor:
    """
    Shared multi-format document text extractor supporting PDF, disguised PDF (.dat),
    PowerPoint (.pptx), Word (.docx), Markdown (.md), and plain text (.txt).
    Automatically removes repetitive cross-page slide headers and footers.
    """

    SUPPORTED_EXTENSIONS = {".pdf", ".dat", ".pptx", ".ppt", ".docx", ".md", ".txt"}

    @classmethod
    def extract_text(cls, file_path: Path, strip_chrome: bool = True) -> str:
        """
        Extracts full normalized text from a supported document.
        """
        sections = cls.extract_pages_or_sections(file_path, strip_chrome=strip_chrome)
        return "\n\n".join(text for _, text in sections if text.strip())

    @classmethod
    def extract_pages_or_sections(
        cls, file_path: Path, strip_chrome: bool = True
    ) -> List[Tuple[str, str]]:
        """
        Extracts text grouped by page, slide, or markdown/text section as (label, text) pairs.
        """
        suffix = file_path.suffix.lower()

        if suffix == ".pptx":
            return cls._extract_pptx(file_path, strip_chrome=strip_chrome)

        if suffix == ".docx":
            return cls._extract_docx(file_path)

        if cls._is_pdf_file(file_path):
            return cls._extract_pdf(file_path, strip_chrome=strip_chrome)

        # Plain text / markdown fallback
        raw_text = cls._read_text_fallback(file_path)
        return cls._split_text_sections(raw_text)

    @staticmethod
    def _is_pdf_file(file_path: Path) -> bool:
        if file_path.suffix.lower() == ".pdf":
            return True
        try:
            with open(file_path, "rb") as f:
                return f.read(10).startswith(b"%PDF")
        except Exception:
            return False

    @staticmethod
    def _read_text_fallback(file_path: Path) -> str:
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception:
            with open(file_path, "rb") as f:
                return f.read().decode("latin-1", errors="ignore")

    @classmethod
    def _extract_pdf(
        cls, file_path: Path, strip_chrome: bool = True
    ) -> List[Tuple[str, str]]:
        try:
            reader = PdfReader(str(file_path))
            raw_pages = [p.extract_text() or "" for p in reader.pages]
        except Exception as e:
            print(f"[Error] Failed to read PDF {file_path}: {e}")
            return []

        if strip_chrome and len(raw_pages) >= 3:
            raw_pages = cls._strip_repeating_chrome(raw_pages)

        return [
            (f"Page {idx + 1}", txt.strip())
            for idx, txt in enumerate(raw_pages)
            if txt.strip()
        ]

    @classmethod
    def _extract_pptx(
        cls, file_path: Path, strip_chrome: bool = True
    ) -> List[Tuple[str, str]]:
        try:
            with zipfile.ZipFile(str(file_path), "r") as z:
                slide_names = [
                    n
                    for n in z.namelist()
                    if re.match(r"^ppt/slides/slide\d+\.xml$", n)
                ]
                # Sort numerically so slide10 follows slide9 rather than slide1
                slide_names.sort(
                    key=lambda name: int(re.search(r"slide(\d+)\.xml$", name).group(1))
                )

                raw_slides: List[str] = []
                for name in slide_names:
                    content = z.read(name)
                    tree = ET.fromstring(content)
                    paragraphs: List[str] = []
                    for para in tree.iter():
                        if para.tag.endswith("}p"):
                            runs = [
                                node.text
                                for node in para.iter()
                                if node.tag.endswith("}t") and node.text
                            ]
                            if runs:
                                paragraphs.append(" ".join(runs).strip())
                    raw_slides.append("\n".join(paragraphs))

            if strip_chrome and len(raw_slides) >= 3:
                raw_slides = cls._strip_repeating_chrome(raw_slides)

            return [
                (f"Slide {idx + 1}", txt.strip())
                for idx, txt in enumerate(raw_slides)
                if txt.strip()
            ]
        except Exception as e:
            print(f"[Error] Failed to read PPTX {file_path}: {e}")
            return []

    @classmethod
    def _extract_docx(cls, file_path: Path) -> List[Tuple[str, str]]:
        try:
            with zipfile.ZipFile(str(file_path), "r") as z:
                if "word/document.xml" not in z.namelist():
                    return []
                tree = ET.fromstring(z.read("word/document.xml"))
                paragraphs: List[str] = []
                for para in tree.iter():
                    if para.tag.endswith("}p"):
                        runs = [
                            node.text
                            for node in para.iter()
                            if node.tag.endswith("}t") and node.text
                        ]
                        line = "".join(runs).strip()
                        if line:
                            paragraphs.append(line)
                return cls._split_text_sections("\n".join(paragraphs))
        except Exception as e:
            print(f"[Error] Failed to read DOCX {file_path}: {e}")
            return []

    @staticmethod
    def _split_text_sections(raw_text: str) -> List[Tuple[str, str]]:
        if not raw_text.strip():
            return []
        lines = raw_text.splitlines()
        sections: List[Tuple[str, str]] = []
        current_title = "Section 1"
        buffer: List[str] = []

        for line in lines:
            stripped = line.strip()
            if re.match(r"^#{1,3}\s+(.+)$", stripped):
                if buffer:
                    sections.append((current_title, "\n".join(buffer).strip()))
                    buffer = []
                current_title = re.sub(r"^#{1,3}\s+", "", stripped).strip()
            else:
                buffer.append(line)

        if buffer:
            sections.append((current_title, "\n".join(buffer).strip()))

        return [(lbl, txt) for lbl, txt in sections if txt]

    @staticmethod
    def _strip_repeating_chrome(pages: List[str]) -> List[str]:
        """
        Detects short lines that repeat identically across at least 3 pages
        (or 25% of pages) — typical slide headers, university mottos, footers,
        and page watermarks — and removes them before downstream NLP.
        """
        line_page_presence: Counter[str] = Counter()
        for page in pages:
            unique_lines = {
                re.sub(r"\s+", " ", ln.strip())
                for ln in page.splitlines()
                if ln.strip()
            }
            for ln in unique_lines:
                if len(ln) <= 100:
                    line_page_presence[ln] += 1

        min_repeat = max(3, int(len(pages) * 0.25))
        chrome_lines = {
            ln for ln, count in line_page_presence.items() if count >= min_repeat
        }

        if not chrome_lines:
            return pages

        cleaned_pages: List[str] = []
        for page in pages:
            kept = []
            for ln in page.splitlines():
                norm = re.sub(r"\s+", " ", ln.strip())
                if norm in chrome_lines:
                    continue
                # Also drop standalone page-number lines like "12" or "Page 4 of 20"
                if re.match(r"^(?:page\s+)?\d+(?:\s*(?:/|of)\s*\d+)?$", norm, re.I):
                    continue
                kept.append(ln)
            cleaned_pages.append("\n".join(kept))
        return cleaned_pages
