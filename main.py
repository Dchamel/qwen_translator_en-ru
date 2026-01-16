# main.py
import os
import sys
import signal
import threading
import platform
from concurrent.futures import ThreadPoolExecutor, as_completed, wait, FIRST_COMPLETED
from tqdm import tqdm
from utils.file_scanner import FileScanner
from utils.logger import CustomLogger
from utils.translator import PDFTranslator
from config import QWEN_API_KEY, MAX_WORKERS, DELAY_SEC


class GracefulKiller:
    def __init__(self, logger):
        self.kill_now = threading.Event()
        self.logger = logger
        # Обрабатываем Ctrl+C (везде)
        signal.signal(signal.SIGINT, self._handle_sigint)
        # Обрабатываем Ctrl+Z (только Unix)
        if platform.system() != "Windows":
            signal.signal(signal.SIGTSTP, self._handle_sigtstp)
        else:
            self.logger.info("ℹ️  На Windows поддерживается только остановка через Ctrl+C")

    def _handle_sigint(self, signum, frame):
        self.logger.info("🛑 Получен сигнал SIGINT (Ctrl+C). Завершаем обработку...")
        self.kill_now.set()

    def _handle_sigtstp(self, signum, frame):
        self.logger.info("🛑 Получен сигнал SIGTSTP (Ctrl+Z). Завершаем обработку...")
        self.kill_now.set()


def print_shutdown_instructions():
    system = platform.system()
    if system == "Windows":
        print("⏹️  Для остановки программы нажмите: Ctrl+C")
    else:
        print("⏹️  Для остановки программы нажмите: Ctrl+C или Ctrl+Z")


def test_api_connection(logger, api_key):
    """Тестовый запрос к Qwen API для проверки ключа"""
    logger.info("Проверка подключения к Qwen API...")
    try:
        import requests
        response = requests.post(
            "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "qwen-turbo",
                "messages": [{"role": "user", "content": "test"}],
                "max_tokens": 5
            },
            timeout=10
        )
        if response.status_code == 200:
            logger.info("✅ Подключение к Qwen API успешно")
            return True
        else:
            logger.error(f"❌ Ошибка API: {response.status_code} – {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ Исключение при проверке API: {e}")
        return False


def process_single_file(translator, scanner, pdf_path, logger):
    try:
        output_path = scanner.get_output_path(pdf_path)
        translator.process_pdf(pdf_path, output_path)
        return True
    except Exception as e:
        logger.error(f"Ошибка при обработке {pdf_path}: {e}")
        return False


def main():
    # === 1. Инициализация логгера ===
    logger = CustomLogger()
    log = logger.get_logger()

    # === 2. Вывод инструкции по остановке ===
    print_shutdown_instructions()

    # === 3. Валидация конфигурации ===
    if not QWEN_API_KEY or QWEN_API_KEY == "ваш_ключ_здесь":
        log.error("❌ QWEN_API_KEY не задан в .env")
        sys.exit(1)

    if not test_api_connection(logger, QWEN_API_KEY):
        log.error("❌ Не удалось подключиться к Qwen API. Проверьте ключ и интернет.")
        sys.exit(1)

    # === 4. Сканирование файлов ===
    scanner = FileScanner()
    pdf_files = scanner.scan_pdfs()
    if not pdf_files:
        log.info("📁 Нет PDF-файлов в папке input")
        return

    log.info(f"📄 Найдено {len(pdf_files)} PDF-файлов для перевода")

    # === 5. Инициализация переводчика ===
    translator = PDFTranslator(
        api_key=QWEN_API_KEY,
        delay_sec=DELAY_SEC,
        logger=logger
    )

    # === 6. Graceful killer ===
    killer = GracefulKiller(logger)

    success_count = 0
    futures = []

    try:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            future_to_path = {
                executor.submit(process_single_file, translator, scanner, pdf, logger): pdf
                for pdf in pdf_files
            }
            futures = list(future_to_path.keys())

            with tqdm(total=len(pdf_files), desc="Обработка файлов", unit="файл") as pbar:
                while futures and not killer.kill_now.is_set():
                    done, not_done = wait(futures, timeout=1, return_when=FIRST_COMPLETED)
                    for future in done:
                        pdf_path = future_to_path[future]
                        try:
                            if future.result():
                                success_count += 1
                        except Exception as e:
                            log.error(f"Необработанная ошибка для {pdf_path}: {e}")
                        pbar.update(1)
                        futures.remove(future)

                # Отменяем оставшиеся задачи
                for future in futures:
                    future.cancel()

    except KeyboardInterrupt:
        log.info("⚠️ Принудительная остановка через KeyboardInterrupt")
    finally:
        if futures:
            wait(futures, timeout=5)
        log.info(f"✅ Завершено. Успешно: {success_count}/{len(pdf_files)} файлов")


if __name__ == "__main__":
    main()
