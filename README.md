# resy-bot

CLI tool to snipe restaurant reservations on Resy the moment they open.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Setup

### 1. Create config

```bash
resy-bot config init
```

This creates `~/.resy-bot/config.toml`. Edit it with your credentials:

```toml
[resy]
email = "you@example.com"
password = "your-password"

[twilio]
account_sid = "AC..."
auth_token = "..."
from_number = "+1234567890"
to_number = "+1987654321"

[preferences]
party_size = 2
preferred_times = ["19:00", "19:30", "20:00"]
```

Twilio is optional — if not configured, notifications are skipped and results print to the terminal only.

### 2. Login

```bash
resy-bot login
```

Authenticates with Resy and saves your auth token and payment method ID to the config. Tokens expire roughly every 7 days — re-run `login` to refresh.

## Usage

### Search for a restaurant

```bash
resy-bot search "Carbone"
```

Returns venue IDs you'll need for the snipe command.

### Snipe a reservation

```bash
resy-bot snipe \
  --venue-id 1234 \
  --date 2026-05-07 \
  --times "19:00,19:30,20:00" \
  --release-time "09:00"
```

The bot waits until the release time (default 9:00 AM ET), then polls for slots and books the best match as fast as possible.

#### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--venue-id` | required | Restaurant venue ID from `search` |
| `--date` | required | Target date (YYYY-MM-DD) |
| `--times` | from config | Preferred times: `"19:00,19:30"` or range `"19:00-20:30"` |
| `--release-time` | `09:00` | When the restaurant releases tables (HH:MM, ET) |
| `--party-size` | from config | Party size |
| `--table-type` | none | Filter by type, e.g. `"Dining Room"` |
| `--dry-run` | off | Find slots but don't book |
| `--retries` | 5 | Max booking attempts |
| `--retry-window` | 10 | Seconds to keep retrying |

### Dry run

Test without actually booking:

```bash
resy-bot snipe --venue-id 1234 --date 2026-05-07 --dry-run
```

### Check config

```bash
resy-bot config show
```

## How it works

1. Waits until 2 seconds before the release time
2. Polls Resy's `/4/find` endpoint at 4 requests/second
3. When slots appear, picks the best match based on your preferred times
4. Calls `/3/details` → `/3/book` to confirm the reservation
5. Sends an SMS notification with the result (if Twilio is configured)
