discogs-tag
===========

An audio tagger based on Discogs metadata.

[![PyPI Version](https://img.shields.io/pypi/v/discogs-tag.svg)](https://pypi.org/project/discogs-tag/)

# Authentication
The Discogs API requires authentication. Create a personal access token at
https://www.discogs.com/settings/developers and set it in the `DISCOGS_API_KEY`
environment variable:

```shell
export DISCOGS_API_KEY=your-personal-access-token
```

# Configuration
discogs-tag reads an optional TOML config file from the platform-specific user
config directory:

| Platform | Path |
| --- | --- |
| Linux | `$XDG_CONFIG_HOME/discogs-tag/config.toml` (default `~/.config/discogs-tag/config.toml`) |
| macOS | `~/Library/Application Support/discogs-tag/config.toml` |
| Windows | `%APPDATA%\discogs-tag\config.toml` |

Set the `DISCOGS_TAG_CONFIG` environment variable to use a different path.
Use `discogs-tag config path` to print the effective path, `discogs-tag config
init` to create a starter file with the defaults, and `discogs-tag config show`
to print the effective configuration.
The built-in defaults are:

```toml
composer_tags = ["(lyrics|written|composed|music)[- ]by"]
various_artists = "Various Artists"
audio_extensions = ["flac", "mp3"]
title_separator = " / "
non_title_separator = ", "
subtrack_title_prefix = ": "

[rename]
format = "%z - (%y) %b/%d-%n %t"
```

- `composer_tags`: array of regular expressions; an extraartist role matching any of them (case-insensitive full match) is used as composer.
- `various_artists`: replacement for artists named `Various`.
- `audio_extensions`: file extensions (without leading dot) recognized as audio files.
- `title_separator`: separates subtrack titles when subtracks are joined.
- `non_title_separator`: separates multiple artists, album artists, genres and composers.
- `subtrack_title_prefix`: inserted between a parent title and its joined subtrack titles.
- `rename.format`: default format string for `rename` when FORMAT is omitted; an explicit FORMAT overrides it.

Separators may be empty strings. Unknown keys, wrong types, invalid regular
expressions and malformed TOML abort with an error naming the config file.

# Usage
```shell
NAME
    discogs-tag

SYNOPSIS
    discogs-tag COMMAND

COMMANDS
    COMMAND is one of the following:

     version
       Return version information.

     tag
       Tag the audio files with the given Discogs release.

     copy
       Copy the audio tags from source to destination folders.

     rename
       Rename the audio files based on the given format string.

     config
       Inspect or initialize the configuration file.
```
## tag
```shell
NAME
    discogs-tag tag - Tag the audio files with the given Discogs release.

SYNOPSIS
    discogs-tag tag RELEASE <flags>

DESCRIPTION
    The RELEASE can be one of the following:
        - A full Discogs release URL, e.g. https://www.discogs.com/release/16215626-Pink-Floyd-Wish-You-Were-Here
        - The numeric portion of the above, e.g. 16215626
        - A local file URI pointing to a release JSON file

    The SKIP and ONLY flags can take one or more of the following values, comma-separated:
        artist, composer, title, position, date, album, genre, albumartist

    The SUBTRACKS flag controls how subtracks are handled:
        joined (default): Subtrack titles and extra artist credits are merged into their parent track.
        split: Each subtrack is a separate track.

    The SUBTRACK_DETECTION flag controls how subtracks are detected:
        sub_tracks (default): Detect subtracks only from the Discogs sub_tracks structure.
        dots: Detect subtracks only from track numbers such as "9.1", "9.2", etc.

POSITIONAL ARGUMENTS
    RELEASE

FLAGS
    --dir=DIR
        Default: './'
    --dry=DRY
        Default: False
    -s, --skip=SKIP
        Type: Optional[]
        Default: None
    -o, --only=ONLY
        Type: Optional[]
        Default: None
    --subtracks=SUBTRACKS
        Default: 'joined'
    --subtrack-detection=SUBTRACK_DETECTION
        Default: 'sub_tracks'
```
## copy
```shell
NAME
    discogs-tag copy - Copy the audio tags from source to destination folders.

SYNOPSIS
    discogs-tag copy SRC <flags>

DESCRIPTION
    The SKIP and ONLY flags can take one or more of the following values, comma-separated:
        artist, composer, title, position, date, album, genre, albumartist

POSITIONAL ARGUMENTS
    SRC

FLAGS
    --dir=DIR
        Default: './'
    --dry=DRY
        Default: False
    -s, --skip=SKIP
        Type: Optional[]
        Default: None
    -o, --only=ONLY
        Type: Optional[]
        Default: None
```
## rename
```shell
NAME
    discogs-tag rename - Rename the audio files based on the given format string.

SYNOPSIS
    discogs-tag rename [FORMAT] <flags>

DESCRIPTION
    The FORMAT string specifies how to rename the audio files and/or directories according to the following tags:
        %a Artist
        %z Album artist
        %b Album title
        %p Composer
        %d Disc number
        %g Genre
        %n Track number
        %t Track title
        %y Year
        /  Directory separator: Specifies subdirectories to be created starting from the given directory.
           Non-audio files will be moved to their existing subdirectories within the destination root which is assumed to be unique.

    If FORMAT is omitted, the [rename] format value from the config file is used,
    defaulting to "%z - (%y) %b/%d-%n %t".

POSITIONAL ARGUMENTS
    FORMAT
        Optional.

FLAGS
    --dir=DIR
        Default: './'
    --dry=DRY
        Default: False
```

## config
```shell
NAME
    discogs-tag config - Inspect or initialize the configuration file.

SYNOPSIS
    discogs-tag config COMMAND

COMMANDS
    COMMAND is one of the following:

     path
       Print the path of the config file in use.

     show
       Print the effective configuration (built-in defaults merged with the config file).

     init
       Create a config file containing the default settings.
       Use `discogs-tag config init --force` to overwrite an existing file.
```

## release
```shell
NAME
    discogs-tag release - Download the specified Discogs release as JSON.

SYNOPSIS
    discogs-tag release RELEASE

DESCRIPTION
    The RELEASE can be one of the following:
        - A full Discogs release URL, e.g. https://www.discogs.com/release/16215626-Pink-Floyd-Wish-You-Were-Here
        - The numeric portion of the above, e.g. 16215626
        - A local file URI pointing to a release JSON file

POSITIONAL ARGUMENTS
    RELEASE
```
# Development
- Install [`poetry`](https://python-poetry.org/docs/#installation)
- `poetry install && poetry build && pip install .`
- `poetry run pytest tests/`
