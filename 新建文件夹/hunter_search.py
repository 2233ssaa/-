#!/usr/bin/env python3
"""
鹰图 (Hunter) 数据获取脚本
======================
奇安信鹰图平台 API 封装，每次固定搜索 10 条数据。

使用方式：
    1. 交互模式：直接运行 python3 hunter_search.py
    2. 命令行模式：python3 hunter_search.py --api-key YOUR_KEY --search 'web.body="nps"'

默认每次只取 10 条（硬限制），除非使用者明确要求修改。
"""

import argparse
import base64
import json
import os
import sys
from datetime import datetime, timedelta
from urllib.parse import urlencode

import requests

# ============ 配置 ============
HUNTER_BASE_URL = "https://hunter.qianxin.com/openApi/search"
DEFAULT_PAGE_SIZE = 10  # ⚠️ 硬限制：每次只取 10 条，除非使用者明确要求修改
API_KEY_ENV = "HUNTER_API_KEY"
# ==============================


def encode_search(query: str) -> str:
    """将搜索语法进行 base64url 编码（RFC 4648）"""
    return base64.urlsafe_b64encode(query.encode("utf-8")).decode("ascii")


def parse_time_range(time_str: str | None) -> tuple[str, str]:
    """
    解析时间范围参数。
    格式支持：
      - "2025-01-01,2025-06-30"  -> 逗号分隔的起止时间
      - "7"                       -> 最近 7 天
      - "30"                      -> 最近 30 天
      - None / ""                 -> 最近 30 天（默认）
    返回 (start_time, end_time) 字符串元组。
    """
    end = datetime.now()

    if not time_str:
        start = end - timedelta(days=30)
    elif "," in time_str:
        parts = time_str.split(",", 1)
        start = datetime.strptime(parts[0].strip(), "%Y-%m-%d")
        if parts[1].strip():
            end = datetime.strptime(parts[1].strip(), "%Y-%m-%d")
    elif time_str.isdigit():
        start = end - timedelta(days=int(time_str))
    else:
        start = datetime.strptime(time_str.strip(), "%Y-%m-%d")

    return start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")


def fetch_hunter_data(
    api_key: str,
    search_query: str,
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
    start_time: str | None = None,
    end_time: str | None = None,
    is_web: int = 3,
    port_filter: bool = False,
    status_code: str | None = None,
) -> dict:
    """
    调用鹰图 Hunter API 获取数据。

    参数：
        api_key:      API 密钥
        search_query: 搜索语法（明文，函数内部自动编码）
        page:         页码（从 1 开始）
        page_size:    每页条数（⚠️ 默认硬限制 10 条）
        start_time:   开始日期 "YYYY-MM-DD"
        end_time:     结束日期 "YYYY-MM-DD"
        is_web:       资产类型 1=Web 2=非Web 3=全部
        port_filter:  是否开启端口过滤
        status_code:  HTTP 状态码过滤，如 "200,401"

    返回：
        API 响应的 JSON 字典（含 code, data, msg 字段）
    """
    # 搜索语法需 base64url 编码
    encoded_search = encode_search(search_query)

    # 默认时间范围：最近 30 天
    if not start_time or not end_time:
        start_time, end_time = parse_time_range(None)

    params = {
        "api-key": api_key,
        "search": encoded_search,
        "page": page,
        "page_size": page_size,
        "is_web": is_web,
        "port_filter": str(port_filter).lower(),
        "start_time": start_time,
        "end_time": end_time,
    }

    if status_code:
        params["status_code"] = status_code

    print(f"[请求] URL: {HUNTER_BASE_URL}")
    print(f"[请求] 搜索语法: {search_query}")
    print(f"[请求] 页码: {page}  每页: {page_size}  时间: {start_time} ~ {end_time}")
    print(f"[请求] 资产类型: {'Web' if is_web == 1 else '非Web' if is_web == 2 else '全部'}")

    try:
        resp = requests.get(HUNTER_BASE_URL, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        return data
    except requests.exceptions.RequestException as e:
        print(f"[错误] 网络请求失败: {e}")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"[错误] 响应不是合法 JSON: {resp.text[:500]}")
        sys.exit(1)


