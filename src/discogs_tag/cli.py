import fire
import mutagen
import urllib.error
import urllib.request
import json
import os
import glob
import sys
import regex as re
from urllib.parse import urlparse
from pprint import pprint
from functools import reduce
from contextlib import suppress
from pathvalidate import sanitize_filename
from discogs_tag import __NAME__, __VERSION__
from discogs_tag.config import (
  DEFAULTS as CONFIG_DEFAULTS,
  config_path as resolve_config_path,
  format_config,
  load_config,
  render_config_template,
)

SKIP_KEYS = [
  'artist',
  'composer',
  'title',
  'position',
  'date',
  'album',
  'genre',
  'albumartist'
]

SUBTRACKS_VALUES = ['split', 'joined']

SUBTRACK_DETECTION_VALUES = ['sub_tracks', 'dots']

def version():
  """ Return version information. """
  print(json.dumps({
    'name': __NAME__,
    'version': __VERSION__
  }, indent=4))

def release(release):
  """ Download the specified Discogs release as JSON.

  The RELEASE can be one of the following:
      - A full Discogs release URL, e.g. https://www.discogs.com/release/16215626-Pink-Floyd-Wish-You-Were-Here
      - The numeric portion of the above, e.g. 16215626
      - A local file URI pointing to a release JSON file

  """
  response = get_release(release)
  data = json.load(response)
  print(json.dumps(data, indent=4))

def config_path():
  """ Print the path of the config file in use. """
  print(resolve_config_path())

def config_show():
  """ Print the effective configuration (built-in defaults merged with the config file). """
  print(format_config(load_config()), end='')

def config_init(force=False):
  """ Create a config file containing the default settings.

  Fails if the file already exists, unless FORCE is True.
  """
  path = resolve_config_path()
  if path.exists() and not force:
    raise Exception(f'Config file already exists: {path}. Use --force to overwrite.')
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(render_config_template(), encoding='utf-8')
  print(f'Wrote {path}')

def tag(
  release,
  dir='./',
  dry=False,
  skip=None,
  only=None,
  subtracks='joined',
  subtrack_detection='sub_tracks'
):
  """ Tag the audio files with the given Discogs release.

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

  """
  options = parse_options(locals())
  options.update(load_config())
  response = get_release(release)
  data = json.load(response)
  files = list_files(dir, options['audio_extensions'])
  apply_metadata(data, files, options)

def copy(
  src,
  dir='./',
  dry=False,
  skip=None,
  only=None
):
  """ Copy the audio tags from source to destination folders.

  The SKIP and ONLY flags can take one or more of the following values, comma-separated:
      artist, composer, title, position, date, album, genre, albumartist

  """
  options = parse_options(locals())
  options.update(load_config())
  src_files = list_files(src, options['audio_extensions'])
  if not src_files:
    raise Exception(f'No source files found at {src}. Aborting.')

  audios = [mutagen.File(file, easy=True) for file in src_files]
  data = read_metadata(audios, options)
  dst_files = list_files(dir, options['audio_extensions'])
  if options['dry']:
    pprint(data, width=1000)
  else:
    apply_metadata(data, dst_files, options)

