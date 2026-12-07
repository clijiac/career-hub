"""DrissionPage 浏览器基础设施: 真 Chrome 接管、会话复用、拟人交互、抓包与风控熔断。"""
from __future__ import annotations

import json
import os
import random
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from DrissionPage import Chromium, ChromiumOptions, SessionPage

from ..config import CFG, ROOT

_FORBIDDEN_ARGS = ("--test-type", "--disable-blink-features=AutomationControlled", "--no-sandbox")
_CLEAN_ARGS = (
    "--start-maximized",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-session-crashed-bubble",
    "--hide-crash-restore-bubble",
    "--lang=zh-CN",
)


class LoginRequired(RuntimeError):
    """登录态失效/需要人工验证 -- 该源直接中止, 不逐关键词空等。"""


def _cfg_int(key: str, default: int) -> int:
    try:
        v = CFG.get(key)
        return int(default if v is None or v == "" else v)
    except (TypeError, ValueError):
        return default


def _cfg_bool(key: str, default: bool) -> bool:
    v = CFG.get(key)
    if v is None:
        return default
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(v)


def _cfg_str(key: str, default: str = "") -> str:
    v = CFG.get(key)
    return str(v).strip() if v is not None else default


def resolve_profile_path(kind: str = "domestic") -> Path:
    """解析国内/海外独立持久化 Profile 目录并确保存在。"""
    if kind == "intl":
        rel = _cfg_str("browser_profile_intl", "data/dp-profile-intl") or "data/dp-profile-intl"
    else:
        rel = _cfg_str("browser_profile_domestic", "data/dp-profile-domestic") or "data/dp-profile-domestic"
    p = Path(rel)
    if not p.is_absolute():
        p = ROOT / p
    p.mkdir(parents=True, exist_ok=True)
    return p


def find_chrome_path() -> str:
    """优先使用配置路径或本机真 Chrome, 避免 Chromium 测试壳指纹。"""
    configured = _cfg_str("browser_chrome_path", "")
    if configured and Path(configured).is_file():
        return configured
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    if local_app:
        candidates.append(str(Path(local_app) / "Google" / "Chrome" / "Application" / "chrome.exe"))
    for path in candidates:
        if Path(path).is_file():
            return path
    return ""


def build_options(
    kind: str = "domestic",
    *,
    headless: bool | None = None,
    proxy: str | None = None,
    profile: str | Path | None = None,
    port: int | None = None,
    attach_addr: str | None = None,
) -> ChromiumOptions:
    """为指定域构建干净的 ChromiumOptions (严禁混用 auto_port 与 set_user_data_path)。"""
    co = ChromiumOptions(read_file=False)
    addr = attach_addr if attach_addr is not None else _cfg_str(f"browser_attach_{kind}", "")
    if addr:
        co.set_address(addr)
        co.existing_only(True)
    else:
        local_port = port if port is not None else (
            _cfg_int("browser_intl_port", 9323) if kind == "intl"
            else _cfg_int("browser_domestic_port", 9322)
        )
        prof_path = Path(profile) if profile is not None else resolve_profile_path(kind)
        prof_path.mkdir(parents=True, exist_ok=True)
        co.set_local_port(local_port)
        co.set_user_data_path(str(prof_path))

    chrome_path = find_chrome_path()
    if chrome_path:
        co.set_browser_path(chrome_path)

    hl = _cfg_bool("browser_headless", False) if headless is None else bool(headless)
    co.headless(hl)

    px = proxy if proxy is not None else (_cfg_str("proxy", "") if kind == "intl" else "")
    if px:
        co.set_proxy(px)

    for arg in _FORBIDDEN_ARGS:
        try:
            co.remove_argument(arg)
        except Exception:
            pass
    for arg in _CLEAN_ARGS:
        co.set_argument(arg)
    return co


def is_browser_alive(browser) -> bool:
    """安全检测 Chromium 实例是否存活。"""
    if browser is None:
        return False
    try:
        return bool(browser.states.is_alive)
    except Exception:
        return False


def is_tab_alive(tab) -> bool:
    """安全检测 Tab 是否仍可用 (未被用户手动关闭)。"""
    if tab is None:
        return False
    try:
        return bool(tab.states.is_alive)
    except Exception:
        return False


