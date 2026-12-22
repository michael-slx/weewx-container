# weewx-container

Container images for [WeeWX](https://weewx.com/), published at
`ghcr.io/michael-slx/weewx-container`.

- [What this project does](#what-this-project-does)
- [Using the container](#using-the-container)
- [Building the image yourself](#building-the-image-yourself)
- [Copyright and disclaimer](#copyright-and-disclaimer)
- [AI notice](#ai-notice)

---

### Tags

| Tag                  | Points to                                                     |
| -------------------- | ------------------------------------------------------------- |
| `latest`             | the newest stable WeeWX release on PyPI                       |
| `5`, `5.6`           | the newest release built from this major or major.minor line   |
| `5.6.0-amd64`, `5.6.0-arm64` | the image of one WeeWX version for one architecture    |

The tags `latest`, `5` and `5.6` always point to the newest WeeWX release.
When WeeWX 5.7.0 appears, the next run tags its image `latest`, `5` and `5.7`,
and `5.6` keeps pointing to the last 5.6 release that was built.

### Inside the image

| Variable             | Value                         | Contents                                                             |
| -------------------- | ----------------------------- | -------------------------------------------------------------------- |
| `WEEWX_BASE_DIR`     | `/weewx`                      | Directory of everything listed below                                 |
| `WEEWX_VENV_DIR`     | `/weewx/venv`                 | Python virtual environment with WeeWX; not a volume                   |
| `WEEWX_DATA_DIR`     | `/weewx/data`                 | **Volume.** The station: `weewx.conf`, `skins/`, `bin/user/` (extensions), `archive/` (database), `requirements.txt` |
| `WEEWX_CONFIG`       | `/weewx/data/weewx.conf`      | The configuration file                                               |
| `WEEWX_REQUIREMENTS` | `/weewx/data/requirements.txt` | Python packages to install at start-up (the input to the lock)       |
| `WEEWX_PYLOCK`       | `/weewx/pylock.toml`          | Lock file generated from `WEEWX_REQUIREMENTS` and installed from      |
| `WEEWX_HTML_DIR`     | `/weewx/public_html`          | **Volume.** Directory for the generated reports                       |

The image contains WeeWX, the `tzdata` package with the IANA timezone database,
and nothing else: no web server, no syslog service. The container opens no
ports.

### What happens when a container starts

The entrypoint does the following:

1. It activates the virtual environment in `/weewx/venv`.
2. If `requirements.txt` exists and no `pylock.toml` exists yet, it runs
   `pip lock -r /weewx/data/requirements.txt` to generate `/weewx/pylock.toml`.
3. It runs `pip install -r /weewx/pylock.toml` from that lock file.
4. It runs the command that was passed to the container, for example
   `weectl station create`. Without a command it starts
   `weewxd --config /weewx/data/weewx.conf`.

## Using the container

### What you need

- A container engine such as Docker. The commands below use `docker run` with
  named volumes and, in one example, `docker compose`.
- Access to `ghcr.io` to pull the image.
- Access to PyPI whenever `requirements.txt` lists packages, because the
  entrypoint installs them (and generates the lock file on first start).

### 1. Pull the image

```bash
docker pull ghcr.io/michael-slx/weewx-container:5.6
```

### 2. Create a station

Everything that belongs to a WeeWX station lives in one directory: the
configuration file `weewx.conf`, the skins, the extensions and the database.
In this image that directory is `/weewx/data`. It is stored in a volume, so it
is kept when the container is replaced.

The following command uses two named volumes, `weewx-data` for the station and
`weewx-html` for the reports, and creates a new station in the data volume with
WeeWX's `weectl station create`:

```bash
docker run --rm \
  --mount type=volume,source=weewx-data,target=/weewx/data \
  --mount type=volume,source=weewx-html,target=/weewx/public_html \
  ghcr.io/michael-slx/weewx-container:5.6 \
  weectl station create /weewx/data --no-prompt \
    --driver weewx.drivers.vantage \
    --location "My weather station" \
    --latitude 48.21 --longitude 16.37 \
    --altitude 160,meter \
    --units metric \
    --html-root /weewx/public_html
```

- `--driver` selects the driver for your station, for example
  `weewx.drivers.vantage` for a Davis Vantage station or
  `weewx.drivers.simulator` for generated data. The drivers that come with
  WeeWX are listed in the
  [WeeWX documentation](https://weewx.com/docs/5.6/).
- `--units` accepts `us`, `metricwx` or `metric`.
- `--html-root` makes WeeWX write its reports to `/weewx/public_html`, the
  reports volume of the image. Without it, the reports go to a directory inside
  the station, see [Move the reports to the public_html volume](#move-the-reports-to-the-public_html-volume).
- `--no-prompt` applies the given options and WeeWX's defaults for everything
  else. To be asked for the settings instead, leave out `--no-prompt` and the
  options and add `-it` to the `docker run` command.

The command expects an empty data volume. If `/weewx/data/weewx.conf` already
exists, `weectl station create` stops with
`Config file /weewx/data/weewx.conf already exists` and leaves the file as it
is.

The volumes are created the first time a command uses them. A named volume takes
the owner and permissions from the image. If you prefer directories on the
host, bind-mount them instead of the named volumes, but note that the container
runs as the user `weewx` with uid and gid 1000: such a directory must be
writable by that user.

On hosts with SELinux enforcing, such as Fedora and RHEL, mount the volumes
with `:z`, see [SELinux on Fedora and RHEL](#selinux-on-fedora-and-rhel).

### 3. Change the configuration

The configuration file is `weewx.conf` in the data volume, inside the container
it is `/weewx/data/weewx.conf`. Two settings are specific to running WeeWX in
this container.

#### Log to the console instead of syslog

A station created by `weectl station create` has no `[Logging]` section in its
`weewx.conf`. WeeWX then falls back to its built-in defaults, which send the
log to syslog. There is no syslog service in the container, so `docker logs`
would show nothing from weewxd. The log has to go to the console instead. Add
this section to `weewx.conf`:

```ini
[Logging]

    [[root]]
        handlers = console,
```

WeeWX merges the `[Logging]` section of `weewx.conf` over its defaults, which
already define the `console` handler writing to standard output. With this
section, the root logger uses `console` instead of `syslog`.

> **The trailing comma is required.** It makes WeeWX read `handlers` as a list
> with one entry. Without the comma, weewxd fails with
> `Unable to configure root logger`, and a container with a restart policy
> restarts again and again.

With a named volume, a one-off container can append the section to the file.
Run this once:

```bash
docker run --rm \
  --mount type=volume,source=weewx-data,target=/weewx/data \
  ghcr.io/michael-slx/weewx-container:5.6 \
  sh -c 'printf "\n[Logging]\n\n    [[root]]\n        handlers = console,\n" >> /weewx/data/weewx.conf'
```

To edit the file by hand, use the `vi` that is part of the image, or a bind
mount with your own editor:

```bash
docker run --rm -it \
  --mount type=volume,source=weewx-data,target=/weewx/data \
  ghcr.io/michael-slx/weewx-container:5.6 \
  vi /weewx/data/weewx.conf
```

From then on, `docker logs` shows the log of weewxd, for example:

```text
2026-12-11 18:32:08 weewxd[1]: INFO weewx.engine: Loading station type Simulator (weewx.drivers.simulator)
2026-12-11 18:32:08 weewxd[1]: INFO weewxd: Starting up weewx version 5.6.0
2026-12-11 18:32:08 weewxd[1]: INFO weewx.engine: Starting main packet loop.
```

#### Move the reports to the public_html volume

By default, WeeWX writes its reports to `public_html` inside the station
directory. In the container that is `/weewx/data/public_html`, a directory in
the data volume. It is not `/weewx/public_html`, the reports volume that the
image provides for them. WeeWX only uses that volume when `HTML_ROOT` is set to
it.

The station from step 2 was created with `--html-root /weewx/public_html`,
which writes this setting to `weewx.conf`. For a station that already exists,
set `HTML_ROOT` in the `[StdReport]` section:

```ini
[StdReport]

    # Where the generated reports should go, relative to WEEWX_ROOT
    HTML_ROOT = /weewx/public_html
```

With a named volume, the setting can be changed with a one-off container:

```bash
docker run --rm \
  --mount type=volume,source=weewx-data,target=/weewx/data \
  ghcr.io/michael-slx/weewx-container:5.6 \
  sh -c 'sed -i "s|^    HTML_ROOT = public_html$|    HTML_ROOT = /weewx/public_html|" /weewx/data/weewx.conf'
```

The reports then end up in the `weewx-html` volume, where a web server can read
them without getting access to the station data. To serve them from a web server
on the host, bind-mount a directory of the host at `/weewx/public_html` instead
of the named volume.

A new station has one enabled report, the `SeasonsReport`, which uses
`HTML_ROOT`. The `SmartphoneReport` and the `MobileReport` are disabled and
have their own relative `HTML_ROOT` (`public_html/smartphone` and
`public_html/mobile`), which is resolved inside the station directory. Change
them as well if you enable them.

### 4. Add Python packages with requirements.txt

The entrypoint looks for `requirements.txt` in the station directory, inside
the container `/weewx/data/requirements.txt`. The first time a container starts
with that file, it runs `pip lock` to generate `/weewx/pylock.toml` with
pinned, resolved versions and hashes, then installs the packages from that lock
file before it starts weewxd. On later starts it reuses the existing lock file,
so installed versions stay reproducible. The lock file lives in the image's base
directory, not the data volume, so each container image gets its own lock. List
in this file what your station driver or an extension needs in addition to
WeeWX, one package per line:

```text
requests
```

With a named volume, the file is created with a one-off container:

```bash
docker run --rm \
  --mount type=volume,source=weewx-data,target=/weewx/data \
  ghcr.io/michael-slx/weewx-container:5.6 \
  sh -c 'printf "requests\n" > /weewx/data/requirements.txt'
```

- The log of the container starts with
  `Installing requirements from /weewx/pylock.toml`. The first start also
  logs `Locking dependencies from /weewx/data/requirements.txt ...`. Without
  the `requirements.txt` file, it starts with
  `No requirements file found at /weewx/data/requirements.txt`.
- The packages are installed into the virtual environment of the image, and the
  lock file lives in the base directory, both of which are not volumes. When the
  container is removed and created again, the lock is regenerated and the
  packages installed again from it. Keep the `requirements.txt` file complete
  for that reason.
- To change a dependency, update `requirements.txt` and delete
  `/weewx/pylock.toml` so the entrypoint re-locks on the next start.
- The dependencies of WeeWX itself are already part of the image. For WeeWX
  5.6.0, these are `configobj`, `CT3`, `ephem`, `Pillow`, `PyMySQL`, `pyserial`
  and `pyusb`.

### 5. Start weewxd

```bash
docker run -d \
  --name weewx \
  --restart unless-stopped \
  --mount type=volume,source=weewx-data,target=/weewx/data \
  --mount type=volume,source=weewx-html,target=/weewx/public_html \
  ghcr.io/michael-slx/weewx-container:5.6
```

No command is passed, so the entrypoint starts weewxd with the configuration in
the data volume.

`--restart unless-stopped` makes Docker start the container again whenever
weewxd exits, including after a reboot of the host. It matters here because the
entrypoint starts weewxd with the option `--exit`: weewxd then stops on I/O and
database errors instead of trying forever, for example when the station cannot
be reached.

A station connected over a serial port needs that port inside the container.
The Vantage driver uses `/dev/ttyUSB0` by default. Add this to the
`docker run` command:

```bash
  --device /dev/ttyUSB0 \
```

### 6. Check that it runs

```bash
docker logs -f weewx
```

After the lines shown in step 3, the log reports every record that weewxd saves.
This happens at every archive interval, which is five minutes by default. Right
after the first record, weewxd generates the reports, so `index.html` and the
plots show up in the reports volume after five minutes at the latest:

```bash
docker exec weewx ls /weewx/public_html
```

If the container restarts again and again, the log shows the reason, for
example a station that cannot be reached, or an error in `weewx.conf`.

### 7. Run weectl and other commands in the container

Any command passed to the image runs instead of weewxd, after the entrypoint has
installed the dependencies (from the `/weewx/pylock.toml` lock file). The station was
created that way in step 2. The
same works for other `weectl` commands and for a shell:

```bash
docker run --rm -it \
  --mount type=volume,source=weewx-data,target=/weewx/data \
  ghcr.io/michael-slx/weewx-container:5.6 \
  sh
```

In this shell the virtual environment is active, so `weectl` is on the `PATH`.
Install an extension, for example, with
`weectl extension install <archive or URL> --config /weewx/data/weewx.conf --yes`,
and list the packages it needs in `requirements.txt`. `--config` is needed
because `weectl` looks for the configuration file somewhere else by default.

In a running container, `docker exec` bypasses the entrypoint, so the virtual
environment is not activated there. Call `weectl` by its full path:

```bash
docker exec weewx /weewx/venv/bin/weectl extension list --config /weewx/data/weewx.conf
```

### Docker Compose

The same container with Docker Compose:

```yaml
services:
  weewx:
    image: ghcr.io/michael-slx/weewx-container:5.6
    restart: unless-stopped
    volumes:
      - weewx-data:/weewx/data
      - weewx-html:/weewx/public_html

volumes:
  weewx-data:
  weewx-html:
```

Steps 2 to 4 become `docker compose run`, which creates the volumes, with the
command instead of the image:

```bash
docker compose run --rm weewx weectl station create /weewx/data --no-prompt \
  --driver weewx.drivers.vantage --html-root /weewx/public_html
docker compose run --rm weewx sh -c 'printf "\n[Logging]\n\n    [[root]]\n        handlers = console,\n" >> /weewx/data/weewx.conf'
docker compose up -d
docker compose logs -f weewx
```

### SELinux on Fedora and RHEL

On hosts with SELinux enforcing, such as Fedora and RHEL, the volumes must be
mounted with `:z` so that both containers (station creation and weewxd) can
read and write the same files. Add `z` to the mount options:

```bash
docker run --rm \
  --mount type=volume,source=weewx-data,target=/weewx/data,z \
  --mount type=volume,source=weewx-html,target=/weewx/public_html,z \
  ghcr.io/michael-slx/weewx-container:5.6
```

In Docker Compose, add `:z` to each volume:

```yaml
    volumes:
      - weewx-data:/weewx/data:z
      - weewx-html:/weewx/public_html:z
```

Use the lowercase `z` (the shared label), never `Z`, which assigns per-container
labels and prevents the other container from reading the volume.

### Setting the timezone

The image includes the `tzdata` package with the IANA timezone database, so the
container clock and the local time WeeWX uses for its reports follow the `TZ`
environment variable. Without `TZ`, the container clock is UTC, and so is the
local time that WeeWX uses.

To run WeeWX in a specific timezone, set the `TZ` environment variable, for
example `America/New_York`:

```bash
docker run -d \
  --name weewx \
  -e TZ=America/New_York \
  --restart unless-stopped \
  --mount type=volume,source=weewx-data,target=/weewx/data \
  --mount type=volume,source=weewx-html,target=/weewx/public_html \
  ghcr.io/michael-slx/weewx-container:5.6
```

Or in Docker Compose:

```yaml
    environment:
      - TZ=America/New_York
```

`TZ` accepts any timezone name from the IANA database, for example
`Europe/Vienna`, `UTC`, or `Etc/UTC`. WeeWX uses this timezone for its archive
interval and report timestamps.

## Building the image yourself

The scripts in `scripts/` run with [uv](https://docs.astral.sh/uv/), which
downloads the Python version they need. Docker has to be installed.

```bash
uv run scripts/build.py --image ghcr.io/michael-slx/weewx-container --version 5.6.0
uv run scripts/smoke_test.py --image ghcr.io/michael-slx/weewx-container --tag 5.6
```

`--version` takes a WeeWX release or a release line such as `5.6`. Without it,
the latest release on PyPI is built. `uv run scripts/build.py --list` shows the
releases, and `--dry-run` prints the `docker build` command without running it.
`scripts/push.py` and `scripts/manifest.py` publish an image to a registry; the
workflow uses them to publish the multi-architecture image. `--help` shows the
options of each script.

## Copyright and disclaimer

Copyright (c) 2026 Michael Schantl

This project is an independent community project. It is not affiliated with,
endorsed by or sponsored by the WeeWX project or its developers. WeeWX is
developed by its own open-source project,
[weewx/weewx](https://github.com/weewx/weewx). It is not part of this
repository; the image installs it from PyPI when it is built. All product names
mentioned here are the property of their respective owners.

## AI notice

AI-based tools were used in the development of this project. The following
large language models assisted in writing the code, the build and release
workflow, and this documentation:

- GLM (Z.ai)
- MiniMax M4 (MiniMax)

AI-generated content can contain mistakes. Report anything that looks wrong in
the [issue tracker](https://github.com/michael-slx/weewx-container/issues).
