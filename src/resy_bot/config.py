from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import tomli_w

CONFIG_DIR = Path.home() / ".resy-bot"
CONFIG_PATH = CONFIG_DIR / "config.toml"

DEFAULT_API_KEY = "VbWk7s3L4KiK5fzlO7JD3Q5EYolJI7n5"


@dataclass
class ResyConfig:
    api_key: str = DEFAULT_API_KEY
    email: str = ""
    password: str = ""
    auth_token: str = ""
    payment_method_id: int = 0


@dataclass
class TwilioConfig:
    account_sid: str = ""
    auth_token: str = ""
    from_number: str = ""
    to_number: str = ""


@dataclass
class Preferences:
    party_size: int = 2
    preferred_times: list[str] = field(default_factory=lambda: ["19:00", "19:30", "20:00"])


@dataclass
class Config:
    resy: ResyConfig = field(default_factory=ResyConfig)
    twilio: TwilioConfig = field(default_factory=TwilioConfig)
    preferences: Preferences = field(default_factory=Preferences)


def _to_dict(config: Config) -> dict:
    return {
        "resy": {
            "api_key": config.resy.api_key,
            "email": config.resy.email,
            "password": config.resy.password,
            "auth_token": config.resy.auth_token,
            "payment_method_id": config.resy.payment_method_id,
        },
        "twilio": {
            "account_sid": config.twilio.account_sid,
            "auth_token": config.twilio.auth_token,
            "from_number": config.twilio.from_number,
            "to_number": config.twilio.to_number,
        },
        "preferences": {
            "party_size": config.preferences.party_size,
            "preferred_times": config.preferences.preferred_times,
        },
    }


def _from_dict(data: dict) -> Config:
    resy_data = data.get("resy", {})
    twilio_data = data.get("twilio", {})
    prefs_data = data.get("preferences", {})
    return Config(
        resy=ResyConfig(
            api_key=resy_data.get("api_key", DEFAULT_API_KEY),
            email=resy_data.get("email", ""),
            password=resy_data.get("password", ""),
            auth_token=resy_data.get("auth_token", ""),
            payment_method_id=resy_data.get("payment_method_id", 0),
        ),
        twilio=TwilioConfig(
            account_sid=twilio_data.get("account_sid", ""),
            auth_token=twilio_data.get("auth_token", ""),
            from_number=twilio_data.get("from_number", ""),
            to_number=twilio_data.get("to_number", ""),
        ),
        preferences=Preferences(
            party_size=prefs_data.get("party_size", 2),
            preferred_times=prefs_data.get("preferred_times", ["19:00", "19:30", "20:00"]),
        ),
    )


def load_config() -> Config:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"Config not found at {CONFIG_PATH}. Run: resy-bot config init"
        )
    with open(CONFIG_PATH, "rb") as f:
        data = tomllib.load(f)
    return _from_dict(data)


def save_config(config: Config) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "wb") as f:
        tomli_w.dump(_to_dict(config), f)


def init_config() -> Path:
    if CONFIG_PATH.exists():
        return CONFIG_PATH
    save_config(Config())
    return CONFIG_PATH
