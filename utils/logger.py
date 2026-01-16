# utils/logger.py
import os
import logging
import atexit
from datetime import datetime
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

class ExcelHandler(logging.Handler):
    def __init__(self, log_path: Path):
        super().__init__()
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)  # гарантируем создание папки logs/

        self.wb = Workbook()
        self.ws = self.wb.active
        self.ws.title = "Session Log"
        self.ws.append(["Время", "Модуль/Метод", "Действие", "Уровень"])
        self._set_header_style()

        # ⚠️ СРАЗУ сохраняем файл, чтобы он существовал
        self.wb.save(self.log_path)

        # Регистрируем аварийное сохранение
        atexit.register(self.close)

    def _set_header_style(self):
        for col in range(1, 5):
            cell = self.ws.cell(row=1, column=col)
            cell.font = Font(bold=True)

    def emit(self, record):
        try:
            time_str = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")
            module = getattr(record, 'module', '') or getattr(record, 'funcName', '')
            msg = record.getMessage()
            level = record.levelname

            row = [time_str, module, msg, level]
            self.ws.append(row)

            # Цвета
            if level == "CRITICAL":
                fill = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
            elif level == "ERROR":
                fill = PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid")
            else:
                fill = None

            if fill:
                for col in range(1, 5):
                    self.ws.cell(row=self.ws.max_row, column=col).fill = fill

            # Автоширина (ограничена)
            for i, value in enumerate(row, start=1):
                width = min(max(len(str(value)) + 2, 15), 50)
                self.ws.column_dimensions[get_column_letter(i)].width = width

            # ⚠️ СРАЗУ сохраняем после каждой записи (надёжность > производительность)
            self.wb.save(self.log_path)

        except Exception as e:
            print(f"❌ КРИТИЧЕСКАЯ ОШИБКА ЛОГГЕРА: {e}")

    def close(self):
        try:
            self.wb.save(self.log_path)
        except Exception:
            pass
        super().close()


class CustomLogger:
    def __init__(self, name: str = "BaselTranslator"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)

        if self.logger.handlers:
            self.logger.handlers.clear()

        log_dir = Path("logs")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = log_dir / f"session_{timestamp}.xlsx"

        handler = ExcelHandler(log_file)
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)

        # ✅ ГАРАНТИРУЕМ первую запись
        self.info("🚀 Сессия логгера инициализирована. Программа запущена.")

    def get_logger(self):
        return self.logger

    def info(self, msg: str):
        self.logger.info(msg)

    def critical(self, msg: str):
        self.logger.critical(msg)

    def error(self, msg: str):
        self.logger.error(msg)

    def __del__(self):
        try:
            for handler in self.logger.handlers:
                if isinstance(handler, ExcelHandler):
                    handler.close()
        except Exception:
            pass