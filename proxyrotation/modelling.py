import enum
from dataclasses import dataclass, field
from typing import Self


class Anonymity(enum.StrEnum):
    """The enum for proxy anonymity"""

    high = "elite proxy"
    medium = "anonymous"
    weak = "transparent"
    unknown = "unknown"

    @classmethod
    def from_string(cls, value: str) -> Self:
        try:
            return cls(value)
        except ValueError:
            return cls.unknown


@dataclass(frozen=True, slots=True)
class Proxy:
    """proxy address object

    Attributes:
        host: The proxy IPv4 host address
        port: The proxy port number
        countrycode: The proxy ISO 3166-1 alpha-2 country code
        anonymity: The proxy anonymity level
        secure: If HTTPS protocol is supported or not
    """

    host: str = field(hash=True)
    port: int = field(hash=True)
    countrycode: str = field(hash=False)
    anonymity: Anonymity = field(hash=False)
    secure: bool = field(hash=False)

    @property
    def peername(self) -> str:
        return f"{self.host}:{self.port}"

    @property
    def protocol(self) -> str:
        return "HTTPS" if self.secure else "HTTP"

    @property
    def scheme(self) -> str:
        return self.protocol.lower()
