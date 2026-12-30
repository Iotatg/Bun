# AERA — Sound, made visible.

参考短视频（WebLove《3D Product Website Design Made with Claude AI》）里的极简 3D 产品官网，
用 **Pano 语言** 重做了一遍：暖灰纸面、左侧巨大的圆形产品视窗（玻璃胶囊 + 24K 铜线圈）、
右侧黑色黑曜石球、十字对位标记与右上角晶体徽标；滚动后是宣言、结构拆解、暗场声学、参数与预订。

- 服务端与 API：`server.pn`（Pano 语言，`pano:web` + `pano:kit/server`）
- 页面：`views/index.html`
- 交互与视觉：`assets/styles.css`、`assets/app.js`
- 字体与三张产品渲染图已内嵌在 `assets/embedded.css`（data URI），所以 Pano 的静态文本响应即可完整加载，无外部依赖、无 CDN。

## 运行

```bash
cd /workspace/aura-site
./run.sh                 # 默认 http://127.0.0.1:8088
./run.sh --port 9000     # 换端口
```

等价于：

```bash
PYTHONPATH=/root/work/pano-src/pano python3 -m pano server.pn --port 8088
```

## 路由（全部由 Pano 语言处理）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 首页 HTML（`views/index.html`） |
| GET | `/assets/*` | CSS / JS 静态文件 |
| GET | `/api/product` | 产品名、价格、版本数量、规格表、实时预订数 |
| POST | `/api/reserve` | `{"email":"..."}` → 返回排队序号；追加写入 `data/reservations.txt` |
| GET | `/api/health` | `{"ok":true,"service":"aera-site","language":"pano"}` |

预订逻辑：校验邮箱、同邮箱重复提交返回原序号、满 500 件返回 409、成功后页面显示
“Reserved. You are No. 001 in line”。

## 页面与交互

1. **Hero** — 圆形产品视窗（鼠标视差倾斜 + 内部图像位移 + 玻璃高光/旋转虚线外环）、
   黑曜石球（悬浮 + 白色光晕 + 独立视差）、十字定位符、竖排微文案、滚动提示。
2. **01 Philosophy** — 大字标题逐行遮罩揭示：`Sound, made visible.`，四项数据（24K / 360° / 40h / 0.003%）。
3. **02 Anatomy** — 吸顶微距铜线圈图 + 三个可交互热点；悬停/点击右侧条目点亮对应热点与标注。
4. **03 Acoustics** — 深色区：描边大字跑马灯、`The sound in the dark.`、圆形暗场产品图与光晕；
   导航栏经过深色区时自动切换为深色玻璃样式。
5. **04 Specification + Reserve** — 规格表由 `/api/product` 填充；黑色预订卡片提交到 Pano API。
6. **Footer** — 通栏巨型 `AERA` 字标；页脚注明 “Site & API built in the Pano language”。

响应式：1080px 与 760px 断点，移动端隐藏导航/竖排标签、重排单列、重新定位圆窗与黑球。
支持 `prefers-reduced-motion`。

## 部署（GitHub Pages 免费域名）

- 源码在仓库 `examples/aera-site/`（Main 分支）。
- 静态版发布在 `gh-pages` 分支根目录（`index.html` + `assets/`），GitHub Pages 地址：
  **https://iotatg.github.io/Pano/**
- 静态版下页面、字体、产品图、视差与滚动动效全部可用；`/api/*` 只在运行 `server.pn` 时存在，
  所以 Pages 上的预订表单会提示改邮件联系，规格表使用页面内置的静态内容。
- 相对路径（`assets/...`、`api/...`）让同一份页面既能在 `http://127.0.0.1:8088/` 运行，
  也能在 `/Pano/` 子路径下运行。

## 验证

- 1440×900 首屏：`preview.png`；390×844 移动端首屏：`preview-mobile.png`
- `GET /` 200（15613 bytes）、`/assets/styles.css` 200、`/assets/embedded.css` 200、`/assets/app.js` 200
- `GET /api/product` 返回完整规格与 `reserved`；`POST /api/reserve` 正常、非法邮箱返回 400、重复邮箱幂等
- Playwright 端到端：填写邮箱 → 点击 → 显示 `Reserved. You are No. 001 in line — watch your inbox.`，
  计数变为 `1 / 500 reserved`，按钮变为 ✓；浏览器控制台无错误