class BrowserSessionManager:
    """按轮次复用的 Chromium 会话管理器 (domestic / intl 分域隔离)。"""

    def __init__(self) -> None:
        self._browsers: dict[str, Chromium] = {}
        self._scope_depth = 0
        self.skip_seen_override: bool | None = None

    @property
    def in_scope(self) -> bool:
        return self._scope_depth > 0

    def get_browser(
        self,
        kind: str = "domestic",
        *,
        headless: bool | None = None,
        proxy: str | None = None,
    ) -> Chromium:
        cur = self._browsers.get(kind)
        if is_browser_alive(cur):
            return cur
        co = build_options(kind, headless=headless, proxy=proxy)
        try:
            browser = Chromium(co)
        except Exception as e:
            port = _cfg_int("browser_intl_port", 9323) if kind == "intl" else _cfg_int("browser_domestic_port", 9322)
            raise RuntimeError(
                f"Chrome({kind}, 端口 {port}) 启动或接管失败——"
                "上次未正常退出的 Chrome 可能仍占着 profile 目录锁，先关闭对应窗口再试"
            ) from e
        self._browsers[kind] = browser
        return browser

    def close_browser(self, kind: str, *, force: bool = False) -> None:
        browser = self._browsers.pop(kind, None)
        if browser is None:
            return
        if not force and _cfg_bool("browser_keep_open", False):
            return
        try:
            if is_browser_alive(browser):
                browser.quit()
        except Exception:
            pass

    def close_all(self, *, force: bool = False) -> None:
        for kind in list(self._browsers.keys()):
            self.close_browser(kind, force=force)

    @contextmanager
    def session_scope(self, *, skip_seen: bool | None = None, force_close: bool = False):
        """在多源串行采集期间共享同一浏览器实例, 最外层退出时按配置清理。"""
        prev_override = self.skip_seen_override
        if skip_seen is not None:
            self.skip_seen_override = skip_seen
        self._scope_depth += 1
        try:
            yield self
        finally:
            self._scope_depth = max(0, self._scope_depth - 1)
            if self._scope_depth == 0:
                self.skip_seen_override = prev_override
                self.close_all(force=force_close)


SESSION = BrowserSessionManager()


# ---------------- 选择器与安全查找 ----------------


def css(sel: str) -> str:
    """统一为 DrissionPage 补上 css: 前缀, 兼容复合与属性选择器。"""
    s = (sel or "").strip()
    if s.startswith(("css:", "xpath:", "text:", "@", "#", ".")):
        # 逗号分隔的复合 CSS (如 "a.foo, div.bar") 必须显式加 css:
        if "," in s and not s.startswith("css:"):
            return f"css:{s}"
        if s.startswith(("css:", "xpath:")):
            return s
    return f"css:{s}"


def find_ele(parent, sel: str, timeout: float = 0):
    """非阻塞/短超时查找单个元素, 找不到返回 None (规避 10s 默认等待)。"""
    try:
        el = parent.ele(css(sel), timeout=timeout)
        return el if el else None
    except Exception:
        return None


def find_eles(parent, sel: str, timeout: float = 0) -> list:
    """短超时查找元素列表。"""
    try:
        return list(parent.eles(css(sel), timeout=timeout) or [])
    except Exception:
        return []


def ele_text(parent, sel: str, timeout: float = 0) -> str:
    el = find_ele(parent, sel, timeout=timeout)
    if not el:
        return ""
    try:
        return (el.text or "").strip()
    except Exception:
        return ""


# ---------------- 拟人化交互 ----------------


def sleep_r(a: float = 2.5, b: float = 4.5) -> None:
    time.sleep(random.uniform(a, b))


def human_pause(i: int) -> None:
    """真人节奏: 多数卡停 ~2s (指数分布, 偶有长尾), 每 5-9 张停 8-20s 像在读 JD。"""
    if i and i % random.randint(5, 9) == 0:
        sleep_r(8, 20)
    else:
        time.sleep(min(1.0 + random.expovariate(1 / 2.2), 6.0))


def human_click(tab, ele) -> None:
    """滚入视口 + 随机微小偏移轨迹移动后点击。"""
    try:
        ele.scroll.to_see()
    except Exception:
        pass
    time.sleep(random.uniform(0.15, 0.35))
    ox = random.randint(-4, 4)
    oy = random.randint(-3, 3)
    try:
        tab.actions.move_to(
            ele,
            offset_x=ox,
            offset_y=oy,
            duration=random.uniform(0.22, 0.55),
        ).click()
    except Exception:
        ele.click()


