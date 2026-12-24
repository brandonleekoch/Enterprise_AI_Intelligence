"""Parse in a bounded child on Linux."""

import sys
from io import BytesIO


def main() -> None:
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (384 << 20, 384 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    from pypdf import PdfReader

    pdf = PdfReader(BytesIO(sys.stdin.buffer.read()), strict=True)
    if pdf.is_encrypted or len(pdf.pages) > 64:
        raise ValueError
    text = "\n".join(page.extract_text() for page in pdf.pages)
    if len(text) > 200000:
        raise ValueError
    sys.stdout.buffer.write(text.encode())


if __name__ == "__main__":
    main()
