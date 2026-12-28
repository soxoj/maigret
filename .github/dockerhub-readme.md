# Maigret

Maigret collects a dossier on a person **by username only**, checking for accounts on 10,000+ sites and gathering all the available information from web pages. No API keys required.

Source code, documentation and issues: [github.com/soxoj/maigret](https://github.com/soxoj/maigret)

## Tags

| Tag | What it runs |
|---|---|
| `latest` | Command-line tool, built from the `main` branch |
| `web` | Web interface on port 5000, built from the `main` branch |
| `<commit>`, `web-<commit>` | The same two images pinned to a specific commit |

Both are built for `linux/amd64` and `linux/arm64`.

## Command line

Search for a username:

```bash
docker run --rm soxoj/maigret USERNAME
```

Save HTML and PDF reports to `./reports` on your machine:

```bash
docker run --rm -v "$PWD/reports:/app/reports" soxoj/maigret USERNAME --html --pdf
```

The reports belong to root. To save them as your own user, add `--user` and give that user a home folder:

```bash
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/reports:/app/reports" soxoj/maigret USERNAME --html
```

Without `-e HOME=/tmp` Maigret stops with `PermissionError: '/.maigret'`.

Some useful options:

```bash
docker run --rm soxoj/maigret USERNAME -a           # check all sites, not just the top 500
docker run --rm soxoj/maigret USERNAME --tags us    # only sites tagged with a country or category
docker run --rm soxoj/maigret --help                # everything else
```

## Web interface

```bash
docker run --rm -p 127.0.0.1:5000:5000 soxoj/maigret:web
```

Then open http://localhost:5000. To use another port:

```bash
docker run --rm -e PORT=8080 -p 127.0.0.1:8080:8080 soxoj/maigret:web
```

To use it from other devices on your network, publish the port without `127.0.0.1:` and set a password (any username works):

```bash
docker run --rm -e MAIGRET_WEB_PASSWORD=choose-one -p 5000:5000 soxoj/maigret:web
```

## Building the images yourself

```bash
git clone https://github.com/soxoj/maigret && cd maigret
docker build -t maigret .                    # command line
docker build --target web -t maigret-web .   # web interface
```

More options and examples are in the [documentation](https://maigret.readthedocs.io/).
