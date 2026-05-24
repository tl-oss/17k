#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from src import NovelSpider


def example_basic():
    print('示例1: 基本使用 - 单线程模式')
    print('=' * 50)

    url = 'https://www.17k.com/list/398534.html'

    spider = NovelSpider(
        url=url,
        use_threading=False,
        resume=True
    )

    result = spider.run()
    return result


def example_threaded():
    print('\n示例2: 多线程下载 - 适合章节较多的小说')
    print('=' * 50)

    url = 'https://www.17k.com/list/398534.html'

    spider = NovelSpider(
        url=url,
        use_threading=True,
        resume=True
    )

    result = spider.run()
    return result


def example_custom_output():
    print('\n示例3: 自定义输出目录')
    print('=' * 50)

    url = 'https://www.17k.com/list/398534.html'

    spider = NovelSpider(
        url=url,
        output_dir='./my_novels',
        use_threading=True
    )

    result = spider.run()
    return result


def example_step_by_step():
    print('\n示例4: 分步执行 - 可以单独调用每个方法')
    print('=' * 50)

    url = 'https://www.17k.com/list/398534.html'

    spider = NovelSpider(url=url, use_threading=False)

    chapters = spider.parse_catalog()
    print(f'获取到 {len(chapters)} 个章节')

    for i, ch in enumerate(chapters[:5], 1):
        print(f'  {i}. {ch["title"]}')

    print('\n开始下载章节...')
    downloaded = spider.download_chapters()

    if downloaded:
        txt_path = spider.save_to_txt(downloaded)
        csv_path = spider.save_to_csv(downloaded)
        print(f'保存成功: {txt_path}')


if __name__ == '__main__':
    print('Python 小说爬虫 - 使用示例')
    print('=' * 50)
    print('\n请选择运行哪个示例:')
    print('1. 基本使用 (单线程)')
    print('2. 多线程下载')
    print('3. 自定义输出目录')
    print('4. 分步执行演示')
    print('5. 运行所有示例')

    try:
        choice = input('\n请输入选项 (1-5): ').strip()
    except (KeyboardInterrupt, EOFError):
        print('\n已取消')
        exit(0)

    if choice == '1':
        example_basic()
    elif choice == '2':
        example_threaded()
    elif choice == '3':
        example_custom_output()
    elif choice == '4':
        example_step_by_step()
    elif choice == '5':
        example_basic()
        example_threaded()
        example_custom_output()
        example_step_by_step()
    else:
        print('无效选项')
