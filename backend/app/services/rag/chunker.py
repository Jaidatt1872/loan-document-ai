from dataclasses import dataclass


@dataclass
class TextChunk:
    chunk_index: int
    page_number: int
    content: str


def chunk_pages(
    pages: list[tuple[int, str]],
    *,
    chunk_size: int = 600,
    overlap: int = 100,
) -> list[TextChunk]:
    """Split extracted document pages into overlapping chunks while preserving page numbers."""
    chunks: list[TextChunk] = []
    idx = 0
    for page_number, raw_text in pages:
        text = (raw_text or "").strip()
        if not text:
            continue
        if len(text) <= chunk_size:
            chunks.append(TextChunk(chunk_index=idx, page_number=page_number, content=text))
            idx += 1
            continue

        start = 0
        while start < len(text):
            end = min(len(text), start + chunk_size)
            # Prefer breaking on newline or space near the boundary
            if end < len(text):
                newline_pos = text.rfind("\n", start + chunk_size // 2, end)
                space_pos = text.rfind(" ", start + chunk_size // 2, end)
                split_pos = max(newline_pos, space_pos)
                if split_pos > start:
                    end = split_pos
            piece = text[start:end].strip()
            if piece:
                chunks.append(TextChunk(chunk_index=idx, page_number=page_number, content=piece))
                idx += 1
            if end >= len(text):
                break
            start = max(0, end - overlap)

    return chunks
