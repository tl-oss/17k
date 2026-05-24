import os
import re
import time
import random
from urllib.parse import urljoin, urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

from .config import (
    USER_AGENTS, DEFAULT_HEADERS, REQUEST_TIMEOUT, MAX_RETRIES,
    RETRY_DELAY, REQUEST_DELAY, MAX_WORKERS, OUTPUT_DIR,
    CHAPTER_SEPARATOR
)
from .utils import (
    setup_logger, clean_filename, clean_content, detect_encoding,
    save_progress, load_progress, remove_progress
)

logger = setup_logger()


class NovelSpider:
    def __init__(self, url, output_dir=None, use_threading=True, resume=True):
        self.url = url
        self.output_dir = output_dir or OUTPUT_DIR
        self.use_threading = use_threading
        self.resume = resume
        self.session = requests.Session()
        self.novel_name = None
        self.author = None
        self.chapters = []
        self.downloaded_chapters = set()
        self._init_headers()

    def _init_headers(self):
        headers = DEFAULT_HEADERS.copy()
        headers['User-Agent'] = random.choice(USER_AGENTS)
        parsed_url = urlparse(self.url)
        headers['Host'] = parsed_url.netloc
        self.session.headers.update(headers)

    def _request(self, url, max_retries=MAX_RETRIES):
        for attempt in range(max_retries):
            try:
                self.session.headers['User-Agent'] = random.choice(USER_AGENTS)
                response = self.session.get(url, timeout=REQUEST_TIMEOUT)
                response.raise_for_status()

                encoding = detect_encoding(response)
                response.encoding = encoding

                time.sleep(REQUEST_DELAY)
                return response

            except requests.RequestException as e:
                logger.warning(f'请求失败 (第{attempt + 1}次): {url} - 错误: {str(e)}')
                if attempt < max_retries - 1:
                    time.sleep(RETRY_DELAY * (attempt + 1))
                else:
                    logger.error(f'请求最终失败: {url}')
                    return None

    def _parse_17k(self, soup):
        novel_name = soup.select_one('h1.title')
        if novel_name:
            self.novel_name = novel_name.get_text(strip=True)

        author = soup.select_one('a.author')
        if author:
            self.author = author.get_text(strip=True)

        chapter_list = soup.select('ul.chapter li a')
        if not chapter_list:
            chapter_list = soup.select('dd a')

        base_url = self.url.rsplit('/', 1)[0] + '/'

        seen_titles = set()
        for idx, link in enumerate(chapter_list, 1):
            title = link.get_text(strip=True)
            href = link.get('href', '')

            if not title or not href:
                continue

            if 'vip' in title.lower() or '付费' in title:
                continue

            if title in seen_titles:
                continue
            seen_titles.add(title)

            if not href.startswith('http'):
                href = urljoin(base_url, href)

            self.chapters.append({
                'index': idx,
                'title': title,
                'url': href
            })

    def _parse_generic(self, soup):
        title_tag = soup.find('h1')
        if title_tag:
            self.novel_name = title_tag.get_text(strip=True)

        author_tag = soup.find(text=re.compile(r'作者[:：]'))
        if author_tag:
            self.author = author_tag.split('[:：]')[-1].strip()

        chapter_links = soup.find_all('a', href=re.compile(r'\d+\.html'))
        if not chapter_links:
            chapter_links = soup.select('ul li a, ol li a, dd a')

        base_url = self.url.rsplit('/', 1)[0] + '/'

        seen_titles = set()
        for idx, link in enumerate(chapter_links, 1):
            title = link.get_text(strip=True)
            href = link.get('href', '')

            if not title or not href or len(title) > 50:
                continue

            if 'vip' in title.lower() or '付费' in title or '公告' in title:
                continue

            if title in seen_titles:
                continue
            seen_titles.add(title)

            if not href.startswith('http'):
                href = urljoin(base_url, href)

            self.chapters.append({
                'index': idx,
                'title': title,
                'url': href
            })

    def parse_catalog(self):
        logger.info(f'开始解析目录: {self.url}')
        response = self._request(self.url)
        if not response:
            raise Exception('无法获取目录页面')

        soup = BeautifulSoup(response.text, 'lxml')

        if '17k.com' in self.url:
            self._parse_17k(soup)
        else:
            self._parse_generic(soup)

        if not self.novel_name:
            self.novel_name = '未命名小说'

        logger.info(f'解析完成 - 小说: {self.novel_name}, 作者: {self.author or "未知"}, 章节数: {len(self.chapters)}')
        return self.chapters

    def _parse_chapter_content_17k(self, soup):
        content_div = soup.select_one('div.p') or soup.select_one('div#readArea')
        if content_div:
            paragraphs = content_div.find_all('p')
            if paragraphs:
                content = '\n\n'.join([p.get_text() for p in paragraphs])
            else:
                content = content_div.get_text('\n\n')
            return content
        return None

    def _parse_chapter_content_generic(self, soup):
        selectors = [
            'div#content', 'div.content', 'div#read', 'div.read-content',
            'div.bookcontent', 'div.TextContent', 'div.nr_content',
            'div.chapter_content', 'article'
        ]

        for selector in selectors:
            content_div = soup.select_one(selector)
            if content_div:
                paragraphs = content_div.find_all('p')
                if paragraphs:
                    content = '\n\n'.join([p.get_text() for p in paragraphs])
                else:
                    content = content_div.get_text('\n\n')
                return content

        return None

    def fetch_chapter(self, chapter_info):
        index, title, url = chapter_info['index'], chapter_info['title'], chapter_info['url']

        if title in self.downloaded_chapters:
            logger.debug(f'跳过已下载章节: {title}')
            return None

        response = self._request(url)
        if not response:
            logger.warning(f'章节获取失败: {title}')
            return None

        soup = BeautifulSoup(response.text, 'lxml')

        if '17k.com' in url:
            content = self._parse_chapter_content_17k(soup)
        else:
            content = self._parse_chapter_content_generic(soup)

        if not content:
            logger.warning(f'章节内容为空: {title}')
            return None

        content = clean_content(content)

        if len(content) < 50:
            logger.warning(f'章节内容过短，可能是广告或空章节: {title}')
            return None

        self.downloaded_chapters.add(title)

        return {
            'index': index,
            'title': title,
            'content': content,
            'url': url
        }

    def _download_single_threaded(self, start_index=0):
        results = []
        chapters_to_download = self.chapters[start_index:]

        with tqdm(total=len(chapters_to_download), desc='下载进度', unit='章') as pbar:
            for chapter in chapters_to_download:
                result = self.fetch_chapter(chapter)
                if result:
                    results.append(result)
                    save_progress(self.novel_name, chapter['index'], self.output_dir)
                pbar.update(1)

        return results

    def _download_multi_threaded(self, start_index=0):
        results = []
        chapters_to_download = self.chapters[start_index:]

        with tqdm(total=len(chapters_to_download), desc='下载进度', unit='章') as pbar:
            with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                future_to_chapter = {
                    executor.submit(self.fetch_chapter, chapter): chapter
                    for chapter in chapters_to_download
                }

                for future in as_completed(future_to_chapter):
                    chapter = future_to_chapter[future]
                    try:
                        result = future.result()
                        if result:
                            results.append(result)
                            save_progress(self.novel_name, chapter['index'], self.output_dir)
                    except Exception as e:
                        logger.error(f'章节下载异常: {chapter["title"]} - {str(e)}')
                    pbar.update(1)

        results.sort(key=lambda x: x['index'])
        return results

    def download_chapters(self):
        if not self.chapters:
            self.parse_catalog()

        start_index = 0
        if self.resume:
            start_index = load_progress(self.novel_name, self.output_dir)
            if start_index > 0:
                logger.info(f'检测到断点，从第 {start_index + 1} 章继续下载')

        logger.info(f'开始下载 {len(self.chapters) - start_index} 个章节...')

        if self.use_threading and len(self.chapters) - start_index > 10:
            logger.info(f'使用多线程模式 (线程数: {MAX_WORKERS})')
            results = self._download_multi_threaded(start_index)
        else:
            logger.info('使用单线程模式')
            results = self._download_single_threaded(start_index)

        return results

    def save_to_txt(self, chapters):
        if not chapters:
            logger.warning('没有章节可以保存')
            return None

        safe_name = clean_filename(self.novel_name)
        novel_dir = os.path.join(self.output_dir, safe_name)
        os.makedirs(novel_dir, exist_ok=True)

        txt_path = os.path.join(self.output_dir, f'{safe_name}.txt')

        logger.info(f'正在保存到: {txt_path}')

        with open(txt_path, 'a', encoding='utf-8') as f:
            for i, chapter in enumerate(chapters):
                f.write(f'{chapter["title"]}\n\n')
                f.write(f'{chapter["content"]}\n')
                if i < len(chapters) - 1:
                    f.write(CHAPTER_SEPARATOR)

        remove_progress(self.novel_name, self.output_dir)
        logger.info(f'保存完成！共 {len(chapters)} 章')

        return txt_path

    def save_to_csv(self, chapters):
        try:
            import pandas as pd

            safe_name = clean_filename(self.novel_name)
            csv_path = os.path.join(self.output_dir, f'{safe_name}_目录.csv')

            data = [{
                '序号': ch['index'],
                '章节标题': ch['title'],
                'URL': ch['url'],
                '字数': len(ch.get('content', ''))
            } for ch in chapters]

            df = pd.DataFrame(data)
            df.to_csv(csv_path, index=False, encoding='utf-8-sig')
            logger.info(f'章节目录已保存到: {csv_path}')
            return csv_path

        except ImportError:
            logger.warning('未安装 pandas，跳过 CSV 保存')
            return None

    def run(self, save_csv=True):
        logger.info('=' * 50)
        logger.info(f'开始爬取: {self.url}')
        logger.info('=' * 50)

        chapters = self.download_chapters()

        if chapters:
            txt_path = self.save_to_txt(chapters)
            csv_path = self.save_to_csv(chapters) if save_csv else None

            logger.info('=' * 50)
            logger.info('爬取完成！')
            logger.info(f'小说名称: {self.novel_name}')
            logger.info(f'作者: {self.author or "未知"}')
            logger.info(f'成功下载: {len(chapters)} / {len(self.chapters)} 章')
            logger.info(f'TXT文件: {txt_path}')
            if csv_path:
                logger.info(f'CSV目录: {csv_path}')
            logger.info('=' * 50)

            return {
                'novel_name': self.novel_name,
                'author': self.author,
                'total_chapters': len(self.chapters),
                'downloaded_chapters': len(chapters),
                'txt_path': txt_path,
                'csv_path': csv_path
            }
        else:
            logger.error('没有成功下载任何章节')
            return None
