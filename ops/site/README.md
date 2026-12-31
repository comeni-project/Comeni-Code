# A Comeni Code site

You need a 64-bit Intel or AMD server with Debian 13 or Ubuntu 24.04 or newer, a name that leads to it, and Docker Engine 28 or
newer with Compose 2.30 or newer. Debian's and Ubuntu's own packages may be older: use
[Docker's](https://docs.docker.com/engine/install/).

## Start it

```
cp env.example .env
```

Open `.env` and set the address (`CODE_WEB_ORIGIN`) and who runs the site (`CODE_RUN_BY`). Then:

```
docker compose up -d --wait
docker compose exec api python apps/api/manage.py createsuperuser
```

Open the address and sign in. *Open Studio*, then *People*, adds everyone else: each person gets a link to set their password.
*Studio*, *AI*, connects a model, if you want one: the site works without.

## When something is wrong

- **`service "prepare" didn't complete successfully`**: a setting is wrong, and the site is down until it is right.
  `docker compose logs prepare` says which. After any change, `docker compose run --rm prepare` says so while the site still runs.
- **`service "content" didn't complete successfully`**: `docker compose logs content`.
- **The browser says the connection is not secure**: the certificate did not come. `docker compose logs web` says why; most
  often the name does not lead here yet, or ports 80 and 443 are closed.
- **`port is already allocated`**: another web server runs here. Either stop it, or use the block *Behind a proxy* in `.env`.
- **The network cannot be made**, on a server without IPv6: put this in `compose.override.yaml`:

  ```yaml
  networks:
    default:
      enable_ipv6: false
  ```

- Anything else: `docker compose ps`, and the health page at `/health`.

## What to know

- It starts again by itself after a reboot. `docker compose down` stops it and keeps everything.
- **`docker compose down -v` deletes it all**: people, answers, certificates and the keys that open them.
- **There is no upgrade or backup yet that we have tested.** Until a release brings them, do not unpack a newer release over this
  one, and copy the server's disk if what is here matters.
- Lessons update by themselves, once a day. What is kept about people, and which addresses the server speaks to:
  [the data sheet](https://github.com/comeni-project/Comeni-Code/blob/main/docs/reference/data-sheet.md).