def rename(
  format=None,
  dir='./',
  dry=False,
):
  """ Rename the audio files based on the given format string.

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

  """
  options = parse_options(locals())
  options.update(load_config())
  if format is None:
    format = options['rename_format']
  src_root = os.path.realpath(dir)
  if not os.path.exists(src_root):
    raise Exception(f'Directory "{dir}" not found. Aborting.')
  files = list_files(src_root, options['audio_extensions'])
  if not files:
    raise Exception(f'Directory "{dir}" has no audio files. Aborting.')

  # Extract and create destination root from first audio file.
  audio = mutagen.File(files[0], easy=True)
  _, dst_root = rename_path(src_root, audio, format, options)

  # Iterate on all files and directories to move them to the destination.
  # - Audio files are renamed according to their format, including subfolder structure
  # - Other files are moved to the same subfolder in the destination tree
  # - Folders are recreated on the destination and removed from the source if empty
  for dirpath, dirnames, filenames in os.walk(src_root, topdown=False):
    for filename in filenames:
      src_filepath = os.path.join(dirpath, filename)
      _, ext = os.path.splitext(src_filepath)
      if ext[1:] in options['audio_extensions']:
        audio = mutagen.File(src_filepath, easy=True)
        dst_path, _ = rename_path(src_root, audio, format, options)
        rename_file(src_filepath, dst_path, audio, format, options)
      else:
        dst_filepath = os.path.join(dst_root, os.path.relpath(src_filepath, src_root))
        if options['dry']:
          print("%s => %s" % (src_filepath, dst_filepath))
        else:
          os.makedirs(os.path.dirname(dst_filepath), exist_ok=True)
          os.rename(src_filepath, dst_filepath)
    for dirname in dirnames:
      src_path = os.path.join(dirpath, dirname)
      if options['dry']:
        print("✗ %s" % (src_path))
      else:
        with suppress(OSError):
          os.rmdir(src_path)

  # Also delete source root.
  if options['dry']:
    print("✗ %s" % (src_root))
  else:
    with suppress(OSError):
      os.rmdir(src_root)

def get_release(release):
  """ Get release JSON from Discogs URL, file URI or Discogs release number. """
  headers = {
    'User-Agent': f'{__NAME__} {__VERSION__}'
  }
  api_key = os.environ.get('DISCOGS_API_KEY', '').strip()
  if api_key:
    headers['Authorization'] = f'Discogs token={api_key}'
  release = str(release)
  match = re.match(r"https://www\.discogs\.com/release/(\d+)", release)
  if match:
    release = f'https://api.discogs.com/releases/{match.group(1)}'
  elif release.isdigit():
    release = f'https://api.discogs.com/releases/{release}'
  try:
    request = urllib.request.Request(release, headers=headers)
    return urllib.request.urlopen(request)
  except urllib.error.HTTPError as e:
    if e.code == 401:
      if api_key:
        raise Exception(
          'Discogs API rejected DISCOGS_API_KEY (HTTP 401). '
          'Check that it is a valid personal access token from '
          'https://www.discogs.com/settings/developers.'
        ) from e
      raise Exception(
        'Discogs API requires authentication (HTTP 401). '
        'Set DISCOGS_API_KEY to a personal access token from '
        'https://www.discogs.com/settings/developers.'
      ) from e
    raise

def read_metadata(audios, options):
  """ Read metadata from audio files and return data structure that mimics Discogs release. """
  def safe_position(audio, n):
    try:
      tracknumber = audio.get('tracknumber', [str(n)])[0].split('/')
      discnumber = audio.get('discnumber')
      if discnumber:
        return discnumber[0].lstrip('0') + '-' + tracknumber[0].lstrip('0')
      else:
        return tracknumber[0].lstrip('0')
    except:
      return str(n)

  def safe_year(audio):
    try:
      return int(audio['date'][0].split('-')[0])
    except:
      return None

  tracklist = []
  for n, audio in enumerate(audios):
    tracklist.append({
      'type_': 'track',
      'position': safe_position(audio, n+1),
      'artists': [{ 'anv': artist } for artist in audio.get('artist', [])],
      'title': audio.get('title', [''])[0],
      'extraartists': [{
        'role': 'Composed By',
        'anv': composer
      } for composer in audio.get('composer', [])]
    })
  return {
    'artists': [{ 'anv': artist } for artist in audio.get('albumartist', [])],
    'title': audio.get('album', [''])[0],
    'year': safe_year(audio),
    'genres': audio.get('genre', []),
    'tracklist': sorted(tracklist, key=lambda track: int(track['position'].split('-')[0]))
  }

