"""Machine-specific settings: cache locations, model files, downloads, sources, and contact.

Precedence is environment variable, config file, then default. The file is
~/.config/bgm-director/config.json unless BGM_DIRECTOR_CONFIG points elsewhere.
It may use current English keys or the legacy keys below. BGM_LANG and the
optional lang file entry are read by i18n itself.
"""

import os, sys

from i18n import display, load, t, tprint as print


VERSION = "0.14.0"          # the same in the SKILL.md titles, .claude-plugin/plugin.json and CHANGELOG.md

# Legacy config-file and caller keys, accepted alongside the English keys.
_KEY_ALIASES = {
    "音频缓存": "audio_cache",
    "反应缓存": "reaction_cache",
    "模型目录": "model_dir",
    "允许下载": "allow_download",
    "反应过期天": "reaction_ttl_days",
    "来源": "sources",
    "联系方式": "contact",
}

# Legacy user input syntax and the old cache environment variable.
_LEGACY_AUDIO_CACHE_ENV = "配乐缓存"
_TRUE_VALUES = ("1", "true", "yes", "是", "真")
_SOURCE_SEPARATOR = "，"

_DEFAULTS = {
    "audio_cache": "~/.cache/bgm-director/audio",
    "reaction_cache": "~/.cache/bgm-director/reactions",
    "model_dir": "~/panns_data",
    "allow_download": False,
    "reaction_ttl_days": 180,
    "sources": ["wikipedia"],
    "contact": "",
}
_ENV_VARS = {
    "audio_cache": "BGM_CACHE_DIR",
    "reaction_cache": "BGM_REACTION_DIR",
    "model_dir": "BGM_PANNS_DIR",
    "allow_download": "BGM_ALLOW_DOWNLOAD",
    "reaction_ttl_days": "BGM_REACTION_TTL_DAYS",
    "sources": "BGM_SOURCES",
    "contact": "BGM_CONTACT",
}
ALL_SOURCES = ["wikipedia", "netease", "bilibili", "youtube", "melon", "niconico", "knowyourmeme"]
_warned_sources = []
CONFIG_PATH = os.path.expanduser(os.environ.get("BGM_DIRECTOR_CONFIG", "~/.config/bgm-director/config.json"))


def _read_config_file():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as config_file:
            data = load(config_file)
        return {_KEY_ALIASES.get(key, key): value for key, value in data.items()} if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except Exception as error:
        raise SystemExit(t("config.read_error", path=CONFIG_PATH, error_type=type(error).__name__, error=error))


def get_config(key):
    """Return one setting, expanding paths and normalizing booleans, TTL, and sources."""
    key = _KEY_ALIASES.get(key, key)
    if key not in _DEFAULTS:
        raise KeyError(key)
    value = os.environ.get(_ENV_VARS[key])
    if value is None and key == "audio_cache":
        value = os.environ.get(_LEGACY_AUDIO_CACHE_ENV)
    if value is None:
        value = _read_config_file().get(key, _DEFAULTS[key])
    if key == "allow_download":
        return value if isinstance(value, bool) else str(value).strip().lower() in _TRUE_VALUES
    if key == "reaction_ttl_days":
        return float(value)
    if key == "sources":
        sources = [str(item).strip().lower() for item in
                   (value if isinstance(value, (list, tuple)) else str(value).replace(_SOURCE_SEPARATOR, ",").split(","))
                   if str(item).strip()]
        unknown = [name for name in sources if name not in ALL_SOURCES]
        if unknown and not _warned_sources:              # a misspelt source would otherwise be ignored silently
            _warned_sources.append(1); print(t("config.unknown_source", names=", ".join(unknown), known=", ".join(ALL_SOURCES)), file=sys.stderr)
        return sources
    if key == "contact":
        return str(value).strip()
    return os.path.expanduser(str(value))


def is_source_enabled(source):
    """Whether the user enabled this source for programmatic reading."""
    return source in get_config("sources")


def _display_config_key(key):
    """Show a setting name using i18n, including the legacy sources spelling."""
    shown = display(key)
    if shown == key:
        import i18n
        if i18n.lang() == "zh":
            return next((old for old, current in _KEY_ALIASES.items() if current == key), shown)
    return shown


def ensure_configured_directory(key):
    """Create a configured directory; report failures without choosing another location."""
    directory = get_config(key)
    shown_key = _display_config_key(key)
    try:
        os.makedirs(directory, exist_ok=True)
    except Exception as error:
        raise SystemExit(t("config.create_error", key=shown_key, path=directory,
                           error_type=type(error).__name__, error=error, config_path=CONFIG_PATH))
    if not os.access(directory, os.W_OK):
        raise SystemExit(t("config.write_error", key=shown_key, path=directory, config_path=CONFIG_PATH))
    return directory


if __name__ == "__main__":
    import i18n

    print(t("config.file_label"), CONFIG_PATH,
          t("config.file_exists") if os.path.exists(CONFIG_PATH) else t("config.file_missing"))
    for key in _DEFAULTS:
        print(t("config.setting", key=_display_config_key(key), value=get_config(key)))
    print(t("config.language", language=i18n.lang()))
