# A Comeni Code site

You need a 64-bit Intel or AMD server with Debian 13 or Ubuntu 24.04 or newer, a name that leads to it, and Docker Engine 28 or
newer with Compose 2.30 or newer. Debian's and Ubuntu's own packages may be older: use
[Docker's](https://docs.docker.com/engine/install/).

## Start it

```
cp env.example .env
```

Open `.env` and set the address (`CODE_WEB_ORIGIN`). Then:

```
docker compose up -d --wait
docker compose exec api python apps/api/manage.py createsuperuser
```

Open the address and sign in. *Open Studio*, then *Settings*, is where you say who runs the site, for its privacy page, and set up mail,
sign-up and signing in with GitHub. It lists what is left to set up, and is where you choose to write your own lessons instead of showing the published ones. *People* adds everyone else: each person gets a link to set their password.
*Studio*, *AI*, connects a model, if you want one: the site works without.

## Back it up

Set `CODE_BACKUPS` in `.env` (what it can be is written there), then:

```
docker compose up -d --wait
./site backup
```

It prints **the recovery key. Keep it somewhere that is not this server, with a copy of `.env`** (and of `tls/` and `compose.override.yaml`, if you use them):
nobody can open the backups without the key, we cannot either. From then on a copy is made each hour, and the newest is read back each day. Operators see a notice in Studio when that fails.
Copies are kept for 30 days. Whoever takes over this server can delete them too, so if your storage can keep old versions, turn that on.

A new disk, or another address in `CODE_BACKUPS`: `./site backup` asks before it begins there.

With `folder`, the site must be allowed to write there: `sudo chown -R 10001 backups`.

## Bring it back

On the same server, or on a new one with this archive unpacked and the files you kept in it, before anything is started there:

```
./site restore
./site open
```

`restore` lists the copies, the last hours and one of each day before, and asks for the recovery key where it needs it. The site is then **closed**: it answers nobody and sends nothing. `open` shows
who is on the older list of people and lets you remove who should not be. If it was only a rehearsal, `./site restore --undo` goes back, or on another server,
`docker compose down -v`.

A connected model asks for its key again on a new server, under *Studio*, *AI*, and so do the passwords and the GitHub App kept in *Settings*.

## Move to a newer release

Studio tells operators when one is out. Download its `comeni-code-site.tar.gz`, look for new settings in its notes, then:

```
./site upgrade comeni-code-site.tar.gz
```

The site stops for some minutes. **The new release gets a copy of the database, and serves nobody until it is well.** If anything fails, the old release starts again with all it held, and
the message says why. If the server or your connection fails half way, run the same command again.

- It needs room for twice the database and 2 GB, besides the new images.
- Your `.env`, `tls/`, `backups/` and `compose.override.yaml` stay as they are. Do not unpack a newer archive over the site yourself: it will refuse to start.
- **Keep the archive you installed.** Once the new release is confirmed, going back means installing the old archive on an empty server and restoring a backup the old release made, without what was done since.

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
- Lessons update by themselves, once a day. What is kept about people, and which addresses the server speaks to:
  [the data sheet](https://github.com/comeni-project/Comeni-Code/blob/main/docs/reference/data-sheet.md).
