
import hashlib
import hmac
import secrets
import string

import redis.asyncio as redis

from cryptography.fernet import Fernet, InvalidToken


class ProtegoMaxima:

    def __init__(self, encryption_key: str | None = None):
        self.fernet = None
        self.hash_key = None

        if encryption_key is None or encryption_key == "":
            return

        if not isinstance(encryption_key, str):
            raise ValueError("Invalid encryption key")

        try:
            key = encryption_key.encode("ascii")
            self.fernet = Fernet(key)
            self.hash_key = hmac.new(
                key, b"phoenix-guards", hashlib.sha256
            ).digest()
        except (ValueError, UnicodeEncodeError) as exc:
            raise ValueError("Invalid encryption key") from exc

    def encrypt(self, value: str) -> str:
        if not isinstance(value, str):
            raise TypeError("Value must be a string")

        return (
            self.fernet.encrypt(value.encode()).decode("ascii")
            if self.fernet else value
        )

    def decrypt(self, value: str) -> str:
        if not isinstance(value, str):
            raise TypeError("Value must be a string")

        if not self.fernet:
            return value

        try:
            return self.fernet.decrypt(value.encode("ascii")).decode()
        except (InvalidToken, UnicodeEncodeError, UnicodeDecodeError) as exc:
            raise ValueError("Unable to decrypt value") from exc

    def hash(self, value: str) -> str:
        if not isinstance(value, str):
            raise TypeError("Value must be a string")

        return (
            hmac.new(self.hash_key, value.encode(), hashlib.sha256).hexdigest()
            if self.hash_key else value
        )

    @staticmethod
    def generate_encryption_key() -> str:
        return Fernet.generate_key().decode("ascii")


class WizardsHavenRedis:

    PADDING_BATCH_SIZE = 1000
    PADDING_DIVISOR = 11

    def __init__(
        self,
        redis_client: redis.Redis,
        protego_encryption_key: str | None = None,
        redis_namespace: str = "wizards-haven",
        redis_wizards_set_name: str = "wizards",
        redis_phoenix_guards_set_name: str = "phoenix_guards",
        redis_padding_max_records: int = 100_000,
    ):
        if (
            isinstance(redis_padding_max_records, bool)
            or not isinstance(redis_padding_max_records, int)
            or redis_padding_max_records < 1
        ):
            raise ValueError("Invalid redis padding maximum records")

        self.redis = redis_client
        print('🟣 protego_encryption_key: ', protego_encryption_key)
        self.protego = ProtegoMaxima(protego_encryption_key)
        self.redis_padding_max_records = redis_padding_max_records

        self.wizards_key = (
            f"{redis_namespace}:{self.protego.hash(redis_wizards_set_name)}"
        )
        self.phoenix_guards_key = (
            f"{redis_namespace}:{self.protego.hash(redis_phoenix_guards_set_name)}"
        )

        self.wizards_lock = f"{self.wizards_key}:padding-lock"
        self.phoenix_guards_lock = f"{self.phoenix_guards_key}:padding-lock"

    @staticmethod
    def _validate_wizard_id(wizard_id: int) -> None:
        if isinstance(wizard_id, bool) or not isinstance(wizard_id, int) or wizard_id < 0:
            raise ValueError("Invalid wizard ID")

    def calculate_padding(self, current: int) -> int:
        return max(
            0,
            (self.redis_padding_max_records - current) // self.PADDING_DIVISOR,
        )

    @staticmethod
    def conjure_dementors(count: int, length: int) -> set[str]:
        alphabet = string.ascii_letters + string.digits
        length = max(length, 16)

        values = set()
        while len(values) < count:
            values.add(
                "".join(secrets.choice(alphabet) for _ in range(length))
            )

        return values

    async def _pad_redis_set(
        self,
        key: str,
        lock_key: str,
        value: str,
        fake_length: int,
    ) -> None:
        if not self.protego.fernet:
            await self.redis.sadd(key, value)
            return

        async with self.redis.lock(lock_key, timeout=120, blocking_timeout=30):
            if not await self.redis.sadd(key, value):
                return

            count = self.calculate_padding(await self.redis.scard(key))
            if not count:
                return

            fake_values = [
                self.protego.encrypt(item)
                for item in self.conjure_dementors(count, fake_length)
            ]

            for start in range(0, len(fake_values), self.PADDING_BATCH_SIZE):
                await self.redis.sadd(
                    key, *fake_values[start:start + self.PADDING_BATCH_SIZE]
                )

    async def enroll_wizard(self, wizard_id: int) -> None:
        self._validate_wizard_id(wizard_id)

        await self._pad_redis_set(
            self.wizards_key,
            self.wizards_lock,
            self.protego.encrypt(str(wizard_id)),
            len(str(wizard_id)),
        )

    async def get_all_wizards(self) -> set[int]:
        return {
            int(value)
            for item in await self.redis.smembers(self.wizards_key)
            if (value := self.protego.decrypt(item)).isdecimal()
        }

    async def promote_to_phoenix_guard(self, wizard_id: int) -> None:
        self._validate_wizard_id(wizard_id)

        await self._pad_redis_set(
            self.phoenix_guards_key,
            self.phoenix_guards_lock,
            self.protego.hash(str(wizard_id)),
            64,
        )

    async def is_in_phoenix_guard(self, wizard_id: int) -> bool:
        self._validate_wizard_id(wizard_id)

        return await self.redis.sismember(
            self.phoenix_guards_key,
            self.protego.hash(str(wizard_id)),
        )
