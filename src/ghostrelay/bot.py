import asyncio
import logging
import os
import time

import redis.asyncio as redis_asyncio
import redis as redis_sync

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command, CommandStart
from aiogram.filters.command import CommandObject
from aiogram.types import Message

from dotenv import load_dotenv

from feedbeast import FeedBeast, resolve_google_news_url
from quantumlizard import QuantumLizard
from quantumlizard.providers.linkly import LinklyProvider
from quantumlizard.providers.skrat import SkratProvider
from taskbeast import TaskBeastManager

from .wizards_haven_redis import WizardsHavenRedis
from .utils import get_env, get_list, get_bool, get_int, get_marauder_link_with_ttl

load_dotenv()


def get_log_level() -> int:
    level = get_env("GHOSTRELAY_LOG_LEVEL", "INFO").upper()
    result = logging.getLevelNamesMapping().get(level)

    if not isinstance(result, int):
        raise ValueError(f"Invalid logging level: {level}")

    return result


def get_google_news_queries() -> list[tuple[list[str], list[str]]]:
    queries = []
    index = 1

    while True:
        domains = os.getenv(f"FEEDBEAST_GOOGLE_NEWS_QUERY_{index}_DOMAINS")

        if domains is None:
            break

        categories = get_list(f"FEEDBEAST_GOOGLE_NEWS_QUERY_{index}_CATEGORIES")
        domains = [item.strip() for item in domains.split(",") if item.strip()]

        if domains:
            queries.append((domains, categories))

        index += 1

    return queries


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

TELEGRAM_BOT_TOKEN = get_env("TELEGRAM_BOT_TOKEN")
TELEGRAM_ACCESS_CODE = os.getenv("TELEGRAM_ACCESS_CODE")


GHOSTRELAY_NAMESPACE = get_env("GHOSTRELAY_NAMESPACE", "ghost_relay")
GHOSTRELAY_ENCRYPTION_KEY = os.getenv("GHOSTRELAY_ENCRYPTION_KEY")

GHOSTRELAY_WIZARDS_HAVEN_PROTEGO_ENCRYPTION_KEY = os.getenv("GHOSTRELAY_WIZARDS_HAVEN_PROTEGO_ENCRYPTION_KEY")

GHOSTRELAY_DEFAULT_URL = get_env(
    "GHOSTRELAY_DEFAULT_URL",
    "https://www.vedomosti.ru/finance/articles/2026/12/04/1418045-otsenki-kreditosposobnosti-biznesa",
)

REDIS_URL = get_env("REDIS_URL", "redis://localhost:6379/0")
REDIS_DECODE_RESPONSES = get_bool("REDIS_DECODE_RESPONSES", True)
REDIS_MAX_CONNECTIONS = get_int("REDIS_MAX_CONNECTIONS", 20)
REDIS_SOCKET_CONNECT_TIMEOUT = get_int("REDIS_SOCKET_CONNECT_TIMEOUT", 5)
REDIS_SOCKET_TIMEOUT = get_int("REDIS_SOCKET_TIMEOUT", 5)
REDIS_HEALTH_CHECK_INTERVAL = get_int("REDIS_HEALTH_CHECK_INTERVAL", 30)
REDIS_RETRY_ON_TIMEOUT = get_bool("REDIS_RETRY_ON_TIMEOUT", True)

REDIS_NAMESPACE = get_env("REDIS_NAMESPACE", "ghostrelay")


TASKBEAST_MAX_TRIES = get_int("TASKBEAST_MAX_TRIES", 3)
TASKBEAST_RETRY_DELAY = get_int("TASKBEAST_RETRY_DELAY", 10)

GHOSTRELAY_MARAUDER_HIDE_DELAY = get_int("GHOSTRELAY_MARAUDER_HIDE_DELAY", 15)
GHOSTRELAY_MARAUDER_PREVIEW_SWITCH_DELAY = get_int("GHOSTRELAY_MARAUDER_PREVIEW_SWITCH_DELAY", 2)
GHOSTRELAY_MARAUDER_REPLY_HIDE_OFFSET = get_int("GHOSTRELAY_MARAUDER_REPLY_HIDE_OFFSET", 1)
GHOSTRELAY_MARAUDER_LINK_LIFETIME = get_int("GHOSTRELAY_MARAUDER_LINK_LIFETIME", 3 * 60 * 60)

