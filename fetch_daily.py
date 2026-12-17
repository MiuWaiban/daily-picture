#!/usr/bin/env python3
"""每日一图：抓取 NASA 每日天文图与 Bing 每日壁纸，生成当天的归档页并更新 README。

只用标准库。运行后在仓库根目录生成：
  daily/YYYY/MM/YYYY-MM-DD.md   当天归档页
  pictures/YYYY-MM-DD-nasa.jpg  NASA 图（视频日则不下载图）
  pictures/YYYY-MM-DD-bing.jpg  Bing 图
README 中 <!-- TODAY --> 与 <!-- /TODAY --> 之间替换为当天内容，
<!-- ARCHIVE --> 与 <!-- /ARCHIVE --> 之间维护归档索引（按日期倒序）。
"""
import datetime
import json
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
UA = {"User-Agent": "Mozilla/5.0 (daily-picture bot)"}
CST = datetime.timezone(datetime.timedelta(hours=8))


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def download(url, dest):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return len(data)


def fetch_nasa(today):
    """返回 dict 或 None。先试官方 API，失败则抓 APOD 页面兜底。"""
    out = None
    try:
        d = get_json(
            "https://api.nasa.gov/planetary/apod?api_key=DEMO_KEY&date=" + today
        )
        if d.get("date") != today:
            raise ValueError(
                f"APOD API returned date {d.get('date')!r}, expected {today}"
            )
        out = {
            "date": d.get("date", ""),
            "title": d.get("title", ""),
            "explanation": (d.get("explanation") or "").strip(),
            "media_type": d.get("media_type", "image"),
            "copyright": (d.get("copyright") or "").strip(),
            "image": None,
            "page": "https://apod.nasa.gov/apod/ap" + d.get("date", "").replace("-", "")[2:] + ".html",
            "_url": d.get("hdurl") or d.get("url", ""),
        }
    except Exception as e:
        print("NASA API failed, scraping page instead:", e)
        out = scrape_apod(today)
    if not out:
        return None
    if out["media_type"] == "image" and out.get("_url"):
        dest = ROOT / "pictures" / f"{today}-nasa.jpg"
        try:
            n = download(out["_url"], dest)
            out["image"] = f"../../pictures/{dest.name}"
            print(f"NASA image saved {n} bytes")
        except Exception as e:
            print("NASA image download failed:", e)
    elif out.get("_url"):
        out["video_url"] = out["_url"]
    return out