def print_summary(data: dict):
    """打印搜索结果摘要"""
    code = data.get("code")
    msg = data.get("msg", "")

    print(f"\n{'='*50}")
    print(f"[响应] code: {code}  msg: {msg}")

    if code != 200:
        print(f"[错误] API 返回异常: {msg}")
        return

    info = data.get("data", {})
    total = info.get("total", 0)
    page_size = info.get("page_size", 0)
    page = info.get("page", 0)
    time_cost = info.get("time", 0)
    consume_credit = info.get("consume_credit", 0)
    rest_credit = info.get("rest_credit", 0)
    arr = info.get("arr", [])

    print(f"[结果] 总计匹配: {total} 条")
    print(f"[结果] 当前页: {page}  每页: {page_size}")
    print(f"[结果] 返回条数: {len(arr)}")
    print(f"[结果] 查询耗时: {time_cost}ms")
    print(f"[结果] 消耗积分: {consume_credit}  剩余积分: {rest_credit}")
    print(f"{'='*50}\n")


def format_result(item: dict) -> str:
    """格式化单条资产记录"""
    ip = item.get("ip", "")
    port = item.get("port", "")
    protocol = item.get("protocol", "")
    domain = item.get("domain", "") or item.get("url", "")
    title = (item.get("web_title", "") or "").strip()
    status = item.get("status_code", "")
    country = item.get("country", "")
    city = item.get("city", "")
    server = item.get("web_server", "") or item.get("server", "")
    company = item.get("company", "") or item.get("organization", "")
    os_info = item.get("os", "") or ""

    parts = [
        f"  [{'HTTP' if protocol == 'http' else protocol}] {domain or ip}:{port}",
    ]
    if title:
        parts.append(f"      标题: {title}")
    if server:
        parts.append(f"      服务: {server}")
    if status:
        parts.append(f"      状态: {status}")
    parts.append(f"      位置: {country}/{city}")
    if company:
        parts.append(f"      归属: {company}")
    if os_info:
        parts.append(f"      系统: {os_info}")

    return "\n".join(parts)


def save_results(data: dict, filename: str | None = None):
    """将结果保存到 JSON 文件"""
    if not filename:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"hunter_results_{timestamp}.json"

    filepath = os.path.join(os.getcwd(), filename)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"[保存] 结果已写入: {filepath}")
    return filepath


def load_query_file(filepath: str) -> list[dict]:
    """
    从查询文件加载多条搜索任务。
    文件格式为 JSON 数组，每条包含 search / page / page_size / start_time / end_time 等。
    [
        {"search": "web.body=\"nps\"", "page": 1},
        {"search": "ip=\"1.1.1.1\"", "page_size": 10}
    ]
    """
    with open(filepath, "r", encoding="utf-8") as f:
        tasks = json.load(f)
    return tasks


