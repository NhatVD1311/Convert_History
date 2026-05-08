"""
Convert Chrome History file to CSV.

Cách dùng:
    python chrome_history_to_csv.py
    python chrome_history_to_csv.py "C:\\path\\to\\History" output.csv
"""

import csv
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone


def chrome_time_to_datetime(chrome_timestamp: int) -> str:
    """
    Chrome lưu thời gian dưới dạng microseconds kể từ 1601-01-01 (UTC).
    Hàm này convert sang chuỗi datetime dễ đọc theo giờ địa phương.
    """
    if not chrome_timestamp:
        return ""
    epoch_start = datetime(1601, 1, 1, tzinfo=timezone.utc)
    dt_utc = epoch_start + timedelta(microseconds=chrome_timestamp)
    # Đổi sang giờ địa phương của máy đang chạy
    dt_local = dt_utc.astimezone()
    return dt_local.strftime("%Y-%m-%d %H:%M:%S")


def default_history_path() -> str:
    """Trả về đường dẫn History mặc định trên Windows."""
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        return os.path.join(
            local_appdata, "Google", "Chrome", "User Data", "Default", "History"
        )
    # Fallback cho trường hợp chạy thử trên môi trường khác
    return os.path.expanduser(
        "~/AppData/Local/Google/Chrome/User Data/Default/History"
    )


def export_history(history_path: str, output_csv: str) -> int:
    """Đọc Chrome History và ghi ra CSV. Trả về số dòng đã ghi."""

    if not os.path.isfile(history_path):
        raise FileNotFoundError(f"Không tìm thấy file: {history_path}")

    # Chrome lock file khi đang chạy → copy sang temp rồi đọc bản copy
    with tempfile.NamedTemporaryFile(delete=False, suffix=".sqlite") as tmp:
        tmp_path = tmp.name
    shutil.copy2(history_path, tmp_path)

    try:
        # immutable=1 + uri=True để mở read-only, tránh ghi đè
        conn = sqlite3.connect(f"file:{tmp_path}?immutable=1", uri=True)
        cursor = conn.cursor()

        query = """
            SELECT
                urls.url,
                urls.title,
                urls.visit_count,
                urls.typed_count,
                urls.last_visit_time
            FROM urls
            ORDER BY urls.last_visit_time DESC
        """

        cursor.execute(query)
        rows = cursor.fetchall()

        with open(output_csv, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(
                ["last_visit", "title", "url", "visit_count", "typed_count"]
            )
            for url, title, visit_count, typed_count, last_visit_time in rows:
                writer.writerow(
                    [
                        chrome_time_to_datetime(last_visit_time),
                        title or "",
                        url,
                        visit_count,
                        typed_count,
                    ]
                )

        conn.close()
        return len(rows)

    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


def main():
    args = sys.argv[1:]
    history_path = args[0] if len(args) >= 1 else default_history_path()
    output_csv = args[1] if len(args) >= 2 else "chrome_history.csv"

    print(f"Đang đọc: {history_path}")
    print(f"Xuất ra:  {output_csv}")

    try:
        count = export_history(history_path, output_csv)
        print(f"Xong! Đã xuất {count} dòng.")
    except FileNotFoundError as e:
        print(f"Lỗi: {e}")
        sys.exit(1)
    except sqlite3.OperationalError as e:
        print(f"Lỗi đọc database: {e}")
        print("Gợi ý: Hãy đóng Chrome rồi chạy lại.")
        sys.exit(1)


if __name__ == "__main__":
    main()