# utils/file_scanner.py
from pathlib import Path
from typing import List

class FileScanner:
    def __init__(self, input_dir: str = "input", output_dir: str = "output"):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.input_dir.mkdir(exist_ok=True)
        self.output_dir.mkdir(exist_ok=True)

    def scan_pdfs(self) -> List[Path]:
        return list(self.input_dir.rglob("*.pdf"))

    def get_output_path(self, input_pdf: Path) -> Path:
        relative = input_pdf.relative_to(self.input_dir)
        output_path = self.output_dir / relative.with_suffix(".docx")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        return output_path