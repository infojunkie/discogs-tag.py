from discogs_tag.cli import (
  list_files,
  read_metadata,
  apply_metadata_track,
  apply_metadata,
  parse_options,
  rename_component,
  rename_path,
  rename_file,
  rename,
  get_release,
  cli,
  config_path as config_path_command,
  config_show,
  config_init,
)
from discogs_tag.config import DEFAULTS, load_config, format_config, render_config_template
try:
  import tomllib
except ModuleNotFoundError:
  import tomli as tomllib
import pytest
import json
import shutil
import sys
import urllib.error

def test_list_files():
  files = list_files('tests/glob')
  assert files == [
    'tests/glob/01.mp3',
    'tests/glob/02.flac',
    'tests/glob/04.flac',
    'tests/glob/05.mp3',
    'tests/glob/sub1/01.flac',
    'tests/glob/sub2/01.mp3'
  ]

def test_read_metadata():
  release = read_metadata([{
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': ['2'],
    'title': ['Title'],
    'date': ['2024']
  }], {})
  assert release['title'] == 'Album'
  assert release['artists'] == [{ 'anv': 'Album Artist' }]
  assert release['tracklist'][0]['position'] == '1-2'
  assert release['tracklist'][0]['title'] == 'Title'

  release = read_metadata([{
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'genre': ['Genre'],
    'tracknumber': ['0002'],
    'title': ['Title'],
    'date': ['2024']
  }], {})
  assert release['tracklist'][0]['position'] == '2'

  release = read_metadata([{
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'genre': ['Genre'],
    'tracknumber': ['2/10'],
    'title': ['Title'],
    'date': ['2024']
  }], {})
  assert release['tracklist'][0]['position'] == '2'

def test_apply_metadata_track():
  audio = apply_metadata_track({
    'year': 2002,
  }, {
    'title': 'Title',
    'artists': [{
      'anv': 'Artist 1'
    }, {
      'name': 'Artist 2'
    }, {
      'anv': '',
      'name': 'Artist 3 (56)'
    }],
    'position': '1-02',
    'extraartists': [{
      'role': 'Guitar',
      'name': 'Guitarist'
    }, {
      'role': 'Written-By',
      'name': 'Composer 1'
    }, {
      'role': 'Composed By',
      'name': 'Composer 2'
    }]
  }, { 'title': 'Some other title' }, 9999, parse_options({ 'skip': None }))
  assert audio['title'] == 'Title'
  assert audio['artist'] == 'Artist 1, Artist 2, Artist 3'
  assert audio['discnumber'] == '1'
  assert audio['tracknumber'] == '02'
  assert audio['composer'] == 'Composer 1, Composer 2'
  assert audio['date'] == '2002'

  audio = apply_metadata_track({
    'year': 2002,
    'artists': [{
      'anv': 'Artist 1'
    }, {
      'name': 'Various'
    }, {
      'anv': '',
      'name': 'Artist 3 (56)'
    }],
  }, {
    'title': 'Title',
    'position': '1-02',
    'extraartists': [{
      'role': 'Guitar',
      'name': 'Guitarist'
    }, {
      'role': 'Written By',
      'name': 'Composer 1'
    }, {
      'role': 'Composed By',
      'name': 'Composer 2'
    }]
  }, { 'title': 'Some other title' }, 9999, parse_options({ 'skip': None }))
  assert audio['title'] == 'Title'
  assert audio['artist'] == 'Artist 1, Various Artists, Artist 3'
  assert audio['discnumber'] == '1'
  assert audio['tracknumber'] == '02'
  assert audio['composer'] == 'Composer 1, Composer 2'
  assert audio['date'] == '2002'