FEEDBEAST_GOOGLE_NEWS_QUERIES = get_google_news_queries()
FEEDBEAST_RSS_URLS = get_list("FEEDBEAST_RSS_URLS")
FEEDBEAST_MIN_ARTICLES = get_int("FEEDBEAST_MIN_ARTICLES", 50)
FEEDBEAST_MAX_AGE_SECONDS = get_int("FEEDBEAST_MAX_AGE_SECONDS", 432000)
FEEDBEAST_MAX_WORKERS = get_int("FEEDBEAST_MAX_WORKERS", 10)
FEEDBEAST_TIMEOUT = get_int("FEEDBEAST_TIMEOUT", 5)
FEEDBEAST_RETRIES = get_int("FEEDBEAST_RETRIES", 3)

QUANTUMLIZARD_PROVIDER_LINKLY_API_KEY = os.getenv("QUANTUMLIZARD_PROVIDER_LINKLY_API_KEY")
QUANTUMLIZARD_PROVIDER_LINKLY_WORKSPACE_ID = os.getenv("QUANTUMLIZARD_PROVIDER_LINKLY_WORKSPACE_ID")

logging.basicConfig(
    level=get_log_level(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%b %d %H:%M:%S",
)

LOG = logging.getLogger(__name__)

bot = Bot(token=TELEGRAM_BOT_TOKEN)

dp = Dispatcher()
router = Router()



redis_client_sync = redis_sync.from_url(
    REDIS_URL,
    decode_responses=REDIS_DECODE_RESPONSES,
    max_connections=REDIS_MAX_CONNECTIONS,
    socket_connect_timeout=REDIS_SOCKET_CONNECT_TIMEOUT,
    socket_timeout=REDIS_SOCKET_TIMEOUT,
    health_check_interval=REDIS_HEALTH_CHECK_INTERVAL,
    retry_on_timeout=REDIS_RETRY_ON_TIMEOUT,
)

redis_client_async = redis_asyncio.from_url(
    REDIS_URL,
    decode_responses=REDIS_DECODE_RESPONSES,
    max_connections=REDIS_MAX_CONNECTIONS,
    socket_connect_timeout=REDIS_SOCKET_CONNECT_TIMEOUT,
    socket_timeout=REDIS_SOCKET_TIMEOUT,
    health_check_interval=REDIS_HEALTH_CHECK_INTERVAL,
    retry_on_timeout=REDIS_RETRY_ON_TIMEOUT,
)


manager = TaskBeastManager(
    redis_url=REDIS_URL,
    max_tries=TASKBEAST_MAX_TRIES,
    retry_delay=TASKBEAST_RETRY_DELAY,
    encryption_key=GHOSTRELAY_ENCRYPTION_KEY,
    namespace=GHOSTRELAY_NAMESPACE,
)


feedbeast = FeedBeast(
    google_news_queries=FEEDBEAST_GOOGLE_NEWS_QUERIES,
    rss_direct_queries=FEEDBEAST_RSS_URLS,
    min_articles=FEEDBEAST_MIN_ARTICLES,
    max_age_seconds=FEEDBEAST_MAX_AGE_SECONDS,
    max_workers=FEEDBEAST_MAX_WORKERS,
    timeout=FEEDBEAST_TIMEOUT,
    retries=FEEDBEAST_RETRIES,
)



lizard = QuantumLizard(
    providers=(
        SkratProvider(
            redis_client=redis_client_sync,
            redis_ttl=None,
            redis_encryption_key=GHOSTRELAY_ENCRYPTION_KEY,
            redis_workspace_name=GHOSTRELAY_NAMESPACE
        ),
        LinklyProvider(
            redis_client=redis_client_sync,
            redis_ttl=None,
            redis_encryption_key=GHOSTRELAY_ENCRYPTION_KEY,
            redis_workspace_name=GHOSTRELAY_NAMESPACE,
            api_key=str(QUANTUMLIZARD_PROVIDER_LINKLY_API_KEY),
            workspace_id=str(QUANTUMLIZARD_PROVIDER_LINKLY_WORKSPACE_ID),
        )
    )
)


wizards = WizardsHavenRedis(
    redis_client=redis_client_async,
    protego_encryption_key=GHOSTRELAY_WIZARDS_HAVEN_PROTEGO_ENCRYPTION_KEY,
    redis_namespace=GHOSTRELAY_NAMESPACE,
)

wizards.protego.generate_encryption_key()

# there is existed a method  protego_key = ProtegoMaxima.generate_encryption_key()
# it is easy to call it wizards.protego.generate_encryption_key()




# ---------------------------------------------------------
# Articles
# ---------------------------------------------------------

async def get_latest_article_url() -> str:
    article = await asyncio.to_thread(feedbeast.pop_latest_article)

    if not article or not article.get("url"):
        return GHOSTRELAY_DEFAULT_URL

    url = article["url"]

    if "news.google.com" in url.lower():
        try:
            return await asyncio.to_thread(resolve_google_news_url, url) or url
        except Exception:
            LOG.exception("Failed to resolve Google News URL")

    return url



# ---------------------------------------------------------
# TaskBeast tasks
# ---------------------------------------------------------

@manager.task("send_news_article")
async def send_news(chat_id: int) -> None:
    article_url = await get_latest_article_url()
    await bot.send_message(chat_id, article_url)


@manager.task("make_news_delivery")
async def make_news_delivery() -> None:
    chat_ids = await wizards.get_all_wizards()
    for chat_id in chat_ids:
        await manager.enqueue("send_news_article", chat_id)
        await asyncio.sleep(0.5)

    await manager.enqueue("make_news_delivery", delay=60*60*24)



@manager.task("delete_message")
async def delete_message(chat_id: int, message_id: int) -> None:
    await bot.delete_message(chat_id, message_id)


@manager.task("update_link")
async def update_short_link(silk_link: str, article_url: str) -> None:
    await asyncio.to_thread(lizard.update_link, silk_link, article_url)


# ---------------------------------------------------------
# Telegram handlers
# ---------------------------------------------------------

@router.message(CommandStart())
async def handle_start(message: Message, command: CommandObject) -> None:
    chat_id = message.chat.id

    await wizards.enroll_wizard(chat_id)

    if TELEGRAM_ACCESS_CODE and command.args == TELEGRAM_ACCESS_CODE:
        await wizards.promote_to_phoenix_guard(chat_id)

    await manager.enqueue("send_news_article", chat_id)


@router.message(Command("news"))
async def handle_news(message: Message) -> None:
    await manager.enqueue("send_news_article", message.chat.id)


async def process_wizards_phoenix_guard(message: Message) -> None:
    started_at = time.monotonic()
    chat_id = message.chat.id

    await manager.enqueue(
        "delete_message",
        chat_id,
        message.message_id,
        delay=GHOSTRELAY_MARAUDER_HIDE_DELAY,
    )

    marauder_link, ttl_marauder = get_marauder_link_with_ttl(message)

    if not marauder_link:
        return

    article_url = await get_latest_article_url()

    ttl_marauder = ttl_marauder if ttl_marauder is not None else GHOSTRELAY_MARAUDER_LINK_LIFETIME

    short_link = await asyncio.to_thread(lizard.create_link, article_url, ttl=ttl_marauder+30)

    reply_msg = await bot.send_message(
        chat_id,
        short_link,
        reply_to_message_id=message.message_id,
    )

    await asyncio.sleep(GHOSTRELAY_MARAUDER_PREVIEW_SWITCH_DELAY)

    await asyncio.to_thread(
        lizard.update_link,
        short_link,
        marauder_link,
    )

    elapsed = time.monotonic() - started_at

    reply_hide_delay = max(
        0,
        GHOSTRELAY_MARAUDER_HIDE_DELAY
        - GHOSTRELAY_MARAUDER_REPLY_HIDE_OFFSET
        - elapsed,
    )

    await manager.enqueue(
        "delete_message",
        chat_id,
        reply_msg.message_id,
        delay=reply_hide_delay,
    )

    await manager.enqueue(
        "update_link",
        short_link,
        article_url,
        delay=ttl_marauder,
    )



@router.message()
async def handle_message(message: Message) -> None:
    if await wizards.is_in_phoenix_guard(message.chat.id):
        await process_wizards_phoenix_guard(message)
    else:
        await manager.enqueue("send_news_article", message.chat.id)


dp.include_router(router)


async def run_async() -> None:
    try:
        async with manager:
            await manager.start()

            await manager.enqueue("make_news_delivery", delay=60)

            await dp.start_polling(bot)
    finally:
        await redis_client_async.aclose()
        await bot.session.close()


def main() -> None:
    asyncio.run(run_async())


if __name__ == "__main__":
    main()
