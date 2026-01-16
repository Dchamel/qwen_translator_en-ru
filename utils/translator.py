# utils/translator.py
import time
import requests
from pathlib import Path
from docx import Document
from docx.shared import Pt
import pdfplumber
from threading import Lock
from typing import Optional

class PDFTranslator:
    def __init__(
        self,
        api_key: str,
        model: str = "qwen-max",
        delay_sec: float = 2.0,
        logger=None
    ):
        self.api_key = api_key
        self.model = model
        self.delay = delay_sec
        self.logger = logger
        self.lock = Lock()  # для потокобезопасности логгера

    def translate_text(self, text: str, retries: int = 3) -> str:
        if not text.strip():
            return text
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Вы — профессиональный переводчик банковских регуляторных документов. "
                        "Переведите текст с английского на русский язык точно, сохраняя терминологию "
                        "(например: CET1 → Капитал первого уровня, RWA → Активы, взвешенные по риску). "
                        "Не добавляйте комментарии, только перевод."
                    )
                },
                {"role": "user", "content": text}
            ],
            "temperature": 0.1
        }
        for attempt in range(retries):
            try:
                response = requests.post(
                    "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
                    headers=headers,
                    json=payload,
                    timeout=60
                )
                if response.status_code == 200:
                    return response.json()['output']['choices'][0]['message']['content'].strip()
                else:
                    with self.lock:
                        self.logger.error(f"API ошибка: {response.status_code} – {response.text}")
            except Exception as e:
                with self.lock:
                    self.logger.error(f"Исключение при переводе: {e}")
            time.sleep(2 ** attempt)
        return text

    def process_pdf(self, pdf_path: Path, output_path: Path):
        with self.lock:
            self.logger.info(f"Начало обработки файла: {pdf_path}")

        doc = Document()
        style = doc.styles['Normal']
        font = style.font
        font.name = 'Times New Roman'
        font.size = Pt(11)

        try:
            with pdfplumber.open(pdf_path) as pdf:
                total = len(pdf.pages)
                with self.lock:
                    self.logger.info(f"Файл содержит {total} страниц")

                for i, page in enumerate(pdf.pages):
                    with self.lock:
                        self.logger.info(f"Извлечение текста со страницы {i+1}/{total} файла {pdf_path.name}")

                    text = page.extract_text(x_tolerance=1, y_tolerance=1)
                    if not text:
                        with self.lock:
                            self.logger.critical(f"Пропущена пустая страница {i+1} в {pdf_path.name}")
                        continue

                    paragraphs = [p.strip() for p in text.split('\n') if p.strip()]
                    translated = []

                    for para in paragraphs:
                        tr = self.translate_text(para)
                        translated.append(tr)
                        time.sleep(self.delay)  # соблюдение рейт-лимита

                    for tr_para in translated:
                        doc.add_paragraph(tr_para)
                    doc.add_page_break()

            doc.save(output_path)
            with self.lock:
                self.logger.info(f"Сохранён DOCX: {output_path}")

        except Exception as e:
            with self.lock:
                self.logger.error(f"КРИТИЧЕСКАЯ ОШИБКА при обработке {pdf_path}: {e}")
            raise