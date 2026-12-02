
from typing import Optional, Union, Dict, List
from getpass import getpass
from pathlib import Path
from uuid import uuid4

import pymupdf

from resume_agent.models.document import ParsedDocument, TextBlock


def parse_pdf(
    file_path: Union[str, Path],
    password: Optional[str] = None,
    *,
    prompt_for_password: bool = True,
) -> ParsedDocument:
    """Extract positioned text blocks from a PDF.

    If the PDF is encrypted, use the supplied password or prompt
    interactively with masked terminal input.
    """

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"PDF not found: {path}")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Expected a PDF file.")

    document_id = uuid4().hex
    blocks: list[TextBlock] = []

    with pymupdf.open(path) as pdf:
        if pdf.needs_pass:
            if password is None and prompt_for_password:
                password = getpass("Enter PDF password: ")

            if not password:
                raise ValueError(
                    "This PDF requires a password. "
                    "Supply one or enable interactive prompting."
                )

            if not pdf.authenticate(password):
                raise ValueError("Incorrect PDF password.")
        extract_flags = pymupdf.TEXTFLAGS_DICT | pymupdf.TEXT_INHIBIT_SPACES
        for page_index, page in enumerate(pdf):
            page_number = page_index + 1
            page_data = page.get_text("dict", flags=extract_flags)
            block_index = 0

            for raw_block in page_data["blocks"]:
                if raw_block.get("type") != 0:
                    continue

                lines = []

                for line in raw_block.get("lines", []):
                    line_text = "".join(
                        span.get("text", "")
                        for span in line.get("spans", [])
                    )

                    if line_text.strip():
                        lines.append(line_text)

                text = "\n".join(lines).strip()

                if not text:
                    continue

                block_index += 1
                bbox = tuple(
                    float(value)
                    for value in raw_block["bbox"]
                )

                blocks.append(
                    TextBlock(
                        block_id=(
                            f"{document_id}:"
                            f"p{page_number:04d}:"
                            f"b{block_index:04d}"
                        ),
                        page_number=page_number,
                        block_index=block_index,
                        text=text,
                        bbox=bbox,
                    )
                )

        if not blocks:
            raise ValueError(
                "No extractable text found. "
                "The PDF may be scanned or image-based."
            )

        return ParsedDocument(
            document_id=document_id,
            source_filename=path.name,
            page_count=len(pdf),
            blocks=blocks,
            parser_version=pymupdf.VersionBind,
        )

def build_extraction_payload(
    document: ParsedDocument,
) -> List[Dict[str, object]]:
    """Prepare source blocks for semantic resume extraction."""

    return [
        {
            "block_id": block.block_id,
            "page_number": block.page_number,
            "block_index": block.block_index,
            "text": block.text,
        }
        for block in document.blocks
    ]