# Surge 配置

[surge.conf](surge.conf) 按 [Stash 主配置](../stash/stash.yaml)移植，分流、DNS、策略组、拦截与公司域名处理保持一致。字段依据 [Surge 官方手册](https://manual.nssurge.com/)（2026-11 版本）。

适用版本：**Surge iOS 6.0+ / Surge Mac 6.11+**。早期版本会忽略部分参数（如 `block-quic` 的自适应模式），但不会导致配置无法加载。

## 导入

1. 下载 `surge.conf`，放入 Surge 配置目录（iOS：iCloud Drive / Surge；Mac：配置文件夹），在 Surge 中选为当前配置。
2. 确认设备能访问 Sub-Store：`订阅节点` 组从 `http://sub.store/download/collection/Subscribe?target=Surge` 读取节点，每 24 小时更新一次。Sub-Store 输出 `target=Surge` 时会转换为 Surge 节点格式，Surge 不支持的协议节点会被跳过。
3. 启动 Surge，在“外部资源”中等待 46 个规则集与节点列表下载完成。
4. 在“默认代理”选择地区，初始为香港。“其他地区”首次使用时手动选择节点。
5. **Surge Mac** 需开启“增强模式”；只用系统代理时，部分应用与 UDP 流量不会进入 Surge。

```text
https://raw.githubusercontent.com/SivonLi/proxy-config/configs/surge/surge.conf
https://raw.githubusercontent.com/SivonLi/proxy-config/configs/surge/aTrust.sgmodule
```

主配置不使用 `#!MANAGED-CONFIG`，更新时重新下载覆盖即可，UI 中的选择会按策略组名保留。

## 与 Stash 的对应关系

| Stash | Surge |
| --- | --- |
| `proxy-providers` + `Subscribe.stoverride` | 隐藏的 `订阅节点` 组，`policy-path` 指向 Sub-Store |
| 地区组 `include-all` + `filter` | `include-other-group="订阅节点"` + `policy-regex-filter`，正则从 Stash 原样移植 |
| 地区组中的 `REJECT` 空组保护 | 地区组显式成员 `REJECT`。Surge 遇到空组会替换为 DIRECT，这里用 REJECT 保持“无节点即拒绝” |
| `lazy: true` | Surge 测速本身是惰性的：只有组被使用且结果超过 `interval` 才重新测速 |
| `rule-providers`（Clash 格式） | Sukka 的 Surge 原生格式 `ruleset.skk.moe/List/…`，大型域名集使用 `DOMAIN-SET` |
| inline `rule-providers` | `[Ruleset 公司域名]`、`[Ruleset 1Password]`、`[Ruleset Lark域名]` 内联集合 |
| `pre-matching` 拦截 + 排除公司域名 | `AND,((…),(NOT,((RULE-SET,公司域名)))),REJECT,pre-matching` |
| `nameserver-policy: system` | `[Host]` 中 `server:system` |
| `fake-ip-filter` | `always-real-ip`（公司、局域网保留后缀、Sukka 的常用真实 IP 列表） |
| `aTrust.stoverride` | `aTrust.sgmodule` |
| `icon` | `icon-url`，复用仓库中 Stash 的图标；`category` 将组分为“分流 / 地区”两栏 |

Stash 的 `DST-PORT,53,REJECT,pre-matching` 在 Surge 中拆成两部分：`hijack-dns = *:53` 把应用写死的 UDP 明文 DNS 接管成 Fake IP 应答；剩余进入分流的 53 端口连接（TCP DNS 等）由 `DEST-PORT,53,REJECT` 拒绝。

`awavenue` 改用秋风官方的 Surge `RULE-SET` 格式，通过 jsDelivr 下载，避免 raw.githubusercontent.com 在国内直连不稳定。

## 用上的 Surge 新特性

- **预匹配拒绝**（`pre-matching`）：广告、追踪、钓鱼集合在 DNS 阶段直接返回无记录，TCP 在握手阶段直接 RST，不建连、不进分流引擎。条件用逻辑规则排除公司域名。含 `URL-REGEX` / `PROCESS-NAME` / `USER-AGENT` / `PROTOCOL` 的集合无法预匹配，改为普通匹配。
- **`extended-matching`**：拦截、AI、测速集合额外匹配 TLS SNI 与 HTTP Host，应用直连 IP 时也能识别。
- **`DOMAIN-SET`**：37 万条拦截域名编译为磁盘索引，内存占用远低于普通规则。
- **策略包含** `include-other-group` + `policy-regex-filter`：节点只下载一次，各地区组按名称引用。
- **`evaluate-before-use`**：地区组首次使用时先等测速，不会先走成员列表里的 REJECT。
- **`block-quic` 自适应**（iOS 6.0 / Mac 6.11）：经代理的 QUIC 先阻止，客户端能回落 TCP 就保持阻止，纯 QUIC 应用自动放行。
- **`FINAL,…,dns-failed`**：本地 DNS 失败时交给代理远端解析，而不是请求直接报错。
- **策略组 `category`、`icon-url`**：iOS 顶部分类切换，Mac 菜单折叠。
- **`#!FORBIDDEN-AUTO-UPGRADE smart-group`**：禁止 Surge 把地区 `url-test` 自动升级为 Smart 组（Smart 组会忽略 REJECT 成员，并且固定每 5 分钟测速）。

## 稳定与省电

- 手动组不测速；7 个地区 `url-test` 与 6 个流媒体 `fallback` 仅在使用时、结果超过 600 秒才测速，网络切换时重新测速。`tolerance=50` 避免节点来回跳。
- 测速使用 HTTP 204：代理用 `gstatic`，DIRECT 用 `connect.rom.miui.com`，没有目标端 TLS 握手。
- DNS 只配置一个 DoH 上游。Surge 会并发查询所有上游，多配一个就多一份请求；乐观缓存在过期时先用旧结果、后台刷新。
- 全部域名规则在 IP 规则之前；首个需要 IP 的规则只解析一次，后续 IP 规则全部 `no-resolve` 复用结果。
- 规则集、节点列表每 24 小时更新一次并缓存在本地；关闭 GeoIP 数据库自动下载（规则没有用到 GEOIP）。
- iOS 关闭 Wi-Fi 助理与“全部混合网络”，避免同时维持 Wi-Fi 与蜂窝连接。
- `loglevel = warning`，日常不要开 verbose。
- 不启用 MitM、脚本和 URL 重写，没有 HTTPS 解密开销。

Sukka 提到大型拦截集合主要建议在 Mac 上使用；在 iOS 上 `DOMAIN-SET` 会使用磁盘索引，但首次下载约 8 MB。若 iOS 内存或耗电不理想，可以先注释掉 `reject_phishing` 再观察。

## 公司内网（Mac）

[aTrust.sgmodule](aTrust.sgmodule) 与 Stash 版本对应：

- `zju-connect` 进程与 `vpn.guorenpcic.com` 直连；公司域名和 5 个公司网段走本机 SOCKS5 `aTrust`（127.0.0.1:11080）。
- 模块重写 `always-real-ip`，去掉公司域名，让公司请求拿到 Fake IP，TCP 请求携带域名交给 zju-connect。
- `aTrust` 节点定义在主配置 `[Proxy]` 中（模块不能新增策略），不加入任何组，不参与测速；未启用模块时不会被使用。
- 模块标注 `#!system=mac`。主配置 `skip-proxy` 没有包含 10.0.0.0/8 和 172.16.0.0/12，公司网段会进入规则。

在 Surge Mac 的“模块”中添加本地模块或 URL 并启用，再开启增强模式。

## 检查

```bash
python3 surge/check_config.py            # 结构、引用、循环、规则顺序、地区过滤
python3 surge/check_config.py --online   # 额外下载 46 个远程规则集
```

检查脚本只做静态解析，不能替代 Surge 自身的配置校验。首次导入后请在 Surge 中确认：

- 配置加载没有警告，“外部资源”全部下载成功；
- 各地区组都有节点，测速结果正常；
- 公司域名、Apple、AI、流媒体在“最近请求”中命中预期策略。

本仓库尚未在真实 Surge 上运行过，iOS 与 Mac 的实际内存占用和耗电都未实测。
