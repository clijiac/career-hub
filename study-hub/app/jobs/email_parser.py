"""邮件解析与 .ics 日程导出。

parse_raw_email: 三种输入
  1. out/<slug>/email*.md 投递草稿 (markdown 头部字段 + --- 分隔正文)
  2. RFC 822 / .eml 原文 (stdlib email 解析, plain 优先, bs4 兜 HTML)
  3. 松散粘贴的头部行 (From:/To:/Subject:/Date: 或中文 发件人/收件人/主题/时间)

build_ics: job_schedules → RFC 5545 VCALENDAR (stdlib, 无 icalendar 依赖)。
"""
import email
import email.header
import email.parser
import email.utils
import json
import os
import re
import uuid
from datetime import datetime, timedelta, timezone

from ..config import ROOT

RESUME_JSON = ROOT.parent / "resume.json"

try:
    from bs4 import BeautifulSoup
except Exception:  # pragma: no cover - bs4 可选
    BeautifulSoup = None


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _decode_header_value(value):
    if not value:
        return ""
    try:
        parts = email.header.decode_header(value)
    except Exception:
        return str(value).strip()
    out = []
    for chunk, charset in parts:
        if isinstance(chunk, bytes):
            out.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            out.append(chunk)
    return "".join(out).strip()


def _norm_dt(value):
    """宽松时间归一化 → 'YYYY-MM-DD HH:MM[:SS]' 或原样返回。"""
    text = (value or "").strip()
    if not text:
        return ""
    try:
        dt = email.utils.parsedate_to_datetime(text)
        if dt is not None:
            return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M", "%Y-%m-%d", "%Y/%m/%d %H:%M", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return text


