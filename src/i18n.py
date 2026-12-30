"""UI localization and per-user preferences, adapted from USUM v1.1."""
import ctypes
from ctypes import wintypes
import json
import locale
import os
from pathlib import Path

LANGUAGES = {"ja": "日本語", "en": "English", "ko": "한국어",
             "zh-CN": "简体中文", "zh-TW": "繁體中文"}
_code = "ja"
_resources = {}

def language_code_from_tags(tags):
    for tag in tags:
        parts = str(tag).replace("_", "-").lower().split("-")
        if parts[0] in ("ja", "en", "ko"):
            return parts[0]
        if parts[0] == "zh":
            if any(p in ("hant", "tw", "hk", "mo") for p in parts[1:]):
                return "zh-TW"
            if any(p in ("hans", "cn", "sg") for p in parts[1:]):
                return "zh-CN"
    return "ja"

def windows_preferred_language():
    tags = []
    if os.name == "nt":
        try:
            fn = ctypes.WinDLL("kernel32", use_last_error=True).GetUserPreferredUILanguages
            fn.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.ULONG),
                           wintypes.LPWSTR, ctypes.POINTER(wintypes.ULONG)]
            fn.restype = wintypes.BOOL
            count, size = wintypes.ULONG(), wintypes.ULONG()
            if fn(8, ctypes.byref(count), None, ctypes.byref(size)):
                buf = ctypes.create_unicode_buffer(size.value)
                if fn(8, ctypes.byref(count), buf, ctypes.byref(size)):
                    tags = [x for x in buf[:] .split("\0") if x]
        except (AttributeError, OSError, TypeError, ValueError):
            pass
    else:
        try:
            tags = [locale.getlocale()[0] or os.environ.get("LANG", "")]
        except (TypeError, ValueError):
            pass
    return language_code_from_tags(tags)

def settings_path():
    base = os.environ.get("PSMD_SETTINGS_DIR") or os.path.join(
        os.environ.get("APPDATA") or str(Path.home() / "AppData/Roaming"),
        "PSMD-jukebox_Converter")
    return Path(base) / "settings.json"

def load_settings():
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}

def save_settings(data):
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)

def set_language(code):
    global _code, _resources
    _code = code if code in LANGUAGES else "ja"
    import sys
    base = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parents[1])
    try:
        _resources = json.loads((base / "locales" / (_code + ".json")).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        _resources = {}

def tr(key, **values):
    value = _resources.get(key, key)
    return value.format(**values) if values else value

def localize_message(message):
    """Translate known pipeline message prefixes while retaining file names and diagnostics."""
    import re
    if _code == "ja":
        return _resources.get(message, message)
    for detail in ("missing/incorrect 'CSTM' magic", "missing UTF-16 BOM (0xFEFF) at 0x04",
                   "missing/incorrect 'INFO' section", "missing DATA section", "no audio data"):
        if detail in message:
            return message.replace(detail, tr(detail))
    patterns = (
        (r"^並列変換: (\d+) worker\(s\)", lambda m: tr("並列変換") + ": " + m[1]),
        (r"^変換開始: ", lambda m: tr("変換開始") + ": "),
        (r"^完了: ", lambda m: tr("完了") + ": "),
        (r"^ループ適用: ", lambda m: tr("ループ適用") + ": "),
        (r"^目標時間 (\S+) 分: 追加(\d+)回を自動設定 \(推定 ([\d.]+) 秒\)",
         lambda m: tr("目標時間") + f": {m[1]} min, +{m[2]}, ~{m[3]} s"),
        (r"^115:エンディング 特別フェードアウト: ", lambda m: tr("115:エンディング 特別フェードアウト") + ": "),
        (r"^フェードアウト適用: ", lambda m: tr("フェードアウト適用") + ": "),
        (r"^スキップ\(既存ファイル保護\): ", lambda m: tr("スキップ(既存ファイル保護)") + ": "),
        (r"^スキップ\(変換中に既存ファイルを検出\): ", lambda m: tr("スキップ(変換中に既存ファイルを検出)") + ": "),
        (r"^出力名が重複するため中止: ", lambda m: tr("出力名が重複するため中止") + ": "),
        (r"^エラー \(Error\): ", lambda m: tr("エラー") + ": "),
        (r"^処理失敗 \(Failed\): ", lambda m: tr("処理失敗") + ": "),
        (r"^処理開始 \(Start\): ", lambda m: tr("処理開始") + ": "),
        (r"^出力対象外を除外: (\d+) 曲.*", lambda m: tr("出力対象外を除外") + ": " + m[1]),
        (r"^入力フォルダが見つかりません: ", lambda m: tr("入力フォルダが見つかりません") + ": "),
    )
    for pattern, replacement in patterns:
        if re.search(pattern, message):
            return re.sub(pattern, replacement, message, count=1)
    return _resources.get(message, message)
