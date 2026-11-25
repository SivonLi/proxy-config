"""Surge 配置静态检查：结构、引用、规则顺序与地区过滤；--online 额外检查远程规则可用性。

用法：
    python surge/check_config.py
    python surge/check_config.py --online
"""
import argparse
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILTIN = {"DIRECT", "REJECT", "REJECT-DROP", "REJECT-NO-DROP", "REJECT-TINYGIF"}
IP_TYPES = {"IP-CIDR", "IP-CIDR6", "GEOIP", "IP-ASN"}
REGIONS = ["香港", "日本", "美国", "新加坡", "台湾", "韩国", "欧洲"]


def parse(path):
    sections, cur = {}, None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";", "//")):
            continue
        m = re.fullmatch(r"\[(.+)\]", line)
        if m:
            cur = m.group(1)
            sections.setdefault(cur, [])
            continue
        if cur:
            sections[cur].append(line)
    return sections


def split_params(body):
    """按逗号切分，忽略引号与括号内的逗号。"""
    out, buf, depth, quote = [], "", 0, None
    for ch in body:
        if quote:
            buf += ch
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(buf.strip())
            buf = ""
        else:
            buf += ch
    out.append(buf.strip())
    return out


def load_groups(sec):
    groups = {}
    for line in sec["Proxy Group"]:
        name, body = line.split("=", 1)
        parts = split_params(body)
        members = [p for p in parts[1:] if "=" not in p]
        params = dict(p.split("=", 1) for p in parts[1:] if "=" in p)
        groups[name.strip()] = {"type": parts[0], "members": members, "params": params}
    return groups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--online", action="store_true")
    args = ap.parse_args()
    errors = []
    sec = parse(ROOT / "surge.conf")
    mod = parse(ROOT / "aTrust.sgmodule")
    proxies = {l.split("=", 1)[0].strip() for l in sec.get("Proxy", [])}
    groups = load_groups(sec)
    policies = BUILTIN | proxies | set(groups)
    inline = {k[len("Ruleset "):] for k in sec if k.startswith("Ruleset ")}

    # 1. 组成员引用存在，且无循环
    for name, g in groups.items():
        for m in g["members"]:
            if m not in policies:
                errors.append(f"组 {name} 引用未知策略 {m}")
        for inc in g["params"].get("include-other-group", "").strip('"').split(","):
            if inc and inc not in groups:
                errors.append(f"组 {name} include 未知组 {inc}")

    def visit(n, stack):
        if n in stack:
            errors.append("策略组循环：" + " -> ".join(stack + [n]))
            return
        g = groups.get(n)
        if not g:
            return
        nxt = g["members"] + [x for x in g["params"].get("include-other-group", "").strip('"').split(",") if x]
        for m in nxt:
            visit(m, stack + [n])
    for n in groups:
        visit(n, [])

    # 2. 地区组：url-test、显式 REJECT、过滤正则可编译且匹配示例
    samples = {"香港": "🇭🇰 香港 01", "日本": "JP Tokyo 02", "美国": "US-LosAngeles", "新加坡": "SG 03",
               "台湾": "台湾 TW", "韩国": "KR Seoul", "欧洲": "UK London"}
    for r in REGIONS:
        g = groups[r]
        if g["type"] != "url-test" or "REJECT" not in g["members"]:
            errors.append(f"地区组 {r} 必须是 url-test 且显式包含 REJECT")
        rx = re.compile(g["params"]["policy-regex-filter"].replace("(?i)", ""), re.I)
        if not rx.search(samples[r]):
            errors.append(f"地区组 {r} 过滤无法匹配示例 {samples[r]}")
        if rx.search("DIRECT") or rx.search("aTrust"):
            errors.append(f"地区组 {r} 过滤会匹配 DIRECT/aTrust")
    other = re.compile(groups["其他地区"]["params"]["policy-regex-filter"].replace("(?i)", ""), re.I)
    for s, want in [("🇦🇺 Sydney", True), ("香港 01", False), ("剩余流量：10GB", False), ("aTrust", False), ("JP Tokyo", False)]:
        if bool(other.search(s)) != want:
            errors.append(f"其他地区 过滤对 {s!r} 结果错误")

    # 3. 规则：策略存在、FINAL 结尾、IP 规则在全部域名规则之后、pre-matching 仅用于 REJECT
    rules = sec["Rule"]
    seen_ip = False
    urls = set()
    for i, line in enumerate(rules):
        parts = split_params(line)
        typ = parts[0]
        if typ == "FINAL":
            policy, flags = parts[1], parts[2:]
            if i != len(rules) - 1:
                errors.append("FINAL 必须是最后一条规则")
        else:
            policy, flags = parts[2], parts[3:]
        if policy not in policies:
            errors.append(f"规则引用未知策略：{line}")
        if "pre-matching" in flags and not policy.startswith("REJECT"):
            errors.append(f"pre-matching 只能用于 REJECT 家族：{line}")
        urls.update(re.findall(r"https?://[^,)\s]+", line))
        for name in re.findall(r"RULE-SET,([^,)]+)", line):
            if not name.startswith("http") and name not in inline | {"LAN", "SYSTEM"}:
                errors.append(f"未知 inline 集合 {name}")
        is_ip = typ in IP_TYPES or "/ip/" in line
        if is_ip:
            seen_ip = True
        elif seen_ip and typ not in ("FINAL",):
            errors.append(f"域名规则出现在 IP 规则之后：{line}")
    if not rules[-1].startswith("FINAL"):
        errors.append("缺少 FINAL")

    # 4. 模块规则只引用主配置中的策略
    for line in mod.get("Rule", []):
        parts = split_params(line)
        if parts[2] not in policies:
            errors.append(f"模块规则引用未知策略：{line}")

    # 5. 联网检查远程集合
    if args.online:
        def fetch(u):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Surge"}), timeout=30) as r:
                    body = r.read().decode("utf-8", "ignore")
                    lines = [l for l in body.splitlines() if l and not l.startswith("#")]
                    return u, r.status, len(lines)
            except Exception as e:  # noqa: BLE001
                return u, str(e), 0
        with ThreadPoolExecutor(8) as ex:
            for u, status, n in ex.map(fetch, sorted(urls)):
                ok = status == 200 and n > 0
                print(("OK  " if ok else "FAIL"), status, n, u)
                if not ok:
                    errors.append(f"远程集合不可用：{u}")

    print(f"策略组 {len(groups)} 个，规则 {len(rules)} 条，远程资源 {len(urls)} 个")
    if errors:
        print("\n".join("✗ " + e for e in errors))
        sys.exit(1)
    print("✓ 全部检查通过")


if __name__ == "__main__":
    main()