def _my_addresses():
    """从 resume.json 提取本人邮箱/名字, 用于 direction 猜测。"""
    try:
        data = json.loads(RESUME_JSON.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    hits = set()
    basics = data.get("basics") or {}
    for key in ("email", "name"):
        v = (basics.get(key) or "").strip().lower()
        if v:
            hits.add(v)
    if hits:
        return hits
    return {v.strip().lower() for v in
            os.environ.get("STUDY_HUB_SELF_HINTS", "").split(",") if v.strip()}


def _guess_direction(sender, recipient):
    me = _my_addresses()
    low_s, low_r = (sender or "").lower(), (recipient or "").lower()
    if any(m in low_s for m in me):
        return "outbound"
    if any(m in low_r for m in me):
        return "inbound"
    return ""


def _attachments_from_text(text):
    """从附件描述文本里抽取路径状文件名; 找不到就返回清洗后的整段。"""
    text = (text or "").strip()
    if not text:
        return []
    paths = re.findall(r"[\w./\\\-\u4e00-\u9fff（）()\[\]@+ ]+?\.\w{2,5}", text)
    out = []
    for p in paths:
        p = p.strip().rstrip("），)。,，;；")
        if p and p not in out:
            out.append(p)
    if out:
        return out
    return [seg.strip() for seg in re.split(r"[、,，;；]", text) if seg.strip()]


_MD_FIELD_MAP = (
    ("收件人", "recipient"), ("to", "recipient"), ("发送给", "recipient"),
    ("主题", "subject"), ("subject", "subject"),
    ("附件", "attachments"), ("attachment", "attachments"), ("attachments", "attachments"),
    ("发件人", "sender"), ("from", "sender"), ("sender", "sender"),
    ("时间", "sent_at"), ("date", "sent_at"), ("sent", "sent_at"),
)
_MD_FIELD_DEST = {name: dest for name, dest in _MD_FIELD_MAP}
_MD_FIELD_RE = re.compile(
    r"^\s*(?:[-*]\s*)?\*\*\s*(收件人|发送给|to|主题|subject|附件|attachments?|"
    r"发件人|from|sender|时间|date|sent)\s*\*\*\s*[:：]\s*(.+?)\s*$", re.I | re.M)


def _parse_md_draft(text):
    """out/<slug>/email*.md 草稿: **字段** 头 + --- 分隔正文。"""
    fields = {}
    lines = text.splitlines()
    body_start = None
    for i, line in enumerate(lines):
        m = _MD_FIELD_RE.match(line)
        if m:
            dest = _MD_FIELD_DEST.get(m.group(1).lower())
            if dest and dest not in fields:
                fields[dest] = m.group(2).strip()
            continue
        if re.match(r"^\s*---+\s*$", line) and fields:
            body_start = i + 1
            break
    body = "\n".join(lines[body_start:]).strip() if body_start else ""
    return fields, body


def _is_md_draft(text):
    return bool(_MD_FIELD_RE.search(text or ""))


def _html_to_text(html):
    if BeautifulSoup is not None:
        soup = BeautifulSoup(html or "", "html.parser")
        for tag in soup(["script", "style"]):
            tag.decompose()
        return soup.get_text("\n", strip=True)
    return re.sub(r"<[^>]+>", "", html or "")


def _parse_eml(text):
    """RFC 822/.eml → fields dict。plain 优先, HTML 走 bs4 兜底。

    注意: 必须用 BytesParser 吃 utf-8 bytes——Parser().parsestr(unicode)
    会把非 ASCII 正文体变成 \\uXXXX 转义文本。"""
    msg = email.parser.BytesParser().parsebytes(
        text.encode("utf-8", errors="surrogateescape"))
    sender = _decode_header_value(msg.get("From", ""))
    recipient = _decode_header_value(msg.get("To", ""))
    subject = _decode_header_value(msg.get("Subject", ""))
    sent_at = _norm_dt(msg.get("Date", ""))
    bodies_plain, bodies_html, attachments = [], [], []

    def walk(part):
        ctype = part.get_content_type()
        disp = (part.get("Content-Disposition") or "").lower()
        filename = part.get_filename()
        if filename:
            attachments.append(_decode_header_value(filename))
            return
        if disp.startswith("attachment"):
            return
        if part.is_multipart():
            for sub in part.get_payload():
                walk(sub)
            return
        try:
            payload = part.get_payload(decode=True)
        except Exception:
            payload = None
        if payload is None:
            payload = part.get_payload()
        charset = part.get_content_charset() or "utf-8"
        if isinstance(payload, bytes):
            chunk = payload.decode(charset, errors="replace")
        else:
            chunk = str(payload)
        if ctype == "text/plain":
            bodies_plain.append(chunk)
        elif ctype == "text/html":
            bodies_html.append(chunk)

    walk(msg)
    if bodies_plain:
        body = "\n".join(bodies_plain).strip()
    elif bodies_html:
        body = _html_to_text("\n".join(bodies_html))
    else:
        body = (msg.get_payload() or "") if isinstance(msg.get_payload(), str) else ""
        body = body.strip()
    return {
        "sender": sender, "recipient": recipient, "subject": subject,
        "sent_at": sent_at, "body": body, "attachments": attachments,
    }


_LOOSE_HEADERS = (
    (re.compile(r"^\s*(发件人|from)\s*[:：]\s*(.+?)\s*$", re.I), "sender"),
    (re.compile(r"^\s*(收件人|to)\s*[:：]\s*(.+?)\s*$", re.I), "recipient"),
    (re.compile(r"^\s*(主题|subject)\s*[:：]\s*(.+?)\s*$", re.I), "subject"),
    (re.compile(r"^\s*(时间|date|sent)\s*[:：]\s*(.+?)\s*$", re.I), "sent_at"),
    (re.compile(r"^\s*(附件|attachments?)\s*[:：]\s*(.+?)\s*$", re.I), "attachments"),
)


def _looks_like_eml(text):
    head = "\n".join((text or "").splitlines()[:60])
    hits = len(re.findall(
        r"^(From|To|Subject|Date|Cc|Bcc|MIME-Version|Content-Type|Message-ID)\s*:",
        head, re.M))
    return hits >= 2


def _parse_loose(text):
    """松散粘贴: 逐行认头部字段, 首个非头非空行起全量归 body。"""
    fields = {}
    body_lines = []
    in_body = False
    for line in (text or "").splitlines():
        if in_body:
            body_lines.append(line)
            continue
        matched = False
        for rx, dest in _LOOSE_HEADERS:
            m = rx.match(line)
            if m:
                if dest not in fields:
                    fields[dest] = m.group(2).strip()
                matched = True
                break
        if matched:
            continue
        if not line.strip():
            if fields:
                in_body = True
            continue
        in_body = True
        body_lines.append(line)
    return fields, "\n".join(body_lines).strip()


def parse_raw_email(raw_text: str) -> dict:
    """统一入口 → {sender, recipient, subject, sent_at, body, attachments, direction_guess}。"""
    text = (raw_text or "").strip()
    if not text:
        return {"sender": "", "recipient": "", "subject": "", "sent_at": "",
                "body": "", "attachments": [], "direction_guess": ""}

    fields, body = {}, ""
    is_draft = _is_md_draft(text)
    if is_draft:
        fields, body = _parse_md_draft(text)
    elif _looks_like_eml(text):
        fields = _parse_eml(text)
        body = fields.pop("body", "")
    else:
        fields, body = _parse_loose(text)

    attachments = fields.get("attachments") or []
    if isinstance(attachments, str):
        attachments = _attachments_from_text(attachments)
    sent_at = _norm_dt(fields.get("sent_at", "")) or fields.get("sent_at", "")
    sender = (fields.get("sender") or "").strip()
    recipient = (fields.get("recipient") or "").strip()
    guess = _guess_direction(sender, recipient)
    if not guess and is_draft:
        guess = "outbound"  # out/ 邮件草稿本质是待发件
    return {
        "sender": sender,
        "recipient": recipient,
        "subject": (fields.get("subject") or "").strip(),
        "sent_at": sent_at,
        "body": (fields.get("body") or body or "").strip(),
        "attachments": attachments,
        "direction_guess": guess,
    }


# ---------------- RFC 5545 ICS ----------------

def _ics_escape(text):
    return (str(text or "").replace("\\", "\\\\")
            .replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


def _ics_fold(line):
    """75 字节折行 (UTF-8 感知, 不截断多字节字符)。"""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    out, buf = [], ""
    for ch in line:
        if len((buf + ch).encode("utf-8")) > (75 if not out else 74):
            out.append(buf)
            buf = ch
        else:
            buf += ch
    if buf:
        out.append(buf)
    return ("\r\n ").join(out) if out else line


def _parse_dt(value, default_tz="Asia/Shanghai"):
    """start_at 解析 → (datetime, aware?)。"""
    text = (value or "").strip()
    if not text:
        return None, False
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt), False
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(text)
        return dt, dt.tzinfo is not None
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(text)
        return dt, dt is not None and dt.tzinfo is not None
    except Exception:
        return None, False


def _fmt_dt(dt, aware, tzid):
    if aware:
        return "DTSTART", dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"DTSTART;TZID={tzid}", dt.strftime("%Y%m%dT%H%M%S")


def build_ics(schedules: list) -> str:
    """job_schedules 行 → VCALENDAR 文本 (\\r\\n 行尾, VALARM -PT30M)。"""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//study-hub//job-track//CN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for sch in schedules or []:
        start, aware = _parse_dt(sch.get("start_at"))
        if start is None:
            continue
        tzid = (sch.get("timezone") or "Asia/Shanghai").strip() or "Asia/Shanghai"
        end, end_aware = _parse_dt(sch.get("end_at"), tzid)
        if end is None:
            end = start + timedelta(hours=1)
            end_aware = aware
        uid = f"job-sch-{sch.get('id', uuid.uuid4().hex[:8])}@study-hub"
        dtstart_key, dtstart_val = _fmt_dt(start, aware, tzid)
        _, dtend_val = _fmt_dt(end, end_aware, tzid)
        desc_parts = []
        if sch.get("job_k"):
            desc_parts.append(f"job: {sch['job_k']}")
        if sch.get("interviewer"):
            desc_parts.append(f"面试官: {sch['interviewer']}")
        if sch.get("prep_note"):
            desc_parts.append(sch["prep_note"])
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{stamp}",
            f"{dtstart_key}:{dtstart_val}",
            f"DTEND{';TZID=' + tzid if not end_aware else ''}:{dtend_val}",
            f"SUMMARY:{_ics_escape(sch.get('title') or '面试')}",
        ]
        if sch.get("location_or_link"):
            lines.append(f"LOCATION:{_ics_escape(sch['location_or_link'])}")
        if desc_parts:
            lines.append(f"DESCRIPTION:{_ics_escape(chr(10).join(desc_parts))}")
        lines += [
            "BEGIN:VALARM",
            "TRIGGER:-PT30M",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{_ics_escape(sch.get('title') or '面试提醒')}",
            "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_ics_fold(ln) for ln in lines) + "\r\n"