def test_skip_only_options():
  audio = apply_metadata_track({
    'year': 2002,
    'artists': [{
      'anv': 'Artist 1'
    }, {
      'name': 'Artist 2'
    }, {
      'anv': '',
      'name': 'Artist 3 (56)'
    }],
  }, {
    'title': 'Title',
    'position': '',
    'sub_tracks': [{
      'type_': 'track',
      "title": "Sub track 1",
    }, {
      'type_': 'track',
      'title': 'Sub track 2',
    }, {
      'type_': 'data',
      'title': "Not a track",
    }],
    'extraartists': [{
      'role': 'Guitar',
      'name': 'Guitarist'
    }, {
      'role': 'Written-By',
      'name': 'Composer 1'
    }, {
      'role': 'Composed By',
      'name': 'Composer 2'
    }]
  }, { 'title': 'Some other title' }, 2, parse_options({ 'skip': ['title'] }))
  assert audio['title'] == 'Some other title'
  assert audio['tracknumber'] == '2'

  audio = apply_metadata_track({
    'year': 2002,
    'artists': [{
      'anv': 'Artist 1'
    }, {
      'name': 'Artist 2'
    }, {
      'anv': '',
      'name': 'Artist 3 (56)'
    }],
  }, {
    'title': 'Title',
    'position': '',
    'sub_tracks': [{
      'type_': 'track',
      "title": "Sub track 1",
    }, {
      'type_': 'track',
      'title': 'Sub track 2',
    }, {
      'type_': 'data',
      'title': "Not a track",
    }],
    'extraartists': [{
      'role': 'Guitar',
      'name': 'Guitarist'
    }, {
      'role': 'Written-By',
      'name': 'Composer 1'
    }, {
      'role': 'Composed By',
      'name': 'Composer 2'
    }]
  }, { 'title': 'Some other title' }, 2, parse_options({ 'only': ['title'], 'subtracks': 'joined' }))
  assert audio['title'] == 'Title: Sub track 1 / Sub track 2'
  assert 'tracknumber' not in audio

def test_subtracks(mocker, capsys):
  audio = apply_metadata_track({
    'year': 2002,
    'artists': [{
      'anv': 'Artist 1'
    }, {
      'name': 'Artist 2'
    }, {
      'anv': '',
      'name': 'Artist 3 (56)'
    }],
  }, {
    'title': 'Title',
    'position': '',
    'sub_tracks': [{
      'type_': 'track',
      "title": "Sub track 1",
    }, {
      'type_': 'track',
      'title': 'Sub track 2',
    }, {
      'type_': 'data',
      'title': "Not a track",
    }],
    'extraartists': [{
      'role': 'Guitar',
      'name': 'Guitarist'
    }, {
      'role': 'Written-By',
      'name': 'Composer 1'
    }, {
      'role': 'Composed By',
      'name': 'Composer 2'
    }]
  }, { 'title': 'Some other title' }, 2, parse_options({ 'subtracks': 'joined' }))
  assert audio['title'] == 'Title: Sub track 1 / Sub track 2'
  assert audio['tracknumber'] == '2'

  mutagen_file_mock = mocker.patch('mutagen.File')
  mutagen_file_mock.return_value = {}
  with open('tests/17717578.json') as release:
    data = json.load(release)
    apply_metadata(data, range(12), parse_options({ 'dry': True, 'subtrack_detection': 'dots', 'subtracks': 'joined' }))
    captured = capsys.readouterr()
    assert "'title': 'De Repente, Califórnia / Adivinha O Quê? / Um Certo Alguém / O Último Romântico / Como Uma Onda (Zen Surfismo)', 'tracknumber': '9'" in captured.out
    apply_metadata(data, range(16), parse_options({ 'dry': True, 'subtrack_detection': 'dots', 'subtracks': 'split' }))
    captured = capsys.readouterr()
    assert "'title': 'Adivinha O Quê?', 'tracknumber': '10'" in captured.out

  with open('tests/32990205.json') as release:
    data = json.load(release)
    apply_metadata(data, range(12), parse_options({ 'dry': True, 'subtrack_detection': 'dots', 'subtracks': 'joined' }))
    captured = capsys.readouterr()
    assert "'title': 'Pisa Na Fulô / Extra / O Cheiro Da Carolina', 'tracknumber': '5'" in captured.out

  with open('tests/21343819.json') as release:
    data = json.load(release)
    apply_metadata(data, range(17), parse_options({ 'dry': True, 'skip': None, 'subtracks': 'split' }))
    captured = capsys.readouterr()
    assert "Expecting 18 files but found 17. Ignoring." in captured.err

    # Structure detection joins each index group into a single track.
    apply_metadata(data, range(5), parse_options({ 'dry': True, 'subtracks': 'joined' }))
    captured = capsys.readouterr()
    assert "Expecting" not in captured.err

    # Dot detection ignores the sub_tracks structure, so hyphen-numbered subtracks are not joined.
    apply_metadata(data, range(18), parse_options({ 'dry': True, 'subtrack_detection': 'dots', 'subtracks': 'joined' }))
    captured = capsys.readouterr()
    assert "Expecting" not in captured.err
    assert "Premier Mîzân: Basît = First Mîzân: Basît" not in captured.out
    assert "Bughya, Taba' Hijâz Al-msharqî, Tûshiya 1& 2 / Tûshiya Chanté = Sung Tûshiya" not in captured.out

  with open('tests/8582788.json') as release:
    data = json.load(release)
    with pytest.raises(Exception) as error:
      apply_metadata(data, [], parse_options({ 'dry': False, 'subtracks': 'joined' }))
    assert "Expecting 14 files" in str(error.value)

    with pytest.raises(Exception) as error:
      apply_metadata(data, [], parse_options({ 'dry': False, 'subtrack_detection': 'dots', 'subtracks': 'joined' }))
    assert "Expecting 14 files" in str(error.value)

