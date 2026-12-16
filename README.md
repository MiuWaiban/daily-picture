# 每日一图

每天自动收两张图：NASA 每日天文图（APOD）和 Bing 每日壁纸。一天一页，带说明和出处，攒成一本按日期翻的图册。

<!-- TODAY -->
## 今日 · 2026-12-16

![NASA · Filaments on the Rotating Sun](pictures/2026-12-16-nasa.jpg)

**NASA 每日天文图：Filaments on the Rotating Sun**

![Bing · 白雪与山辉](pictures/2026-12-16-bing.jpg)

**Bing 每日壁纸：白雪与山辉**

![向日葵卫星中国区云图](pictures/2026-12-16-cloud.jpg)

**每日云图：向日葵卫星中国区（北京时间 12:50）**

[查看 2026-12-16 完整说明](daily/2026/12/2026-12-16.md)

<!-- /TODAY -->

## 归档

<!-- ARCHIVE -->
### 2026-12

- [2026-12-16](daily/2026/12/2026-12-16.md)

<!-- /ARCHIVE -->

## 天气云图动画

向日葵气象卫星中国区云图，每小时抓一帧，晚间合成当天的云图动画，看云系怎么移动。

<!-- CLOUDANIM -->
2026-12-16 已收集 1 帧云图（18:00–18:00），今晚 23:47 合成动画。

<!-- /CLOUDANIM -->

## 怎么跑的

GitHub Actions 每天北京时间 12:37 自动抓取（这个时间 NASA 当天的新图和 Bing 当天的壁纸都已更新），把图片存进 `pictures/`、当天说明写进 `daily/`，并更新本页。脚本只用 Python 标准库，见 `fetch_daily.py`；某个图源当天抓取失败时另一张照常收录，不会整天开天窗。

图片版权归原作者：NASA 图多为公共领域，Bing 壁纸版权归摄影师，页面中均保留署名。