def apply_metadata(release, files, options):
  """ Apply Discogs release metadada to audio files. """
  def get_tracks(tracklist):
    """ Deduce the actual file tracks from the Discogs metadata.

    This can get tricky because many combinations of tracks + subtracks exist in the database.
    """
    def sub_track(track):
      """ Copy the track with its position cleared so it gets renumbered in the output. """
      return dict(track, position='')

    def flatten_tracks(tracks):
      """ Return the actual tracks, recursively expanding nested sub_tracks. """
      flattened = []
      for track in tracks:
        if track['type_'] == 'track':
          flattened.append(track)
        elif 'sub_tracks' in track:
          flattened.extend(flatten_tracks(track['sub_tracks']))
      return flattened

    def dot_position(track):
      """ Return the (number, subnumber) of a dot-numbered position such as 9.1, or None. """
      match = re.match(r"^(\d+)\.(\d+)", str(track.get('position', '')).strip())
      return (int(match.group(1)), int(match.group(2))) if match else None

    def get_dot_tracks(tracks):
      """ Group tracks based only on dot-numbered positions such as 9.1, 9.2, etc. """
      grouped = []
      i = 0
      while i < len(tracks):
        position = dot_position(tracks[i])
        if not position:
          grouped.append(tracks[i])
          i += 1
          continue
        num, sub = position
        group = []
        while i < len(tracks) and (next_position := dot_position(tracks[i])) and next_position[0] == num:
          group.append(tracks[i])
          i += 1
        if sub == 1 or not grouped:
          # Create a dummy track and add all subtracks to it.
          if options['join_subtracks']:
            trk = group[0].copy()
            trk['position'] = str(num)
            trk['title'] = ''
            trk['sub_tracks'] = [sub_track(t) for t in group]
            grouped.append(trk)
          else:
            grouped.extend(sub_track(t) for t in group)
        elif options['join_subtracks']:
          # These subtracks belong to the previous track if the numbering matches.
          grouped[-1].setdefault('sub_tracks', []).extend(sub_track(t) for t in group)
        else:
          grouped.extend(sub_track(t) for t in group)
      return grouped

    def get_structure_tracks(tracks):
      """ Deduce tracks from the Discogs sub_tracks structure. """
      def reduce_track(result, track_with_index):
        track = track_with_index[1]
        if track['type_'] == 'track':
          result.append(track)
        elif 'sub_tracks' in track:
          if options['join_subtracks']:
            result.append(track)
          else:
            result.extend(get_structure_tracks(track['sub_tracks']))
        return result
      return reduce(reduce_track, enumerate(tracks), [])

    if options['detect_dots']:
      return get_dot_tracks(flatten_tracks(tracklist))
    return get_structure_tracks(tracklist)

  tracks = get_tracks(release['tracklist'])
  if len(files) != len(tracks):
    if options['dry']:
      print(f'Expecting {len(tracks)} files but found {len(files)}. Ignoring.', file=sys.stderr)
    else:
      raise Exception(f'Expecting {len(tracks)} files but found {len(files)}. Aborting.')

  for n, track in enumerate(tracks):
    try:
      audio = mutagen.File(files[n], easy=True)
      audio = apply_metadata_track(release, track, audio, n+1, options)
      if options['dry']:
        pprint(audio, width=1000)
      else:
        audio.save()
    except Exception as e:
      if options['dry']:
        print(e, file=sys.stderr)
      else:
        raise e

  if not options['dry']:
    print(f'Processed {len(files)} audio files.')

def rename_component(audio, format, options):
  """ Rename a path component based on format string with tags from the audio metadata. """
  tags = {
    '%a': (lambda audio: audio.get('artist', [''])[0]),
    '%z': (lambda audio: audio.get('albumartist', [''])[0]),
    '%b': (lambda audio: audio.get('album', [''])[0]),
    '%p': (lambda audio: audio.get('composer', [''])[0]),
    '%d': (lambda audio: audio.get('discnumber', [''])[0]),
    '%g': (lambda audio: audio.get('genre', [''])[0]),
    '%n': (lambda audio: '%02d' % int(audio.get('tracknumber', [0])[0])),
    '%t': (lambda audio: audio.get('title', [''])[0]),
    '%y': (lambda audio: audio.get('date', [''])[0])
  }

  # First, remove from format string all empty tags and neighbouring characters.
  for tag, fn in tags.items():
    if tag in format:
      try:
        replace = fn(audio).strip()
        # If replacement is empty, also remove format chars until next tag.
        if not replace:
          format = re.sub(r"\p{Ps}?" + re.escape(tag) + r"[^%]*", '', format)
      except Exception as e:
        if options['dry']:
          print(e, file=sys.stderr)
        else:
          raise e

  # Now replace tags with metadata values.
  component = format
  for tag, fn in tags.items():
    if tag in format:
      try:
        replace = fn(audio).strip()
        component = component.replace(tag, replace)
      except Exception as e:
        pass

  return component