def test_subtrack_options():
  options = parse_options({})
  assert options['subtracks'] == 'joined'
  assert options['subtrack_detection'] == 'sub_tracks'
  assert options['join_subtracks']
  assert not options['detect_dots']

  options = parse_options({ 'subtracks': 'joined', 'subtrack_detection': 'dots' })
  assert options['join_subtracks']
  assert options['detect_dots']

  with pytest.raises(Exception, match='--subtracks'):
    parse_options({ 'skip': ['subtracks'] })
  with pytest.raises(Exception, match='--subtracks'):
    parse_options({ 'only': ['subtracks'] })
  with pytest.raises(Exception, match='not a valid SKIP'):
    parse_options({ 'skip': ['bogus'] })
  with pytest.raises(Exception, match='Invalid SUBTRACKS'):
    parse_options({ 'subtracks': 'both' })
  with pytest.raises(Exception, match='Invalid SUBTRACK_DETECTION'):
    parse_options({ 'subtrack_detection': 'hyphens' })

def test_cli_hides_traceback(mocker, capsys):
  mocker.patch('fire.Fire', side_effect=Exception('boom'))
  with pytest.raises(SystemExit) as error:
    cli()
  assert error.value.code == 1
  captured = capsys.readouterr()
  assert 'Error: boom' in captured.err
  assert 'Traceback' not in captured.err
  assert 'Traceback' not in captured.out

def test_cli_preserves_system_exit(mocker):
  mocker.patch('fire.Fire', side_effect=SystemExit(0))
  with pytest.raises(SystemExit) as error:
    cli()
  assert error.value.code == 0

def test_rename_component():
  assert rename_component({
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title'],
    'date': ['2024']
  }, '%d-%n %t', parse_options({ 'dry': True })) == '1-02 Title'

  assert rename_component({
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title'],
    'date': ['2024']
  }, '%d-%n %t', parse_options({ 'dry': True })) == '02 Title'

  with pytest.raises(IndexError) as error:
    rename_component({
      'artist': ['Artist'],
      'albumartist': ['Album Artist'],
      'album': ['Album'],
      'composer': ['Composer'],
      'discnumber': [],
      'genre': ['Genre'],
      'tracknumber': [2],
      'title': ['Title'],
      'date': ['2024']
    }, '%d-%n %t', parse_options({ 'dry': False }))
  assert "list index out of range" in str(error.value)

def test_rename_path():
  assert rename_path('/src/path/from', {
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title'],
    'date': ['2024']
  }, '%z - (%y) %b/%d-%n %t', parse_options({ 'dry': True })) == ('/src/path/Album Artist - (2024) Album', '/src/path/Album Artist - (2024) Album')

  assert rename_path('/src/path/from', {
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album1 / Album2'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title'],
    'date': ['2024']
  }, '%z - (%y) %b/%d-%n %t', parse_options({ 'dry': True })) == ('/src/path/Album Artist - (2024) Album1 - Album2', '/src/path/Album Artist - (2024) Album1 - Album2')

  assert rename_path('/src/path/from', {
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album1 / Album2'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title']
  }, '%z - (%y) %b/%d-%n %t', parse_options({ 'dry': True })) == ('/src/path/Album Artist - Album1 - Album2', '/src/path/Album Artist - Album1 - Album2')

  assert rename_path('/src/path/from', {
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title'],
    'date': ['2024']
  }, '%d-%n %t', parse_options({ 'dry': True })) == ('/src/path/from', '/src/path/from')

  assert rename_path('/src/path/from', {
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title'],
    'date': ['2024']
  }, '%z/(%y) %b/%d-%n %t', parse_options({ 'dry': True })) == ('/src/path/Album Artist/(2024) Album', '/src/path/Album Artist')

