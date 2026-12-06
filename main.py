import os
import re
import requests
from bs4 import BeautifulSoup
from datetime import datetime

# Trang tin điều hành giá xăng dầu của Bộ Công Thương
SOURCE_URL = (
    "https://moit.gov.vn/tag/"
    "%C4%90i%E1%BB%81u%20h%C3%A0nh%20gi%C3%A1%20x%C4%83ng%20d%E1%BA%A7u"
)

WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
    )
}


def get_page(url):
    response = requests.get(
        url,
        headers=HEADERS,
        timeout=30
    )
    response.raise_for_status()
    response.encoding = response.apparent_encoding
    return response.text


def find_latest_article():
    html = get_page(SOURCE_URL)
    soup = BeautifulSoup(html, "html.parser")

    candidates = []

    for a in soup.find_all("a", href=True):
        title = " ".join(a.get_text(" ", strip=True).split())
        href = a["href"]

        title_lower = title.lower()

        if (
            "điều hành giá xăng dầu" in title_lower
            or "điều hành giá mặt hàng xăng dầu" in title_lower
        ):
            if href.startswith("/"):
                href = "https://moit.gov.vn" + href
            elif href.startswith("http://"):
                href = href.replace("http://", "https://", 1)

            if href.startswith("https://moit.gov.vn/"):
                candidates.append((title, href))

    # Loại bỏ đường dẫn trùng nhau
    unique = {}
    for title, url in candidates:
        unique[url] = title

    if not unique:
        raise RuntimeError(
            "Không tìm thấy bài điều hành giá xăng dầu trên trang Bộ Công Thương."
        )

    # Bài mới nhất thường nằm đầu danh sách
    article_url = next(iter(unique))
    article_title = unique[article_url]

    return article_title, article_url


def extract_prices(article_url):
    html = get_page(article_url)
    soup = BeautifulSoup(html, "html.parser")

    # Lấy nội dung bài viết
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    article_text = soup.get_text(" ", strip=True)
    article_text = re.sub(r"\s+", " ", article_text)

    # Các mặt hàng cần tìm
    patterns = {
        "Xăng E5 RON92": (
            r"E5\s*RON\s*92\s*:\s*"
            r"(?:không cao hơn\s*)?([\d.]+)\s*đồng/lít"
        ),
        "Xăng E10 RON95-III": (
            r"E10\s*RON\s*95\s*[-–]?\s*III\s*:\s*"
            r"(?:không cao hơn\s*)?([\d.]+)\s*đồng/lít"
        ),
        "Xăng RON95-III": (
            r"(?<!E10)RON\s*95\s*[-–]?\s*III\s*:\s*"
            r"(?:không cao hơn\s*)?([\d.]+)\s*đồng/lít"
        ),
        "Dầu Diesel 0.05S": (
            r"(?:Dầu\s*)?đi[eê]zen\s*0[.,]05S\s*:\s*"
            r"(?:không cao hơn\s*)?([\d.]+)\s*đồng/lít"
        ),
        "Dầu Mazut 180CST 3.5S": (
            r"(?:Dầu\s*)?mad[uú]t\s*180CST\s*3[.,]5S\s*:\s*"
            r"(?:không cao hơn\s*)?([\d.]+)\s*đồng/kg"
        ),
    }

    prices = []

    for name, pattern in patterns.items():
        match = re.search(pattern, article_text, re.IGNORECASE)

        if match:
            prices.append(
                f"**{name}:** {match.group(1)} "
                + ("đồng/kg" if "Mazut" in name else "đồng/lít")
            )

    if not prices:
        raise RuntimeError(
            "Đã tìm thấy bài viết nhưng không đọc được các mức giá. "
            "Không gửi giá để tránh đăng sai thông tin."
        )

    # Lấy ngày điều hành từ tiêu đề nếu có
    date_match = re.search(
        r"(\d{1,2}/\d{1,2}/\d{4})",
        article_title
    )

    if date_match:
        update_date = date_match.group(1)
    else:
        update_date = "Xem trong bài viết gốc"

    return update_date, prices


def send_discord(title, article_url, update_date, prices):
    if not WEBHOOK_URL:
        raise RuntimeError("Chưa thiết lập GitHub Secret DISCORD_WEBHOOK.")

    description = "\n".join(prices)

    payload = {
        "embeds": [
            {
                "title": "⛽ THÔNG TIN GIÁ XĂNG DẦU",
                "description": (
                    f"**Ngày điều hành:** {update_date}\n\n"
                    f"{description}\n\n"
                    f"[Đọc thông báo gốc của Bộ Công Thương]"
                    f"({article_url})"
                ),
                "color": 3447003,
                "footer": {
                    "text": "Nguồn: Bộ Công Thương"
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        ]
    }

    response = requests.post(
        WEBHOOK_URL,
        json=payload,
        timeout=30
    )

    response.raise_for_status()
    print("Đã gửi thông tin lên Discord thành công.")


def main():
    print("Đang tìm thông tin giá xăng dầu...")

    title, article_url = find_latest_article()
    print("Đã tìm thấy:", title)
    print("Đường dẫn:", article_url)

    update_date, prices = extract_prices(article_url)

    send_discord(
        title,
        article_url,
        update_date,
        prices
    )


if __name__ == "__main__":
    main()
