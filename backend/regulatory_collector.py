"""Safe, operator-triggered collection from registered regulatory sources."""
from __future__ import annotations

from html.parser import HTMLParser
import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from backend.regulatory_repository import MAX_ORIGINAL_BYTES, RegulatoryRepository


USER_AGENT = "LocalAIDesk-RegulatoryCollector/1.0"
REQUEST_TIMEOUT_SECONDS = 20
MAX_REDIRECTS = 5


class CollectionError(ValueError):
    """A source URL or remote response was rejected."""


def _host_allowed(host: str, registered_host: str) -> bool:
    host, registered_host = host.lower().rstrip("."), registered_host.lower().rstrip(".")
    return host == registered_host or host.endswith("." + registered_host)


def _validate_target(url: str, registered_host: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise CollectionError("Разрешены только HTTPS-адреса без встроенных логина и пароля.")
    if not _host_allowed(parsed.hostname, registered_host):
        raise CollectionError("Адрес находится вне домена зарегистрированного источника.")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
    except OSError as error:
        raise CollectionError(f"Не удалось разрешить домен источника: {error}") from error
    if not addresses:
        raise CollectionError("Домен источника не разрешается в IP-адрес.")
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0].split("%", 1)[0])
        if not ip.is_global:
            raise CollectionError("Домен источника разрешается в непубличный IP-адрес.")
    return urllib.parse.urlunsplit(parsed)


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, registered_host: str):
        super().__init__()
        self.registered_host = registered_host
        self.redirect_count = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.redirect_count += 1
        if self.redirect_count > MAX_REDIRECTS:
            raise CollectionError("Превышено допустимое число перенаправлений.")
        _validate_target(newurl, self.registered_host)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _VisibleTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden_depth = 0
        self.title_parts: list[str] = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.hidden_depth += 1
        elif tag == "title":
            self.in_title = True
        elif tag in {"p", "div", "br", "li", "tr", "h1", "h2", "h3"} and not self.hidden_depth:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.hidden_depth:
            self.hidden_depth -= 1
        elif tag == "title":
            self.in_title = False
        elif tag in {"p", "div", "li", "tr", "h1", "h2", "h3"} and not self.hidden_depth:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.hidden_depth:
            return
        value = data.strip()
        if value:
            self.parts.append(value)
            if self.in_title:
                self.title_parts.append(value)

    @property
    def text(self):
        return "\n".join(part for part in self.parts if part).strip()

    @property
    def title(self):
        return " ".join(self.title_parts).strip()


def _extract_text(payload: bytes, content_type: str) -> tuple[str, str]:
    charset = "utf-8"
    for item in content_type.split(";")[1:]:
        key, _, value = item.strip().partition("=")
        if key.lower() == "charset" and value:
            charset = value.strip('"')
    decoded = payload.decode(charset, errors="replace")
    if "html" in content_type.lower() or decoded.lstrip().lower().startswith(("<!doctype html", "<html")):
        parser = _VisibleTextParser()
        parser.feed(decoded)
        return parser.text, parser.title
    if "text/" in content_type.lower() or "xml" in content_type.lower():
        return decoded[:1_000_000], ""
    return "", ""



def discover_publications(repository: RegulatoryRepository, source_id: str, feed_url: str, *, limit=100) -> list[dict]:
    """Read an operator-supplied RSS/Atom feed or sitemap and return safe candidate URLs."""
    source = repository.get_source(source_id)
    if not source["enabled"]:
        raise CollectionError("Источник отключён.")
    registered_host = urllib.parse.urlsplit(source["base_url"]).hostname
    if not registered_host:
        raise CollectionError("У источника некорректный базовый адрес.")
    safe_url = _validate_target(feed_url, registered_host)
    opener = urllib.request.build_opener(_SafeRedirectHandler(registered_host))
    request = urllib.request.Request(safe_url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml,application/atom+xml,application/xml,text/xml"})
    try:
        with opener.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            _validate_target(response.geturl(), registered_host)
            content_type = response.headers.get_content_type()
            body = response.read(2 * 1024 * 1024 + 1)
    except CollectionError:
        raise
    except (OSError, urllib.error.URLError, TimeoutError) as error:
        raise CollectionError(f"Не удалось загрузить ленту публикаций: {error}") from error
    if len(body) > 2 * 1024 * 1024:
        raise CollectionError("Лента превышает лимит 2 МиБ.")
    try:
        root = ET.fromstring(body)
    except ET.ParseError as error:
        raise CollectionError("Ответ не является корректным RSS, Atom или sitemap XML.") from error
    candidates = []
    seen = set()
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1].lower()
        value = ""
        if tag == "loc" or tag == "link":
            value = (element.text or "").strip()
            if tag == "link" and not value:
                value = (element.attrib.get("href") or "").strip()
        if not value:
            continue
        absolute = urllib.parse.urljoin(safe_url, value)
        try:
            candidate_url = _validate_target(absolute, registered_host)
        except CollectionError:
            continue
        if candidate_url in seen or candidate_url == safe_url:
            continue
        seen.add(candidate_url)
        parent = ""
        candidates.append({"url": candidate_url, "title": "", "published_at": None, "kind": tag})
        if len(candidates) >= max(1, min(int(limit), 200)):
            break
    return candidates


