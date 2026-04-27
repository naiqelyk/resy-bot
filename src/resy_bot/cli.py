from __future__ import annotations

import sys

import click

from resy_bot.config import Config, load_config, save_config, init_config, CONFIG_PATH
from resy_bot.client import ResyClient, ResyAPIError


@click.group()
def main():
    """Resy reservation sniper."""


@main.group()
def config():
    """Manage configuration."""


@config.command("init")
def config_init():
    """Create config file template at ~/.resy-bot/config.toml."""
    path = init_config()
    click.echo(f"Config created at {path}")
    click.echo("Edit it with your Resy credentials and Twilio settings.")


@config.command("show")
def config_show():
    """Show current config (passwords redacted)."""
    cfg = load_config()
    click.echo(f"Config: {CONFIG_PATH}")
    click.echo(f"  Resy email:     {cfg.resy.email}")
    click.echo(f"  Resy auth:      {'set' if cfg.resy.auth_token else 'not set'}")
    click.echo(f"  Payment method: {cfg.resy.payment_method_id or 'not set'}")
    click.echo(f"  Twilio:         {'configured' if cfg.twilio.account_sid else 'not configured'}")
    click.echo(f"  Party size:     {cfg.preferences.party_size}")
    click.echo(f"  Preferred times: {', '.join(cfg.preferences.preferred_times)}")


@main.command()
def login():
    """Authenticate with Resy and store auth token."""
    cfg = load_config()
    if not cfg.resy.email or not cfg.resy.password:
        click.echo("Set email and password in config first: resy-bot config init", err=True)
        sys.exit(1)

    client = ResyClient(cfg.resy.api_key)
    try:
        result = client.login(cfg.resy.email, cfg.resy.password)
    except ResyAPIError as e:
        click.echo(f"Login failed: {e}", err=True)
        sys.exit(1)
    finally:
        client.close()

    token = result.get("token", "")
    payment_methods = result.get("payment_method_id", 0)

    cfg.resy.auth_token = token
    cfg.resy.payment_method_id = payment_methods
    save_config(cfg)

    click.echo("Logged in successfully.")
    click.echo(f"  Auth token saved (expires in ~7 days)")
    click.echo(f"  Payment method ID: {payment_methods}")


@main.command()
@click.argument("query")
def search(query: str):
    """Search for restaurants by name."""
    cfg = load_config()
    client = ResyClient(cfg.resy.api_key, cfg.resy.auth_token)
    try:
        results = client.search(query)
    except ResyAPIError as e:
        click.echo(f"Search failed: {e}", err=True)
        sys.exit(1)
    finally:
        client.close()

    if not results:
        click.echo("No results found.")
        return

    for venue in results[:10]:
        venue_id = venue.get("objectID", venue.get("id", {}).get("resy", "?"))
        name = venue.get("name", "?")
        neighborhood = venue.get("locality", {})
        if isinstance(neighborhood, dict):
            neighborhood = neighborhood.get("name", "")
        cuisine = venue.get("cuisine", [])
        if isinstance(cuisine, list):
            cuisine = ", ".join(cuisine)
        click.echo(f"  {venue_id:>8}  {name}  —  {neighborhood}  ({cuisine})")


@main.command()
@click.option("--venue-id", required=True, type=int, help="Restaurant venue ID (from search)")
@click.option("--date", required=True, help="Target date (YYYY-MM-DD)")
@click.option("--party-size", type=int, default=None, help="Party size (default from config)")
@click.option("--times", default=None, help="Preferred times: '19:00,19:30' or '19:00-20:30'")
@click.option("--release-time", default="09:00", help="When slots open (HH:MM ET, default 09:00)")
@click.option("--table-type", default=None, help="Filter by table type, e.g. 'Dining Room'")
@click.option("--dry-run", is_flag=True, help="Find slots but don't actually book")
@click.option("--retries", type=int, default=5, help="Max booking attempts (default 5)")
@click.option("--retry-window", type=int, default=10, help="Seconds to keep retrying (default 10)")
def snipe(
    venue_id: int,
    date: str,
    party_size: int | None,
    times: str | None,
    release_time: str,
    table_type: str | None,
    dry_run: bool,
    retries: int,
    retry_window: int,
):
    """Snipe a reservation the moment slots open."""
    from resy_bot.sniper import snipe as run_snipe, _parse_preferred_times
    from resy_bot.notify import send_sms

    cfg = load_config()

    if not cfg.resy.auth_token:
        click.echo("Not logged in. Run: resy-bot login", err=True)
        sys.exit(1)

    party_size = party_size or cfg.preferences.party_size
    if times:
        preferred_times = _parse_preferred_times(times)
    else:
        preferred_times = cfg.preferences.preferred_times

    click.echo(f"Target: venue {venue_id} on {date}, party of {party_size}")
    click.echo(f"Preferred times: {', '.join(preferred_times)}")
    click.echo(f"Release time: {release_time} ET")
    if dry_run:
        click.echo("[DRY RUN MODE]")

    client = ResyClient(cfg.resy.api_key, cfg.resy.auth_token)
    try:
        result = run_snipe(
            client=client,
            venue_id=venue_id,
            date=date,
            party_size=party_size,
            preferred_times=preferred_times,
            release_time=release_time,
            table_type=table_type,
            dry_run=dry_run,
            retries=retries,
            retry_window=retry_window,
            payment_method_id=cfg.resy.payment_method_id,
        )
    finally:
        client.close()

    if result and not dry_run:
        token = result.get("resy_token", "N/A")
        msg = f"Booked! Venue {venue_id} on {date} at party of {party_size}. Confirmation: {token}"
        send_sms(cfg.twilio, msg)
    elif not result:
        msg = f"Failed to book venue {venue_id} on {date}."
        send_sms(cfg.twilio, msg)
        sys.exit(1)
