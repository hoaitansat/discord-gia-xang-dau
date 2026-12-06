
import os
import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from datetime import datetime
from zoneinfo import ZoneInfo

BASE_URL = "https://minhbach.moit.gov.vn/"
WEBHOOK = os.environ["DISCORD_WEBHOOK"]

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

def get_latest_notice():
    response = requests.get(
        BASE_URL, headers=HEADERS, timeout=30
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    candidates = []

    for a in soup.find_all("a", href=True):
        title = " ".join(a.stripped_strings)

        if "điều hành giá xăng dầu" in title.lower():
            url = urljoin(BASE_URL, a["href"])

            if "minhbach.moit.gov.vn" in url:
                candidates.append((title, url))

    if not candidates:
        raise RuntimeError("Không tìm thấy thông báo xăng dầu")

    # Sắp xếp theo ngày trong tiêu đề nếu có
    def get_date(item):
        match = re.search(
            r"(\d{1,2})[/-](\d{1,2})[/-](20\d{2})",
            item[0]
        )
        if match:
            d, m, y = map(int, match.groups())
            return datetime(y, m, d)
        return datetime.min

    candidates.sort(key=get_date, reverse=True)

    title, url = candidates[0]

    article = requests.get(
        url, headers=HEADERS, timeout=30
    )
    article.raise_for_status()

    article_soup = BeautifulSoup(
        article.text, "html.parser"
    )

    content = article_soup.get_text(" ", strip=True)

    return title, url, content


def extract_prices(content):
    products = [
        ("Xăng E5 RON92",
         r"E5\s*RON\s*92", "lít"),

        ("Xăng E10 RON95",
         r"E10\s*RON\s*95(?:-III)?", "lít"),

        ("Xăng RON95",
         r"(?<!E10)RON\s*95(?:-III)?", "lít"),

        ("Dầu Diesel",
         r"Dầu\s*(?:đi[eê]zen|diesel)(?:\s*0[.,]05S)?", "lít"),

        ("Dầu hỏa",
         r"Dầu\s*hỏa", "lít"),

        ("Dầu Mazut",
         r"Dầu\s*mad[uú]t(?:\s*180CST\s*3[.,]5S)?", "kg"),
    ]

    prices = []

    for name, pattern, unit in products:
        regex = (
            pattern +
            r".{0,180}?"
            r"(\d{1,3}(?:[.,]\d{3})+|\d+)"
            r"\s*đồng\s*/\s*" + unit
        )

        match = re.search(regex, content, re.I)

        if match:
            price = match.group(1)
            prices.append((name, price, unit))

    if len(prices) < 2:
        raise RuntimeError(
            "Không đọc được đủ giá xăng dầu. "
            "Cần kiểm tra cấu trúc thông báo."
        )

    return prices


def send_discord(title, url, prices):
    now = datetime.now(
        ZoneInfo("Asia/Ho_Chi_Minh")
    )

    fields = []

    for name, price, unit in prices:
        fields.append({
            "name": name,
            "value": f"**{price} đồng/{unit}**",
            "inline": True
        })

    embed = {
        "title": "⛽ CẬP NHẬT GIÁ XĂNG DẦU",
        "description": (
            f"📅 Ngày cập nhật: {now:%d/%m/%Y}\n"
            f"📢 Thông báo: {title}"
        ),
        "color": 16753920,
        "fields": fields,
        "footer": {
            "text": "Nguồn: Bộ Công Thương"
        },
        "timestamp": now.isoformat()
    }

    embed["fields"].append({
        "name": "📄 Văn bản gốc",
        "value": f"[Xem thông báo Bộ Công Thương]({url})",
        "inline": False
    })

    response = requests.post(
        WEBHOOK,
        json={"embeds": [embed]},
        timeout=30
    )

    response.raise_for_status()
    print("Đã gửi giá xăng dầu lên Discord!")


if __name__ == "__main__":
    title, url, content = get_latest_notice()
    prices = extract_prices(content)
    send_discord(title, url, prices)