def test_rename_file():
  assert rename_file('/src/path/from/test.flac', '/dest/path/to', {
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title'],
    'date': ['2024']
  }, '%z - (%y) %b/%d-%n %t', parse_options({ 'dry': True })) == '/dest/path/to/1-02 Title.flac'

  assert rename_file('/src/path/from/test.flac', '/dest/path/to', {
    'artist': ['Artist1 / Artist2'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title1 / Title2'],
    'date': ['2024']
  }, '%z - (%y) %b/%d-%n %a - %t', parse_options({ 'dry': True })) == '/dest/path/to/1-02 Artist1 - Artist2 - Title1 - Title2.flac'

  assert rename_file('/src/path/from/test.flac', '/dest/path/to', {
    'artist': ['Artist'],
    'albumartist': ['Album Artist'],
    'album': ['Album'],
    'composer': ['Composer'],
    'discnumber': ['1'],
    'genre': ['Genre'],
    'tracknumber': [2],
    'title': ['Title'],
    'date': ['2024']
  }, '%z - (%y) %b/', parse_options({ 'dry': True })) == '/dest/path/to/test.flac'

def test_get_release_file():
  assert json.load(get_release('file:tests/16215626.json'))['id'] == 16215626

def test_get_release(mocker, monkeypatch):
  monkeypatch.setenv('DISCOGS_API_KEY', 'test-token')
  urlopen = mocker.patch('urllib.request.urlopen')
  get_release('https://www.discogs.com/release/16215626-Pink-Floyd-Wish-You-Were-Here')
  request = urlopen.call_args.args[0]
  assert request.full_url == 'https://api.discogs.com/releases/16215626'
  assert request.headers.get('Authorization') == 'Discogs token=test-token'

  get_release(16215626)
  assert urlopen.call_args.args[0].full_url == 'https://api.discogs.com/releases/16215626'

  get_release('https://api.discogs.com/releases/16215626')
  assert urlopen.call_args.args[0].full_url == 'https://api.discogs.com/releases/16215626'

def test_get_release_without_api_key(mocker, monkeypatch):
  monkeypatch.delenv('DISCOGS_API_KEY', raising=False)
  urlopen = mocker.patch('urllib.request.urlopen')
  get_release('https://api.discogs.com/releases/16215626')
  assert urlopen.call_args.args[0].headers.get('Authorization') is None

def test_get_release_authentication_error(mocker, monkeypatch):
  monkeypatch.delenv('DISCOGS_API_KEY', raising=False)
  mocker.patch('urllib.request.urlopen', side_effect=urllib.error.HTTPError('url', 401, 'Unauthorized', {}, None))
  with pytest.raises(Exception, match='requires authentication.*DISCOGS_API_KEY'):
    get_release('16215626')

def test_get_release_rejected_api_key(mocker, monkeypatch):
  monkeypatch.setenv('DISCOGS_API_KEY', 'bad-token')
  mocker.patch('urllib.request.urlopen', side_effect=urllib.error.HTTPError('url', 401, 'Unauthorized', {}, None))
  with pytest.raises(Exception, match='rejected DISCOGS_API_KEY'):
    get_release('16215626')

def test_get_release_not_found(mocker):
  mocker.patch('urllib.request.urlopen', side_effect=urllib.error.HTTPError('url', 404, 'Not Found', {}, None))
  with pytest.raises(urllib.error.HTTPError) as error:
    get_release('999999999')
  assert error.value.code == 404

def test_config_defaults(tmp_path):
  config_file = tmp_path / 'config.toml'
  config_file.write_text('')
  assert load_config(config_file) == DEFAULTS

def test_config_custom_values(tmp_path):
  config_file = tmp_path / 'config.toml'
  config_file.write_text('''
composer_tags = ["written by", "producer"]
various_artists = "VA"
audio_extensions = [".FLAC", " mp3 ", "flac"]
title_separator = ""
non_title_separator = ""
subtrack_title_prefix = " / "
[rename]
format = "%a - %t"
''')
  config = load_config(config_file)
  assert config['composer_tags'] == ['written by', 'producer']
  assert config['various_artists'] == 'VA'
  assert config['audio_extensions'] == ['flac', 'mp3']
  assert config['title_separator'] == ''
  assert config['non_title_separator'] == ''
  assert config['subtrack_title_prefix'] == ' / '
  assert config['rename_format'] == '%a - %t'

def test_config_env_override(tmp_path, monkeypatch):
  config_file = tmp_path / 'custom.toml'
  config_file.write_text('various_artists = "VA"\n')
  monkeypatch.setenv('DISCOGS_TAG_CONFIG', str(config_file))
  assert load_config()['various_artists'] == 'VA'

def test_config_missing_env_file(tmp_path, monkeypatch):
  monkeypatch.setenv('DISCOGS_TAG_CONFIG', str(tmp_path / 'missing.toml'))
  with pytest.raises(Exception, match='Config file not found'):
    load_config()

def test_config_validation(tmp_path):
  config_file = tmp_path / 'config.toml'

  def load(text):
    config_file.write_text(text)
    return load_config(config_file)

  with pytest.raises(Exception, match='unknown key'):
    load('bogus = 1\n')
  with pytest.raises(Exception, match='unknown key'):
    load('[rename]\nbogus = "%t"\n')
  with pytest.raises(Exception, match='array of non-empty regex strings'):
    load('composer_tags = "written by"\n')
  with pytest.raises(Exception, match='invalid regex'):
    load('composer_tags = ["("]\n')
  with pytest.raises(Exception, match='non-empty array'):
    load('audio_extensions = []\n')
  with pytest.raises(Exception, match='invalid audio extension'):
    load('audio_extensions = ["*"]\n')
  with pytest.raises(Exception, match="'title_separator' must be a string"):
    load('title_separator = 1\n')
  with pytest.raises(Exception, match="'rename' must be a table"):
    load('rename = "x"\n')
  with pytest.raises(Exception, match='non-empty string'):
    load('[rename]\nformat = ""\n')
  with pytest.raises(Exception, match='Failed to read config file'):
    load('not = [valid\n')

def test_config_affects_metadata(tmp_path):
  config_file = tmp_path / 'config.toml'
  config_file.write_text('''
composer_tags = ["producer", "lyricist"]
various_artists = "VA"
title_separator = " | "
non_title_separator = "; "
subtrack_title_prefix = " :: "
''')
  options = parse_options({ 'dry': True, 'subtracks': 'joined' })
  options.update(load_config(config_file))
  audio = apply_metadata_track({
    'year': 2002,
    'artists': [{ 'name': 'Various' }, { 'name': 'Artist 2' }],
  }, {
    'title': 'Title',
    'position': '',
    'sub_tracks': [
      { 'type_': 'track', 'title': 'Sub 1' },
      { 'type_': 'track', 'title': 'Sub 2' },
    ],
    'extraartists': [
      { 'role': 'Producer', 'name': 'Producer 1' },
      { 'role': 'Lyricist', 'name': 'Lyricist 1' },
      { 'role': 'Written By', 'name': 'Not Matched' },
    ]
  }, { 'title': 'Old' }, 1, options)
  assert audio['title'] == 'Title :: Sub 1 | Sub 2'
  assert audio['artist'] == 'VA; Artist 2'
  assert audio['albumartist'] == 'VA; Artist 2'
  assert audio['composer'] == 'Producer 1; Lyricist 1'

def test_list_files_extensions():
  assert list_files('tests/glob', ['mp3']) == [
    'tests/glob/01.mp3',
    'tests/glob/05.mp3',
    'tests/glob/sub2/01.mp3'
  ]

def test_rename_format_from_config(tmp_path, monkeypatch, capsys, mocker):
  mocker.patch('mutagen.File', return_value={})
  shutil.copy('tests/glob/01.mp3', tmp_path / '01.mp3')
  config_file = tmp_path / 'config.toml'
  config_file.write_text('[rename]\nformat = "renamed"\n')
  monkeypatch.setenv('DISCOGS_TAG_CONFIG', str(config_file))

  rename(dir=str(tmp_path), dry=True)
  captured = capsys.readouterr()
  assert 'renamed.mp3' in captured.out

  rename(format='cli-format', dir=str(tmp_path), dry=True)
  captured = capsys.readouterr()
  assert 'cli-format.mp3' in captured.out

def test_config_format_and_template(tmp_path):
  config_file = tmp_path / 'config.toml'
  config_file.write_text(render_config_template())
  assert load_config(config_file) == DEFAULTS
  formatted = format_config(load_config(config_file))
  assert tomllib.loads(formatted)['rename']['format'] == DEFAULTS['rename_format']
  roundtrip_file = tmp_path / 'roundtrip.toml'
  roundtrip_file.write_text(formatted)
  assert load_config(roundtrip_file) == DEFAULTS

def test_config_command_path(tmp_path, monkeypatch, capsys):
  target = tmp_path / 'nested' / 'my.toml'
  monkeypatch.setenv('DISCOGS_TAG_CONFIG', str(target))
  config_path_command()
  assert capsys.readouterr().out.strip() == str(target)

def test_config_command_show(tmp_path, monkeypatch, capsys):
  target = tmp_path / 'config.toml'
  target.write_text('various_artists = "VA"\n[rename]\nformat = "%a"\n')
  monkeypatch.setenv('DISCOGS_TAG_CONFIG', str(target))
  config_show()
  out = capsys.readouterr().out
  parsed = tomllib.loads(out)
  assert parsed['various_artists'] == 'VA'
  assert parsed['rename']['format'] == '%a'
  assert parsed['audio_extensions'] == ['flac', 'mp3']
  assert 'composer_tags' in parsed

def test_config_command_init(tmp_path, monkeypatch, capsys):
  target = tmp_path / 'deep' / 'config.toml'
  monkeypatch.setenv('DISCOGS_TAG_CONFIG', str(target))
  config_init()
  assert target.exists()
  assert load_config(target) == DEFAULTS
  assert str(target) in capsys.readouterr().out
  with pytest.raises(Exception, match='already exists'):
    config_init()
  config_init(force=True)
  assert load_config(target) == DEFAULTS

def test_composer_roles_normalized_and_split():
  audio = apply_metadata_track({
    'year': 2000,
    'artists': [],
  }, {
    'title': 'Title',
    'position': '1',
    'extraartists': [
      { 'role': 'Lyrics By [Samba de Uma Nota Só]', 'name': 'Newton Mendonça' },
      { 'role': 'Music By, Lyrics By', 'name': 'Antonio Carlos Jobim' },
      { 'role': 'Music By', 'name': 'Tom' },
      { 'role': 'Lyrics By [Reprise]', 'name': 'Tom' },
      { 'role': 'Written-By [Vocals]', 'name': 'Writer' },
      { 'role': 'Unwritten By', 'name': 'Not Matched' },
      { 'role': 'Guitar', 'name': 'Guitarist' },
    ]
  }, {}, 1, parse_options({ 'dry': True, 'only': ['composer'] }))
  assert audio['composer'] == 'Newton Mendonça, Antonio Carlos Jobim, Tom, Writer'

  audio = apply_metadata_track({
    'year': 2000,
    'artists': [],
  }, {
    'title': 'Title',
    'position': '1',
    'extraartists': [
      { 'role': 'Written-By [Vocals]', 'name': 'Writer' },
      { 'role': 'Lyrics By [Wave]', 'name': 'Lyricist' },
    ]
  }, {}, 1, parse_options({ 'dry': True, 'only': ['composer'], 'composer_tags': [r'Written-By \[Vocals\]'] }))
  assert audio['composer'] == 'Writer'

def test_joined_subtrack_extraartists():
  release = { 'year': 2000, 'artists': [{ 'name': 'Artist' }] }
  track = {
    'title': 'Pot-Pourri',
    'position': '',
    'extraartists': [{ 'role': 'Producer', 'name': 'Producer' }],
    'sub_tracks': [
      {
        'type_': 'track', 'position': '8.1', 'title': 'Berimbau',
        'extraartists': [
          { 'role': 'Written-By', 'name': 'Baden Powell' },
          { 'role': 'Written-By', 'name': 'Vinicius De Moraes' },
        ],
      },
      {
        'type_': 'track', 'position': '8.2', 'title': 'Consolação',
        'extraartists': [
          { 'role': 'Written-By', 'name': 'Vinicius De Moraes' },
          { 'role': 'Written-By', 'name': 'Baden Powell' },
        ],
      },
      {
        'type_': 'data', 'title': 'Not a track',
        'extraartists': [{ 'role': 'Written-By', 'name': 'Ignored' }],
      },
    ],
  }
  audio = apply_metadata_track(release, track, {}, 8, parse_options({ 'dry': True, 'only': ['composer'], 'subtracks': 'joined' }))
  assert audio['composer'] == 'Baden Powell, Vinicius De Moraes'
  audio = apply_metadata_track(release, track, {}, 8, parse_options({ 'dry': True, 'only': ['composer'], 'subtracks': 'split' }))
  assert 'composer' not in audio