def rename_path(src_root, audio, format, options):
  """ Create directory path based on format string with tags from the audio metadata. """
  # Expand tags in each path component.
  paths = []
  for dir in format.split('/')[:-1]:
    paths.append(sanitize_filename(rename_component(audio, dir, options), replacement_text='-'))
  if not paths:
    return src_root, src_root

  # Create the new path.
  dst_path = os.path.join(os.path.dirname(os.path.realpath(src_root)), *paths)
  if not options['dry']:
    os.makedirs(dst_path, exist_ok=True)

  return dst_path, os.path.join(os.path.dirname(os.path.realpath(src_root)), paths[0])

def rename_file(src_file, dst_path, audio, format, options):
  """ Rename audio file based on format string with tags from the audio metadata. """
  # Get the last component of the format path.
  filename = format.split('/')[-1].strip()

  if len(filename) == 0:
    # No format specified: Keep the original filename
    filename = os.path.basename(src_file)
  else:
    # Replace tags in the filename with audio metadata.
    filename = rename_component(audio, filename, options)

    # Add back the original file extension.
    _, ext = os.path.splitext(src_file)
    filename += ext

    # Sanitize the filename.
    filename = sanitize_filename(filename, replacement_text='-')

  # Add the original path.
  dst_file = os.path.join(dst_path, filename)
  if options['dry']:
    print("%s => %s" % (src_file, dst_file))
  else:
    os.rename(src_file, dst_file)

  return dst_file

def list_files(dir, extensions=None):
  if extensions is None:
    extensions = CONFIG_DEFAULTS['audio_extensions']
  return sorted(reduce(lambda xs, ys: xs + ys, [
    glob.glob(os.path.join(glob.escape(dir), '**', f"*.{ext}"), recursive=True) for ext in extensions
  ], []))

def parse_options(options):
  for skip in SKIP_KEYS:
    options['skip_' + skip.lower()] = False
  for option in ['skip', 'only']:
    if option in options and options[option] is not None:
      if isinstance(options[option], str):
        options[option] = [options[option]]
      for key in options[option]:
        if key.lower() == 'subtracks':
          raise Exception(
            "'subtracks' is no longer a SKIP/ONLY value. "
            "Use --subtracks=joined or --subtracks=split instead."
          )
        if key.lower() not in SKIP_KEYS:
          raise Exception(
            f"'{key}' is not a valid {option.upper()} value. "
            f"Valid values: {', '.join(SKIP_KEYS)}."
          )
  if 'skip' in options and options['skip'] is not None:
    for skip in options['skip']:
      options['skip_' + skip.lower()] = True
  if 'only' in options and options['only'] is not None:
    for skip in SKIP_KEYS:
      options['skip_' + skip.lower()] = True
    for skip in options['only']:
      options['skip_' + skip.lower()] = False
  options.setdefault('subtracks', 'joined')
  options.setdefault('subtrack_detection', 'sub_tracks')
  if options['subtracks'] not in SUBTRACKS_VALUES:
    raise Exception(
      f"Invalid SUBTRACKS value '{options['subtracks']}'. "
      f"Valid values: {', '.join(SUBTRACKS_VALUES)}."
    )
  if options['subtrack_detection'] not in SUBTRACK_DETECTION_VALUES:
    raise Exception(
      f"Invalid SUBTRACK_DETECTION value '{options['subtrack_detection']}'. "
      f"Valid values: {', '.join(SUBTRACK_DETECTION_VALUES)}."
    )
  options['join_subtracks'] = options['subtracks'] == 'joined'
  options['detect_dots'] = options['subtrack_detection'] == 'dots'
  for key, value in CONFIG_DEFAULTS.items():
    if key not in options:
      options[key] = list(value) if isinstance(value, list) else value
  return options

