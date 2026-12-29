# V2EX 自动签到

[一键导入 Stash](https://link.stash.ws/install-override/raw.githubusercontent.com/SivonLi/proxy-config/configs/stash/v2ex-checkin.stoverride)。导入后在覆写页面启用“V2EX 自动签到”，配置 Cookie 后应用配置即可。

也可以在 Stash 的覆写页面通过 URL 导入：

```text
https://raw.githubusercontent.com/SivonLi/proxy-config/configs/stash/v2ex-checkin.stoverride
```

## 获取与配置 Cookie

提供两种方式，任选其一即可：

### 方式一：覆写参数填入（无需 MitM，推荐）

1. 在桌面浏览器登录 [V2EX](https://www.v2ex.com)。
2. 打开开发者工具（F12）→ `Application` / `存储` → `Cookies` → `https://www.v2ex.com`，找到 `A2` 并复制其值（也可从 Network 请求头复制完整 `Cookie`）。
3. 在 Stash 中打开“V2EX 自动签到”覆写的**参数**页面，粘贴到 **V2EX Cookie**（直接填 `A2` 值、`A2=...` 或完整 `Cookie` 均可），保存并应用。

> 覆写参数仅保存在本机，不会随覆写文件导出，远程更新覆写时也会保留已填内容。

### 方式二：MitM 自动捕获（适合 iOS 等不便复制 Cookie 的设备）

1. 留空覆写参数中的 **V2EX Cookie**，保持 **自动捕获 Cookie（需 MitM）** 为开启状态。
2. 确保 Stash 已开启 MitM 并信任 CA 证书。
3. 使用浏览器登录 V2EX 后，访问一次 [每日登录奖励页面](https://www.v2ex.com/mission/daily)。
4. 收到“Cookie 已保存”通知即完成；之后可以在覆写参数中关闭自动捕获开关。

当覆写参数中已填写 **V2EX Cookie** 时，签到任务优先使用参数值；留空时使用自动捕获并保存在 `$persistentStore`（键名 `v2ex.checkin.cookie`）中的 Cookie。

## 覆写参数说明

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `V2EX Cookie` | 空 | 完整 Cookie 或 `A2` 值；留空时使用 MitM 捕获的 Cookie |
| `签到时间（Cron）` | `5 9 * * *` | 每天 09:05 执行；支持 5 位或 6 位 Cron 表达式 |
| `通知策略` | `每次通知` | 可选：每次通知、仅签到成功或异常、仅异常时通知、关闭通知 |
| `自动捕获 Cookie（需 MitM）` | 开启 | 访问 `/mission/daily` 时自动捕获并更新登录 Cookie |

V2EX 每日登录奖励按 **UTC 00:00（北京时间 08:00）** 刷新，建议将 Cron 时间设置在 `08:00` 之后。

## 签到流程与手动测试

脚本执行时会依次访问 `https://www.v2ex.com/mission/daily` 提取 `once` 参数、请求 `/mission/daily/redeem?once=...` 领取奖励、重新校验页面状态，并在签到成功后尝试读取 `/balance` 展示本次获得的铜币与当前余额。

导入并启用覆写后，可以在 Stash 的 **脚本 → 定时任务** 中找到 `v2ex-checkin`，手动点击运行一次，通过系统通知和脚本日志确认签到结果。

## 常见问题

- **提示 Cookie 已失效**：V2EX 登录态过期或重新登录后旧 `A2` 失效，按上述方式重新填入或访问 `/mission/daily` 更新即可。
- **提示触发安全校验（Cloudflare 403/503）**：当前代理节点 IP 被 Cloudflare 拦截，在 Stash 中为 V2EX 切换其他节点后重试。
- **定时任务未执行**：Stash 定时脚本仅在 Stash 处于运行状态时触发；iOS 端还受系统后台唤醒限制。

配置字段依据 [Stash 覆写文档](https://stash.wiki/configuration/override)、[定时脚本文档](https://stash.wiki/script/cron)和 [脚本接口文档](https://stash.wiki/script/syntax-and-interface)。