def human_scroll(tab, rounds: int = 1, delta_range: tuple[int, int] = (320, 620), container_ele=None) -> None:
    """用真实滚轮步进取代瞬间 window.scrollBy, 支持指定内部滚动容器。"""
    for _ in range(max(1, rounds)):
        total = random.randint(*delta_range)
        steps = random.randint(2, 4)
        per_step = max(60, total // steps)
        for _s in range(steps):
            dy = per_step + random.randint(-35, 35)
            try:
                tab.actions.scroll(delta_y=dy, on_ele=container_ele)
            except Exception:
                if container_ele is not None:
                    try:
                        container_ele.run_js(f"this.scrollBy(0, {dy})")
                    except Exception:
                        pass
                else:
                    try:
                        tab.scroll.down(dy)
                    except Exception:
                        pass
            time.sleep(random.uniform(0.14, 0.36))
        if random.random() < 0.12:
            back = -random.randint(60, 140)
            try:
                tab.actions.scroll(delta_y=back, on_ele=container_ele)
            except Exception:
                pass
            time.sleep(random.uniform(0.2, 0.45))


def human_type(tab, ele, text: str) -> None:
    """点击聚焦、清空旧值并模拟真人逐字键入。"""
    human_click(tab, ele)
    try:
        ele.clear()
    except Exception:
        pass
    time.sleep(random.uniform(0.12, 0.28))
    try:
        for idx, ch in enumerate(text):
            tab.actions.type(ch)
            time.sleep(random.uniform(0.07, 0.21))
            if idx and idx % random.randint(4, 7) == 0:
                time.sleep(random.uniform(0.18, 0.42))
    except Exception:
        ele.input(text, clear=True)


# ---------------- 抓包、Cookie 与 Session 接力 ----------------


def extract_packet_json(packet) -> dict | None:
    """兼容 DrissionPage DataPacket.response.body 为 dict / str / bytes。"""
    if packet is None:
        return None
    resp = getattr(packet, "response", None)
    if resp is None:
        return None
    body = getattr(resp, "body", None)
    if isinstance(body, dict):
        return body
    if isinstance(body, bytes):
        try:
            body = body.decode("utf-8", errors="replace")
        except Exception:
            return None
    if isinstance(body, str):
        s = body.strip()
        if not s:
            return None
        try:
            parsed = json.loads(s)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None
    return None


def cookies_dict(tab, domain_substr: str = "") -> dict[str, str]:
    """读取浏览器 Cookie 为 {name: value}, 可按 domain 子串过滤。"""
    out: dict[str, str] = {}
    if tab is None:
        return out
    try:
        items = tab.cookies(all_domains=True, all_info=True) or []
    except Exception:
        try:
            items = tab.cookies() or []
        except Exception:
            items = []
    sub = (domain_substr or "").lower()
    if isinstance(items, dict):
        return {str(k): str(v) for k, v in items.items() if v}
    for c in items:
        if not isinstance(c, dict):
            continue
        dom = str(c.get("domain") or "").lower()
        if sub and sub not in dom:
            continue
        name = str(c.get("name") or "")
        val = str(c.get("value") or "")
        if name and val:
            out[name] = val
    return out


def make_session_page(tab, proxy: str | None = None) -> SessionPage:
    """将运行中浏览器的真实 UA 与登录 Cookie 同步到轻量 SessionPage。"""
    sp = SessionPage()
    try:
        raw_cookies = tab.cookies(all_domains=True, all_info=True)
        if raw_cookies:
            sp.set.cookies(raw_cookies)
    except Exception:
        pass
    try:
        ua = getattr(tab, "user_agent", "") or ""
        if ua:
            sp.set.user_agent(ua)
    except Exception:
        pass
    try:
        ref = getattr(tab, "url", "") or ""
        if ref:
            sp.set.header("Referer", ref)
    except Exception:
        pass
    if proxy:
        try:
            sp.set.proxies(http=proxy, https=proxy)
        except Exception:
            pass
    try:
        sp.set.timeout(15)
    except Exception:
        pass
    return sp


# ---------------- 门禁等待与风控熔断 ----------------


def wait_gate(
    tab,
    name: str,
    login_sel: str,
    card_sel: str,
    security_parts: tuple[str, ...] = (),
    *,
    headless: bool | None = None,
) -> str:
    """等登录扫码/人工过验证; 绝不自动绕过验证码。有头等人工, 无头快速报错。"""
    hl = _cfg_bool("browser_headless", False) if headless is None else bool(headless)
    wait_limit = _cfg_int("browser_wait_login_sec", 600)
    limit = 6 if hl else wait_limit
    t0 = time.time()
    said = False
    while time.time() - t0 < limit:
        if not is_tab_alive(tab):
            raise LoginRequired(f"{name} 浏览器窗口已关闭")
        u = getattr(tab, "url", "") or ""
        state = ""
        if any(x in u for x in security_parts):
            state = "security"
        elif find_ele(tab, login_sel, timeout=0) is not None:
            state = "login"
        if not state and find_ele(tab, card_sel, timeout=0) is not None:
            return "ok"
        if not said:
            msg = "检测到安全验证/滑块" if state == "security" else "需要登录"
            hint = "请在打开的浏览器里手动完成" if not hl else "请先跑 python -m app.jobs.browser_fetch --login"
            print(f"  [{name}] {msg}: {hint} ({limit}s 内)…", file=sys.stderr)
            said = True
        elif int(time.time() - t0) % 60 < 4 and state:
            print(f"  [{name}] 仍在等待人工操作… 已 {int(time.time() - t0)}s", file=sys.stderr)
        sleep_r(3, 4)
    raise LoginRequired(f"{name} 需要登录/验证: python -m app.jobs.browser_fetch --login")


class CircuitBreaker:
    """连续失败熔断器: 触发风控或连续抓包超时立即止损, 保留已抓数据。"""

    def __init__(self, max_failures: int = 4, name: str = "") -> None:
        self.max_failures = max(1, int(max_failures))
        self.name = name
        self._consecutive = 0
        self.tripped = False
        self.last_reason = ""

    def record_success(self) -> None:
        self._consecutive = 0

    def record_failure(self, reason: str = "") -> bool:
        self._consecutive += 1
        self.last_reason = reason
        if self._consecutive >= self.max_failures:
            self.tripped = True
        return self.tripped