def role_matches(role, patterns):
  """ Check whether a Discogs role matches any pattern, ignoring [qualifiers] and splitting combined roles. """
  candidates = [role.strip()]
  cleaned = re.sub(r'\[[^\]]*\]', '', role)
  for part in cleaned.split(','):
    part = part.strip()
    if part and part not in candidates:
      candidates.append(part)
  return any(
    re.fullmatch(pattern, candidate, re.IGNORECASE)
    for candidate in candidates
    for pattern in patterns
  )

def apply_metadata_track(release, track, audio, n, options):
  def artist_name(artist):
    name = ''
    if 'anv' in artist and artist['anv']:
      name = artist['anv']
    elif 'name' in artist and artist['name']:
      name = artist['name']
    if name:
      name = re.sub(r"^Various$", lambda _: options['various_artists'], name, flags=re.IGNORECASE)
      name = re.sub(r"\s+\(\d+\)$", '', name)
    return name

  if not options['skip_title']:
    title = track['title']
    # TODO! Merge other subtrack metadata.
    if options['join_subtracks'] and 'sub_tracks' in track:
      title += (options['subtrack_title_prefix'] if title else '') + options['title_separator'].join([subtrack['title'] for subtrack in track['sub_tracks'] if subtrack['type_'] == 'track'])
    if title:
      audio['title'] = title

  if not options['skip_artist']:
    artists = []
    if 'artists' in track:
      artists += [artist_name(artist) for artist in track['artists']]
    if not artists:
      artists += [artist_name(artist) for artist in release['artists']]
    if artists:
      audio['artist'] = options['non_title_separator'].join(artists)

  if not options['skip_albumartist']:
    artists = []
    if 'artists' in release:
      artists += [artist_name(artist) for artist in release['artists']]
    if artists:
      audio['albumartist'] = options['non_title_separator'].join(artists)

  if not options['skip_genre']:
    genres = []
    if 'genres' in release:
      genres += [genre for genre in release['genres']]
    if 'styles' in release:
      genres += [genre for genre in release['styles']]
    if genres:
      audio['genre'] = options['non_title_separator'].join(genres)

  if not options['skip_album']:
    if 'title' in release:
      audio['album'] = release['title']

  if not options['skip_composer']:
    extraartists = list(track.get('extraartists', []))
    if options['join_subtracks'] and 'sub_tracks' in track:
      for subtrack in track['sub_tracks']:
        if subtrack.get('type_') == 'track':
          extraartists += subtrack.get('extraartists', [])
    composers = []
    for composer in extraartists:
      if role_matches(composer['role'], options['composer_tags']):
        name = artist_name(composer)
        if name and name not in composers:
          composers.append(name)
    if composers:
      audio['composer'] = options['non_title_separator'].join(composers)

  if not options['skip_position']:
    positions = track['position'].split('-')
    audio['tracknumber'] = positions[-1] or str(n)
    if len(positions) > 1:
      audio['discnumber'] = positions[0]

  if not options['skip_date'] and 'year' in release:
    audio['date'] = str(release['year'])

  return audio

def cli():
  try:
    fire.Fire({
      'version': version,
      'tag': tag,
      'copy': copy,
      'rename': rename,
      'release': release,
      'config': {
        'path': config_path,
        'show': config_show,
        'init': config_init,
      },
    })
  except KeyboardInterrupt:
    print('Interrupted.', file=sys.stderr)
    sys.exit(130)
  except Exception as e:
    print(f'Error: {str(e) or type(e).__name__}', file=sys.stderr)
    sys.exit(1)