def scrape_apod(today):
    """抓指定日期的 APOD 页面（apYYMMDD.html 会跳到当天的 NASA Science 文章）。

    2026-12-17 首跑教训：旧兜底抓 astropix.html 当前页并取 og:image，
    结果日期错位一天、图还是站点通用图，与标题对不上。现改为：
    只认页面正文里 cds/apod 路径的原图，并核对页面 Date 与目标日期一致，
    对不上就返回 None（当天只出 Bing 与云图），绝不把昨天的图写成今天的。
    """
    import html as html_mod
    import re
    dated_url = "https://apod.nasa.gov/apod/ap" + today[2:].replace("-", "") + ".html"
    try:
        # apYYMMDD.html 现会跳到 APOD 当前页；靠下面的 Date 核对保证不错位
        req = urllib.request.Request(dated_url, headers=UA)
        page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    except Exception as e:
        print("APOD scrape failed:", e)
        return None
    def clean(s):
        return html_mod.unescape(re.sub(r"<[^>]+>", "", s)).strip()
    text = clean(page)
    m_date = re.search(r"Date\s*:?\s*([A-Z][a-z]+ \d{1,2}, \d{4})", text)
    if not m_date:
        print("APOD scrape: no Date field on page, refusing to guess")
        return None
    page_date = datetime.datetime.strptime(m_date.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
    if page_date != today:
        print(f"APOD scrape: page date {page_date} != {today}, refusing mismatched page")
        return None
    h2s = [clean(x) for x in re.findall(r"<h2[^>]*>(.*?)</h2>", page, re.S)]
    title = next((t for t in h2s if t and t != "Suggested Searches"), "Astronomy Picture of the Day")
    explanation = ""
    for p in re.findall(r"<p[^>]*>(.*?)</p>", page, re.S):
        t = clean(p)
        if t.startswith("Explanation:"):
            explanation = t[len("Explanation:"):].strip()
            break
    # 只取正文 APOD 原图：cds/apod 路径且落在目标年月目录下，取最大宽度一档。
    # 不用 og:image——2026-12-17 首跑实锤它是站点通用图（6 月的 eagle.jpg），
    # 与当天标题对不上；正文里同一张原图会出现多档尺寸，通用图不在当月目录。
    month_name = datetime.datetime.strptime(today, "%Y-%m-%d").strftime("%B").lower()
    candidates = []
    for u in re.findall(
        r"https://assets\.science\.nasa\.gov/dynamicimage/assets/science/cds/apod/[^\"'\s<>]+",
        page,
    ):
        u = html_mod.unescape(u)
        if f"/apod/{today[:4]}/{month_name}/" in u:
            w = re.search(r"[?&]w=(\d+)", u)
            candidates.append((int(w.group(1)) if w else 0, u))
    img_url = max(candidates)[1] if candidates else ""
    if not img_url:
        print("APOD scrape: no cds/apod image on page (video day or layout change)")
        return None
    m_credit = re.search(r"Credit & Copyright\s*:?\s*([^\n|]+?)\s*(?:Authors|Date|$)", text)
    return {
        "date": page_date,
        "title": title,
        "explanation": explanation,
        "media_type": "image",
        "copyright": m_credit.group(1).strip() if m_credit else "",
        "image": None,
        "page": dated_url,
        "_url": img_url,
    }


def fetch_bing(today):
    try:
        d = get_json("https://www.bing.com/HPImageArchive.aspx?format=js&idx=0&n=1&mkt=zh-CN")
        img = d["images"][0]
    except Exception as e:
        print("Bing fetch failed:", e)
        return None
    urlbase = img.get("urlbase", "")
    candidates = []
    if urlbase:
        candidates.append("https://www.bing.com" + urlbase + "_UHD.jpg")
    if img.get("url"):
        candidates.append("https://www.bing.com" + img["url"])
    dest = ROOT / "pictures" / f"{today}-bing.jpg"
    saved = None
    for u in candidates:
        try:
            n = download(u, dest)
            if n > 20000:
                saved = f"../../pictures/{dest.name}"
                print(f"Bing image saved {n} bytes from {u}")
                break
        except Exception as e:
            print("Bing candidate failed:", u, e)
    return {
        "title": img.get("title", ""),
        "copyright": img.get("copyright", ""),
        "image": saved,
    }


def fetch_cloud(today):
    """向日葵气象卫星（Himawari-9）真彩色云图，裁中国区。数据源 NICT 公开瓦片。"""
    try:
        import io
        from PIL import Image
        latest = get_json("https://himawari8.nict.go.jp/img/D531106/latest.json")
        date = latest["date"]  # UTC，如 2026-12-16 04:50:00
        y, m, d = date[:4], date[5:7], date[8:10]
        hhmmss = date[11:13] + date[14:16] + "00"
        canvas = Image.new("RGB", (2200, 2200))
        for ty in range(4):
            for tx in range(4):
                u = f"https://himawari8.nict.go.jp/img/D531106/4d/550/{y}/{m}/{d}/{hhmmss}_{tx}_{ty}.png"
                req = urllib.request.Request(u, headers=UA)
                data = urllib.request.urlopen(req, timeout=30).read()
                canvas.paste(Image.open(io.BytesIO(data)).convert("RGB"), (tx * 550, ty * 550))
        crop = canvas.crop((180, 210, 1080, 830)).resize((1200, 827))
        dest = ROOT / "pictures" / f"{today}-cloud.jpg"
        dest.parent.mkdir(parents=True, exist_ok=True)
        crop.save(dest, "JPEG", quality=88)
        cst = (datetime.datetime.strptime(date, "%Y-%m-%d %H:%M:%S")
               + datetime.timedelta(hours=8)).strftime("%H:%M")
        print(f"Cloud image saved, satellite time {date} UTC")
        return {"image": f"../../pictures/{dest.name}", "time_cst": cst, "date_utc": date}
    except Exception as e:
        print("Cloud fetch failed:", e)
        return None


def day_page(today, nasa, bing, cloud=None):
    lines = [f"# {today} 每日一图", ""]
    if nasa:
        lines += [f"## NASA 每日天文图 · {nasa['title']}", ""]
        if nasa["image"]:
            lines += [f"![{nasa['title']}]({nasa['image']})", ""]
        elif nasa.get("video_url"):
            lines += [f"今天 APOD 是视频：[观看]({nasa['video_url']})", ""]
        if nasa["explanation"]:
            lines += [nasa["explanation"], ""]
        meta = f"APOD 日期 {nasa['date']}"
        if nasa["copyright"]:
            meta += f" · © {nasa['copyright']}"
        meta += f" · [原文页面]({nasa['page']})"
        lines += [meta, ""]
    if bing:
        lines += [f"## Bing 每日壁纸 · {bing['title']}", ""]
        if bing["image"]:
            lines += [f"![{bing['title']}]({bing['image']})", ""]
        if bing["copyright"]:
            lines += [f"© {bing['copyright']}", ""]
    if cloud:
        lines += ["## 每日云图 · 向日葵卫星中国区", ""]
        lines += [f"![向日葵卫星中国区云图]({cloud['image']})", ""]
        lines += [f"日本向日葵-9 气象卫星真彩色全圆盘图裁切中国区，拍摄于北京时间 {cloud['time_cst']}（UTC {cloud['date_utc']}）。白色为云与积雪，台风季可看气旋结构。数据源：NICT Himawari 实时影像。", ""]
    if not nasa and not bing and not cloud:
        lines += ["今天图源都抓取失败，明天再试。", ""]
    return "\n".join(lines)


def today_section(today, nasa, bing, page_rel, cloud=None):
    lines = [f"## 今日 · {today}", ""]
    if nasa and nasa["image"]:
        lines += [f"![NASA · {nasa['title']}](pictures/{today}-nasa.jpg)", "",
                  f"**NASA 每日天文图：{nasa['title']}**", ""]
    if bing and bing["image"]:
        lines += [f"![Bing · {bing['title']}](pictures/{today}-bing.jpg)", "",
                  f"**Bing 每日壁纸：{bing['title']}**", ""]
    if cloud and cloud["image"]:
        lines += [f"![向日葵卫星中国区云图](pictures/{today}-cloud.jpg)", "",
                  f"**每日云图：向日葵卫星中国区（北京时间 {cloud['time_cst']}）**", ""]
    lines += [f"[查看 {today} 完整说明]({page_rel})", ""]
    return "\n".join(lines)


def replace_between(text, start, end, inner):
    a = text.index(start) + len(start)
    b = text.index(end)
    return text[:a] + "\n" + inner + "\n" + text[b:]


def main():
    today = datetime.datetime.now(CST).strftime("%Y-%m-%d")
    y, m, _ = today.split("-")
    nasa = fetch_nasa(today)
    bing = fetch_bing(today)
    cloud = fetch_cloud(today)
    page_rel = f"daily/{y}/{m}/{today}.md"
    page_path = ROOT / page_rel
    page_path.parent.mkdir(parents=True, exist_ok=True)
    page_path.write_text(day_page(today, nasa, bing, cloud), encoding="utf-8")
    print("wrote", page_rel)

    readme_path = ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    readme = replace_between(readme, "<!-- TODAY -->", "<!-- /TODAY -->",
                             today_section(today, nasa, bing, page_rel, cloud))
    # 归档索引：重建全部 daily 页链接，倒序
    pages = sorted(ROOT.glob("daily/*/*/*.md"), reverse=True)
    idx_lines = []
    cur_month = None
    for p in pages:
        rel = p.relative_to(ROOT).as_posix()
        date = p.stem
        month = date[:7]
        if month != cur_month:
            idx_lines += [f"### {month}", ""]
            cur_month = month
        idx_lines.append(f"- [{date}]({rel})")
    readme = replace_between(readme, "<!-- ARCHIVE -->", "<!-- /ARCHIVE -->",
                             "\n".join(idx_lines) + "\n")
    readme_path.write_text(readme, encoding="utf-8")
    print("README updated")
    if not nasa and not bing and not cloud:
        sys.exit(1)


if __name__ == "__main__":
    main()
