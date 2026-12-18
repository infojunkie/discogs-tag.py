import copy
import json
import os
from pathlib import Path

try:
  import tomllib
except ModuleNotFoundError:
  import tomli as tomllib

import regex as re
from platformdirs import user_config_dir

APP_NAME = 'discogs-tag'
CONFIG_FILENAME = 'config.toml'

DEFAULTS = {
  'composer_tags': [r'(lyrics|written|composed|music)[- ]by'],
  'various_artists': 'Various Artists',
  'audio_extensions': ['flac', 'mp3'],
  'title_separator': ' / ',
  'non_title_separator': ', ',
  'subtrack_title_prefix': ': ',
  'rename_format': '%z - (%y) %b/%d-%n %t',
}

CONFIG_KEYS = [
  'composer_tags',
  'various_artists',
  'audio_extensions',
  'title_separator',
  'non_title_separator',
  'subtrack_title_prefix',
]

def config_path():
  override = os.environ.get('DISCOGS_TAG_CONFIG')
  if override:
    return Path(override).expanduser()
  return Path(user_config_dir(APP_NAME)) / CONFIG_FILENAME

def _error(path, message):
  raise Exception(f'{path}: {message}')

def _toml_value(value):
  if isinstance(value, str):
    return json.dumps(value, ensure_ascii=False)
  if isinstance(value, list):
    return '[' + ', '.join(_toml_value(item) for item in value) + ']'
  raise Exception(f'Unsupported config value type: {type(value).__name__}')

def format_config(config):
  lines = []
  for key in CONFIG_KEYS:
    lines.append(f'{key} = {_toml_value(config[key])}')
  lines.append('')
  lines.append('[rename]')
  lines.append(f'format = {_toml_value(config["rename_format"])}')
  return '\n'.join(lines) + '\n'

def render_config_template():
  d = DEFAULTS
  return f'''# discogs-tag configuration
# Omitted keys fall back to the built-in defaults.

# Regexes (case-insensitive full match) for extraartist roles that count as composer.
composer_tags = {_toml_value(d["composer_tags"])}

# Replacement for artists named "Various".
various_artists = {_toml_value(d["various_artists"])}

# File extensions (without leading dot) treated as audio files.
audio_extensions = {_toml_value(d["audio_extensions"])}

# Separates subtrack titles when subtracks are joined.
title_separator = {_toml_value(d["title_separator"])}

# Separates multiple artists, album artists, genres and composers.
non_title_separator = {_toml_value(d["non_title_separator"])}

# Inserted between a parent title and its joined subtrack titles.
subtrack_title_prefix = {_toml_value(d["subtrack_title_prefix"])}

[rename]
# Default format for `discogs-tag rename` when FORMAT is omitted.
format = {_toml_value(d["rename_format"])}
'''

def _validate_composer_tags(path, value):
  if not isinstance(value, list) or not all(isinstance(pattern, str) and pattern for pattern in value):
    _error(path, "'composer_tags' must be an array of non-empty regex strings")
  for pattern in value:
    try:
      re.compile(pattern)
    except Exception as e:
      _error(path, f"invalid regex in 'composer_tags': {pattern!r} ({e})")
  return list(value)

def _validate_audio_extensions(path, value):
  if not isinstance(value, list) or not value:
    _error(path, "'audio_extensions' must be a non-empty array of strings")
  extensions = []
  for ext in value:
    if not isinstance(ext, str):
      _error(path, "'audio_extensions' must be an array of strings")
    normalized = ext.strip().lower()
    if normalized.startswith('.'):
      normalized = normalized[1:]
    if not normalized or any(c.isspace() for c in normalized) or any(c in normalized for c in '*?[]/\\'):
      _error(path, f'invalid audio extension {ext!r}')
    if normalized not in extensions:
      extensions.append(normalized)
  return extensions

def load_config(path=None):
  if path is None:
    explicit = bool(os.environ.get('DISCOGS_TAG_CONFIG'))
    path = config_path()
  else:
    path = Path(path).expanduser()
    explicit = True
  if not path.exists():
    if explicit:
      raise Exception(f'Config file not found: {path}')
    return copy.deepcopy(DEFAULTS)
  try:
    with open(path, 'rb') as f:
      data = tomllib.load(f)
  except Exception as e:
    raise Exception(f'Failed to read config file {path}: {e}') from e

  unknown = sorted(set(data) - set(CONFIG_KEYS) - {'rename'})
  if unknown:
    _error(path, f"unknown key(s): {', '.join(unknown)}. Valid keys: {', '.join(sorted(CONFIG_KEYS + ['rename']))}")
  config = copy.deepcopy(DEFAULTS)
  if 'composer_tags' in data:
    config['composer_tags'] = _validate_composer_tags(path, data['composer_tags'])
  if 'various_artists' in data:
    value = data['various_artists']
    if not isinstance(value, str) or not value.strip():
      _error(path, "'various_artists' must be a non-empty string")
    config['various_artists'] = value
  if 'audio_extensions' in data:
    config['audio_extensions'] = _validate_audio_extensions(path, data['audio_extensions'])
  for key in ['title_separator', 'non_title_separator', 'subtrack_title_prefix']:
    if key in data:
      if not isinstance(data[key], str):
        _error(path, f"'{key}' must be a string")
      config[key] = data[key]
  if 'rename' in data:
    rename = data['rename']
    if not isinstance(rename, dict):
      _error(path, "'rename' must be a table")
    unknown = sorted(set(rename) - {'format'})
    if unknown:
      _error(path, f"unknown key(s) in [rename]: {', '.join(unknown)}. Valid keys: format")
    if 'format' in rename:
      value = rename['format']
      if not isinstance(value, str) or not value.strip():
        _error(path, "'rename.format' must be a non-empty string")
      config['rename_format'] = value
  return config
