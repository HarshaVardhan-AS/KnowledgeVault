from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

header_splitter = MarkdownHeaderTextSplitter(
    headers_to_split_on=[
        ("#", "H1"),
        ("##", "H2"),
        ("###", "H3"),
        ("####", "H4"),
    ]
)

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=150,
    separators=["\n\n", "\n- ", "\n* ", "\n", ". ", " ", ""],
)


def chunk_text(raw_text: str) -> list[str]:
    clean_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    sections = header_splitter.split_text(clean_text)

    chunks = []
    for sec in sections:
        header_path = " > ".join(sec.metadata.values())

        for sub_chunk in text_splitter.split_text(sec.page_content):
            sub_chunk = sub_chunk.strip()
            if not sub_chunk:
                continue

            if header_path:
                chunks.append(f"[{header_path}]\n{sub_chunk}")
            else:
                chunks.append(sub_chunk)

    return chunks