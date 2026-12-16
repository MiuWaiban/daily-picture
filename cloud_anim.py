#!/usr/bin/env python3
"""天气云图动画：每小时抓一帧向日葵卫星中国区云图，晚间合成当天的云图动画 GIF。

两种模式：
  frame    抓当前云图（NICT 向日葵瓦片拼接裁中国区，缩到宽 720），
           存 cloud-anim/<YYYY-MM-DD>/<HH>.jpg（日期与小时均为北京时间）
  compose  把当天 frames 拼成 cloud-anim/<YYYY-MM-DD>.gif（每帧 0.4 秒，循环播放），
           并更新 README 的 CLOUDANIM 标记区（今日动画 + 归档列表）；
           帧数不足 2 时跳过 GIF 生成，只更新说明文字，流程不报错。

用法：python3 cloud_anim.py frame|compose [YYYY-MM-DD]（日期缺省为北京时间今天）
依赖：Pillow（云图拼接与 GIF 合成）。
"""
import datetime
import io
import json
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
UA = {"User-Agent": "Mozilla/5.0 (daily-picture bot)"}
CST = datetime.timezone(datetime.timedelta(hours=8))
FRAME_W = 720


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_cloud_image():
    """向日葵气象卫星（Himawari-9）真彩色云图裁中国区，返回 (PIL Image, 卫星时间 UTC 字符串)。

    与 fetch_daily.py 的 fetch_cloud 同口径：16 瓦片拼 2200×2200 全圆盘，裁 (180,210,1080,830)。
    """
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
    crop = canvas.crop((180, 210, 1080, 830))
    h = round(crop.height * FRAME_W / crop.width)
    return crop.resize((FRAME_W, h)), date


def stamp_time(img, text):
    """左下角加一条半透明时间条，让动画里能看出每帧的时刻。"""
    from PIL import Image, ImageDraw, ImageFont
    img = img.convert("RGB")
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
    except Exception:
        font = ImageFont.load_default()
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    tw = d.textlength(text, font=font)
    d.rectangle([0, img.height - 32, tw + 20, img.height], fill=(0, 0, 0, 140))
    d.text((10, img.height - 27), text, font=font, fill=(255, 255, 255, 255))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def do_frame(date_str):
    now = datetime.datetime.now(CST)
    img, sat_utc = fetch_cloud_image()
    sat_cst = (datetime.datetime.strptime(sat_utc, "%Y-%m-%d %H:%M:%S")
               + datetime.timedelta(hours=8))
    img = stamp_time(img, f"{sat_cst:%Y-%m-%d %H:%M} CST")
    dest = ROOT / "cloud-anim" / date_str / f"{now:%H}.jpg"
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, "JPEG", quality=85)
    print(f"frame saved {dest.relative_to(ROOT)} (satellite {sat_utc} UTC)")
    return dest


def cloudanim_section(date_str):
    lines = []
    gif_rel = f"cloud-anim/{date_str}.gif"
    frames = sorted((ROOT / "cloud-anim" / date_str).glob("*.jpg")) \
        if (ROOT / "cloud-anim" / date_str).is_dir() else []
    if (ROOT / gif_rel).exists():
        lines += [f"![{date_str} 云图动画]({gif_rel})", "",
                  f"**{date_str} 云图动画**：向日葵卫星中国区云图逐小时帧合成，共 {len(frames)} 帧，每帧 0.4 秒循环播放。", ""]
    elif frames:
        lines += [f"{date_str} 已收集 {len(frames)} 帧云图（{frames[0].stem}:00–{frames[-1].stem}:00），"
                  "今晚 23:47 合成动画。", ""]
    else:
        lines += [f"{date_str} 云图帧收集尚未开始，每小时第 47 分钟自动抓一帧，今晚 23:47 合成动画。", ""]
    gifs = sorted(ROOT.glob("cloud-anim/*.gif"), reverse=True)
    if gifs:
        lines += ["**动画归档**", ""]
        for g in gifs:
            lines.append(f"- [{g.stem} 云图动画](cloud-anim/{g.name})")
        lines += [""]
    return "\n".join(lines)


def update_readme(date_str):
    readme_path = ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    inner = cloudanim_section(date_str)
    start, end = "<!-- CLOUDANIM -->", "<!-- /CLOUDANIM -->"
    if start in readme and end in readme:
        a = readme.index(start) + len(start)
        b = readme.index(end)
        readme = readme[:a] + "\n" + inner + "\n" + readme[b:]
    else:
        block = ("## 天气云图动画\n\n"
                 "向日葵气象卫星中国区云图，每小时抓一帧，晚间合成当天的云图动画，看云系怎么移动。\n\n"
                 f"{start}\n{inner}\n{end}\n\n")
        anchor = "## 怎么跑的"
        readme = readme.replace(anchor, block + anchor, 1) if anchor in readme else readme + "\n" + block
    readme_path.write_text(readme, encoding="utf-8")
    print("README CLOUDANIM updated")


def do_compose(date_str):
    from PIL import Image
    frame_dir = ROOT / "cloud-anim" / date_str
    frames = sorted(frame_dir.glob("*.jpg")) if frame_dir.is_dir() else []
    if len(frames) < 2:
        print(f"only {len(frames)} frame(s) for {date_str}, skip GIF")
    else:
        imgs = [Image.open(f).convert("RGB") for f in frames]
        dest = ROOT / "cloud-anim" / f"{date_str}.gif"
        imgs[0].save(dest, "GIF", save_all=True, append_images=imgs[1:],
                     duration=400, loop=0, optimize=True)
        print(f"GIF saved {dest.relative_to(ROOT)} ({len(imgs)} frames, {dest.stat().st_size} bytes)")
    update_readme(date_str)


def compose_missing():
    """合成所有「有帧但还没 GIF」的日期（GitHub 定时延迟可能把 23:47 的合成推过午夜，
    按当天日期算会漏掉昨天；这里按帧目录逐个补，最新一天优先更新 README）。"""
    base = ROOT / "cloud-anim"
    dates = sorted((d.name for d in base.iterdir() if d.is_dir()), reverse=True) if base.is_dir() else []
    done = []
    for d in dates:
        frames = sorted((base / d).glob("*.jpg"))
        if len(frames) >= 2 and not (base / f"{d}.gif").exists():
            do_compose(d)
            done.append(d)
    if not done:
        # 没有待补的日期时，按今天更新一次 README 说明区
        do_compose(datetime.datetime.now(CST).strftime("%Y-%m-%d"))
    return done


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "frame"
    date_str = sys.argv[2] if len(sys.argv) > 2 else datetime.datetime.now(CST).strftime("%Y-%m-%d")
    if mode == "frame":
        do_frame(date_str)
    elif mode == "compose":
        if len(sys.argv) > 2:
            do_compose(date_str)
        else:
            compose_missing()
    else:
        print("usage: cloud_anim.py frame|compose [YYYY-MM-DD]")
        sys.exit(2)


if __name__ == "__main__":
    main()