def collect_url(repository: RegulatoryRepository, source_id: str, url: str) -> dict:
    source = repository.get_source(source_id)
    if not source["enabled"]:
        raise CollectionError("Источник отключён.")
    registered_host = urllib.parse.urlsplit(source["base_url"]).hostname
    if not registered_host:
        raise CollectionError("У источника некорректный базовый адрес.")
    safe_url = _validate_target(url, registered_host)
    redirect_handler = _SafeRedirectHandler(registered_host)
    opener = urllib.request.build_opener(redirect_handler)
    request = urllib.request.Request(
        safe_url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,text/html,application/xml,text/xml,*/*;q=0.5"},
    )
    try:
        with opener.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            final_url = _validate_target(response.geturl(), registered_host)
            content_length = response.headers.get("Content-Length")
            if content_length:
                try:
                    if int(content_length) > MAX_ORIGINAL_BYTES:
                        raise CollectionError("Ответ превышает лимит 50 МиБ.")
                except ValueError:
                    raise CollectionError("Сервер вернул некорректный Content-Length.")
            chunks = bytearray()
            while True:
                chunk = response.read(min(64 * 1024, MAX_ORIGINAL_BYTES + 1 - len(chunks)))
                if not chunk:
                    break
                chunks.extend(chunk)
                if len(chunks) > MAX_ORIGINAL_BYTES:
                    raise CollectionError("Ответ превышает лимит 50 МиБ.")
            original = bytes(chunks)
            media_type = response.headers.get_content_type() or "application/octet-stream"
    except CollectionError:
        raise
    except (OSError, urllib.error.URLError, TimeoutError) as error:
        raise CollectionError(f"Не удалось загрузить документ: {error}") from error
    if not original:
        raise CollectionError("Источник вернул пустой ответ.")
    extracted_text, page_title = _extract_text(original, media_type)
    filename = urllib.parse.unquote(urllib.parse.urlsplit(final_url).path.rsplit("/", 1)[-1]) or "source-document"
    if "." not in filename:
        filename += ".html" if "html" in media_type else ".bin"
    title = page_title or filename[:1000]
    document = repository.save_document(
        source_id=source_id,
        external_id=final_url,
        title=title,
        source_url=final_url,
        original=original,
        original_filename=filename,
        document_type="guidance" if "html" in media_type or "text" in media_type else "other",
        issuer=source["name"],
        extracted_text=extracted_text,
        media_type=media_type,
    )
    repository.mark_source_checked(source_id)
    return document


DEFAULT_SOURCES = (
    {
        "name": "Официальный интернет-портал правовой информации",
        "base_url": "https://pravo.gov.ru/",
        "source_type": "official",
    },
    {
        "name": "ФНС России — форматы электронных документов",
        "base_url": "https://www.nalog.gov.ru/rn77/related_activities/el_doc/el_bus_entities/approved_formats/",
        "source_type": "official",
    },
)

def ensure_default_sources(repository: RegulatoryRepository) -> list[dict]:
    """Register verified first-party entry points once; never overwrite operator edits."""
    existing = {item["base_url"] for item in repository.list_sources()}
    added = []
    for item in DEFAULT_SOURCES:
        if item["base_url"] in existing:
            continue
        added.append(repository.add_source(**item))
    return added
