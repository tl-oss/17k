import os
import re
import logging
from datetime import datetime
from .config import LOG_DIR, AD_PATTERNS


def setup_logger(name='novel_spider'):
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    log_file = os.path.join(LOG_DIR, f'{name}_{datetime.now().strftime("%Y%m%d")}.log')
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


def clean_filename(filename):
    illegal_chars = r'[\\/:*?"<>|\r\n\t]'
    cleaned = re.sub(illegal_chars, '_', filename)
    cleaned = cleaned.strip()
    cleaned = re.sub(r'\s+', ' ', cleaned)
    return cleaned[:100]


def clean_content(content):
    for pattern in AD_PATTERNS:
        content = re.sub(pattern, '', content, flags=re.IGNORECASE)

    content = re.sub(r'\n{3,}', '\n\n', content)
    content = re.sub(r'[ \t]+', ' ', content)
    content = content.strip()

    return content


def detect_encoding(response):
    if response.encoding:
        return response.encoding

    try:
        import chardet
        result = chardet.detect(response.content)
        if result and result['encoding']:
            return result['encoding']
    except ImportError:
        pass

    return 'utf-8'


def save_progress(novel_name, chapter_index, output_dir):
    progress_file = os.path.join(output_dir, f'.{clean_filename(novel_name)}_progress.txt')
    with open(progress_file, 'w', encoding='utf-8') as f:
        f.write(str(chapter_index))


def load_progress(novel_name, output_dir):
    progress_file = os.path.join(output_dir, f'.{clean_filename(novel_name)}_progress.txt')
    if os.path.exists(progress_file):
        try:
            with open(progress_file, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                return int(content) if content else 0
        except (ValueError, IOError):
            return 0
    return 0


def remove_progress(novel_name, output_dir):
    progress_file = os.path.join(output_dir, f'.{clean_filename(novel_name)}_progress.txt')
    if os.path.exists(progress_file):
        os.remove(progress_file)
