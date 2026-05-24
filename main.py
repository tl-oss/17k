#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import argparse
from urllib.parse import urlparse

from src import NovelSpider
from src.utils import setup_logger

logger = setup_logger()


def validate_url(url):
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser(
        description='Python 小说爬虫 - 抓取公开免费小说',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  python main.py https://www.17k.com/list/123456.html
  python main.py -u https://www.17k.com/list/123456.html --no-thread
  python main.py -u https://www.17k.com/list/123456.html --no-resume
        '''
    )

    parser.add_argument(
        'url',
        nargs='?',
        help='小说首页/目录页 URL'
    )

    parser.add_argument(
        '-u', '--url',
        dest='url_arg',
        help='小说首页/目录页 URL (与位置参数二选一)'
    )

    parser.add_argument(
        '-o', '--output',
        help='输出目录 (默认: ./output)'
    )

    parser.add_argument(
        '--no-thread',
        action='store_true',
        help='禁用多线程，使用单线程下载'
    )

    parser.add_argument(
        '--no-resume',
        action='store_true',
        help='禁用断点续爬，从头开始下载'
    )

    parser.add_argument(
        '--no-csv',
        action='store_true',
        help='不保存 CSV 章节目录'
    )

    parser.add_argument(
        '-v', '--version',
        action='version',
        version='Novel Spider v1.0.0'
    )

    args = parser.parse_args()

    url = args.url or args.url_arg

    if not url:
        print('\n' + '=' * 60)
        print('欢迎使用 Python 小说爬虫')
        print('=' * 60)
        print('\n请输入小说目录页 URL (例如: https://www.17k.com/list/xxxxxx.html):')
        try:
            url = input('URL: ').strip()
        except (KeyboardInterrupt, EOFError):
            print('\n已取消操作')
            sys.exit(0)

    if not validate_url(url):
        logger.error('无效的 URL 格式，请输入正确的网址')
        sys.exit(1)

    try:
        spider = NovelSpider(
            url=url,
            output_dir=args.output,
            use_threading=not args.no_thread,
            resume=not args.no_resume
        )

        result = spider.run(save_csv=not args.no_csv)

        if result:
            print('\n' + '=' * 60)
            print('下载完成！')
            print('=' * 60)
            print(f'小说名称: {result["novel_name"]}')
            print(f'作    者: {result["author"] or "未知"}')
            print(f'下载章节: {result["downloaded_chapters"]} / {result["total_chapters"]}')
            print(f'TXT 路径: {result["txt_path"]}')
            if result.get('csv_path'):
                print(f'CSV 路径: {result["csv_path"]}')
            print('=' * 60)
        else:
            logger.error('下载失败，请检查 URL 或网络连接')
            sys.exit(1)

    except KeyboardInterrupt:
        logger.warning('用户中断下载，已保存进度，下次运行可断点续爬')
        sys.exit(130)
    except Exception as e:
        logger.error(f'程序异常: {str(e)}', exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
