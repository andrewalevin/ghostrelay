import re
from urllib.parse import urlsplit

from aiogram.types import MessageOriginChannel, Message

import os


def get_env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)

    if value is None:
        raise RuntimeError(
            f"Missing required environment variable: {name}"
        )

    return value


def get_int(name: str, default: int) -> int:
    return int(get_env(name, str(default)))


def get_bool(name: str, default: bool) -> bool:
    value = get_env(name, str(default)).lower()

    if value in ("true", "1", "yes", "on"):
        return True

    if value in ("false", "0", "no", "off"):
        return False

    raise ValueError(
        f"Invalid boolean value for {name}: {value}"
    )


def get_list(name: str, default: str = "") -> list[str]:
    return [
        item.strip()
        for item in get_env(name, default).split(",")
        if item.strip()
    ]



def get_first_valid_url(text: str) -> str | None:
    for match in re.finditer(r"https?://[^\s<>]+", text):
        url = match.group().rstrip(".,!?;:)]}")

        try:
            if urlsplit(url).hostname:
                return url
        except ValueError:
            continue

    return None


TTL_MULTIPLIERS = {
    "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1,
    "m": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60,
    "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600,
    "d": 86400, "day": 86400, "days": 86400,
}

TTL_PATTERN = re.compile(
    r"(\d+)\s*(" + "|".join(TTL_MULTIPLIERS) + r")",
    re.IGNORECASE,
)


def parse_ttl(value: str) -> int | None:
    match = TTL_PATTERN.fullmatch(value.strip())

    if not match:
        return None

    amount = int(match.group(1))

    return amount * TTL_MULTIPLIERS[match.group(2).lower()] if amount > 0 else None



def get_marauder_link_with_ttl(message: Message) -> tuple[str | None, int | None]:
    origin = message.forward_origin

    if isinstance(origin, MessageOriginChannel):
        chat = origin.chat

        if chat.username:
            return f"https://t.me/{chat.username}/{origin.message_id}", None

        channel_id = str(chat.id)

        if channel_id.startswith("-100"):
            return f"https://t.me/c/{channel_id[4:]}/{origin.message_id}", None

    text = message.text or message.caption or ""
    entities = message.entities or message.caption_entities or []

    parts = text.split()

    candidates = [
        (entity.offset, entity.url)
        for entity in entities
        if entity.type == "text_link" and entity.url
    ]

    candidates.extend(
        (position, part.rstrip(".,!?;:)]}"))
        for position, part in zip(
            (sum(len(p) + 1 for p in parts[:i]) for i in range(len(parts))),
            parts,
        )
        if part.startswith(("http://", "https://"))
    )

    for position, link in sorted(candidates):
        try:
            parsed = urlsplit(link)

            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                continue

        except ValueError:
            continue

        ttl = None

        if position < len(text):
            remaining = text[position:]
            tokens = remaining.split(maxsplit=2)

            if len(tokens) > 1:
                ttl = parse_ttl(tokens[1])

        return link, ttl

    return None, None