def main():
    parser = argparse.ArgumentParser(
        description="鹰图 (Hunter.qianxin.com) 数据获取工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 交互模式
  python3 hunter_search.py

  # 命令行模式 - 搜索 NPS 资产（最近30天）
  python3 hunter_search.py --api-key xxxxx --search 'web.body="nps"'

  # 指定时间范围（最近7天）
  python3 hunter_search.py -k xxxxx -s 'port="8080"' -t 7

  # 指定起止时间
  python3 hunter_search.py -k xxxxx -s 'ip="1.1.1.1"' -t "2025-06-01,2025-06-30"

  # 指定页码和每页条数（如需修改10条限制，加 --page-size 20）
  python3 hunter_search.py -k xxxxx -s 'web.body="nps"' -p 2 --page-size 10

  # 只显示 Web 资产
  python3 hunter_search.py -k xxxxx -s 'body="admin"' --is-web 1

  # 从文件加载多条查询
  python3 hunter_search.py -k xxxxx --query-file queries.json

  # 保存结果到指定文件
  python3 hunter_search.py -k xxxxx -s 'web.body="nps"' -o my_results.json
        """,
    )

    parser.add_argument("-k", "--api-key", help=f"Hunter API Key（默认从环境变量 {API_KEY_ENV} 读取）")
    parser.add_argument("-s", "--search", help="搜索语法，如 'web.body=\"nps\"'")
    parser.add_argument("-p", "--page", type=int, default=1, help="页码（默认 1）")
    parser.add_argument(
        "--page-size",
        type=int,
        default=DEFAULT_PAGE_SIZE,
        help=f"每页条数（默认 {DEFAULT_PAGE_SIZE}，此为硬限制，除非你明确要求修改）",
    )
    parser.add_argument(
        "-t", "--time",
        help="时间范围：\"7\"(最近7天) / \"2025-06-01,2025-06-30\"(起止) / 默认最近30天",
    )
    parser.add_argument("--is-web", type=int, choices=[1, 2, 3], default=3,
                        help="资产类型：1=Web 2=非Web 3=全部（默认）")
    parser.add_argument("--port-filter", action="store_true", help="开启端口过滤")
    parser.add_argument("--status-code", help="状态码过滤，如 '200,401'")
    parser.add_argument("-o", "--output", help="输出文件路径")
    parser.add_argument("--query-file", help="从 JSON 文件读取多条查询任务")
    parser.add_argument("--no-save", action="store_true", help="不保存结果文件")
    parser.add_argument("--raw", action="store_true", help="仅打印原始 JSON，不格式化")

    args = parser.parse_args()

    # --- 获取 API Key ---
    api_key = args.api_key or os.environ.get(API_KEY_ENV)
    if not api_key:
        # 交互式输入
        api_key = input("请输入 Hunter API Key（或设置环境变量 HUNTER_API_KEY）: ").strip()
        if not api_key:
            print("[错误] 未提供 API Key")
            sys.exit(1)

    # --- 时间范围 ---
    start_time, end_time = parse_time_range(args.time)

    # --- 从文件加载多条查询 ---
    if args.query_file:
        if not os.path.exists(args.query_file):
            print(f"[错误] 查询文件不存在: {args.query_file}")
            sys.exit(1)

        tasks = load_query_file(args.query_file)
        print(f"[信息] 从文件加载了 {len(tasks)} 条查询任务\n")

        all_results = []
        for idx, task in enumerate(tasks, 1):
            search = task.get("search", "")
            if not search:
                print(f"[跳过] 任务 {idx}: search 为空")
                continue

            task_page = task.get("page", args.page)
            task_page_size = task.get("page_size", args.page_size)
            task_start = task.get("start_time", start_time)
            task_end = task.get("end_time", end_time)
            task_is_web = task.get("is_web", args.is_web)
            task_port_filter = task.get("port_filter", args.port_filter)
            task_status = task.get("status_code", args.status_code)

            print(f"\n--- 任务 {idx}: {search} ---")
            data = fetch_hunter_data(
                api_key=api_key,
                search_query=search,
                page=task_page,
                page_size=task_page_size,
                start_time=task_start,
                end_time=task_end,
                is_web=task_is_web,
                port_filter=task_port_filter,
                status_code=task_status,
            )

            if args.raw:
                print(json.dumps(data, ensure_ascii=False, indent=2))
            else:
                print_summary(data)
                if data.get("code") == 200:
                    for item in data.get("data", {}).get("arr", []):
                        print(format_result(item))
                        print()

            all_results.append({"task": search, "result": data})

        # 保存全部结果
        if not args.no_save:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = args.output or f"hunter_batch_{timestamp}.json"
            filepath = os.path.join(os.getcwd(), filename)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(all_results, f, ensure_ascii=False, indent=2)
            print(f"[保存] 批处理结果已写入: {filepath}")

        return

    # --- 单条查询 ---
    if not args.search:
        # 交互模式
        print("=" * 50)
        print("    鹰图 (Hunter) 数据查询工具")
        print("=" * 50)
        args.search = input("请输入搜索语法（如 web.body=\"nps\"）: ").strip()
        if not args.search:
            print("[错误] 搜索语法不能为空")
            sys.exit(1)

        # 询问是否修改 page_size
        page_size_input = input(f"每页条数（默认 {DEFAULT_PAGE_SIZE}，直接回车使用默认值）: ").strip()
        if page_size_input:
            try:
                args.page_size = int(page_size_input)
            except ValueError:
                pass

        page_input = input("页码（默认 1）: ").strip()
        if page_input:
            try:
                args.page = int(page_input)
            except ValueError:
                pass

        print()

    # 调用 API
    data = fetch_hunter_data(
        api_key=api_key,
        search_query=args.search,
        page=args.page,
        page_size=args.page_size,
        start_time=start_time,
        end_time=end_time,
        is_web=args.is_web,
        port_filter=args.port_filter,
        status_code=args.status_code,
    )

    # 输出结果
    if args.raw:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print_summary(data)
        if data.get("code") == 200:
            for item in data.get("data", {}).get("arr", []):
                print(format_result(item))
                print()

    # 保存结果
    if not args.no_save:
        filename = args.output or None
        save_results(data, filename)


if __name__ == "__main__":
    main()
