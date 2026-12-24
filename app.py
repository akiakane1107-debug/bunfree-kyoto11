import os
from datetime import date
import pandas as pd
import requests
from nicegui import ui

# ① 全国イベント設定
EVENTS = {
    "kyoto11": {
        "name": "文学フリマ京都11",
        "date_str": "2027/1/17(日) 12:00〜17:00",
        "date_obj": date(2027, 1, 17),
        "venue": "京都市勧業館みやこめっせ 1F・3F",
        "status": "open",
        "raw_file": "kyoto_raw.txt",
    },
    "hiroshima9": {
        "name": "文学フリマ広島9",
        "date_str": "2027/3/14(日)",
        "date_obj": date(2027, 3, 14),
        "venue": "広島会場（配置図公開待ち）",
        "status": "upcoming",
    },
    "kagawa4": {
        "name": "文学フリマ香川4",
        "date_str": "2027/4/11(日)",
        "date_obj": date(2027, 4, 11),
        "venue": "香川会場（配置図公開待ち）",
        "status": "upcoming",
    },
    "tokyo44": {
        "name": "文学フリマ東京44",
        "date_str": "2027/5/23(日)",
        "date_obj": date(2027, 5, 23),
        "venue": "東京会場（配置図公開待ち）",
        "status": "upcoming",
    },
    "iwate12": {
        "name": "文学フリマ岩手12",
        "date_str": "2027/6/13(日)",
        "date_obj": date(2027, 6, 13),
        "venue": "岩手会場（配置図公開待ち）",
        "status": "upcoming",
    },
    "sapporo12": {
        "name": "文学フリマ札幌12",
        "date_str": "2027/6/27(日)",
        "date_obj": date(2027, 6, 27),
        "venue": "札幌会場（配置図公開待ち）",
        "status": "upcoming",
    },
    "u25tokyo1": {
        "name": "文学フリマU25東京1",
        "date_str": "2027/8/22(日)",
        "date_obj": date(2027, 8, 22),
        "venue": "東京会場（配置図公開待ち）",
        "status": "upcoming",
    },
    "osaka15": {
        "name": "文学フリマ大阪15",
        "date_str": "2027/9/12(日)",
        "date_obj": date(2027, 9, 12),
        "venue": "大阪会場（配置図公開待ち）",
        "status": "upcoming",
    },
    "fukuoka13": {
        "name": "文学フリマ福岡13",
        "date_str": "2027/10/10(日)",
        "date_obj": date(2027, 10, 10),
        "venue": "福岡会場（配置図公開待ち）",
        "status": "upcoming",
    },
    "tokyo45": {
        "name": "文学フリマ東京45",
        "date_str": "2027/11/21(日)",
        "date_obj": date(2027, 11, 21),
        "venue": "東京会場（配置図公開待ち）",
        "status": "upcoming",
    },
}

current_event = {"key": "kyoto11"}
theme_state = {"mode": "dark"}  # "dark" or "ud"
pinned_by_event = {k: set() for k in EVENTS}
search_cache = {}

BLOCKS_1F = list("ABCDEFGHIJKL")
BLOCKS_3F = list("あいうえおかきくけこさしす")

# テーマ別カラーパレット（ダーク：ネオン / UD：カラーユニバーサルデザイン推奨色）
THEME_PALETTES = {
    "dark": {
        "genres": {
            "小説":             "#00f5d4",
            "評論・研究":       "#ff2a85",
            "ノンフィクション": "#fee440",
            "詩歌":             "#9b5de5",
            "その他":           "#6c7a89",
        },
        "extra": ["#38bdf8", "#fb7185", "#4ade80", "#f97316", "#c084fc", "#2dd4bf"],
        "map": {
            "canvas_bg":     "#0b0e14",
            "hall_fill":     "#131824",
            "hall_line":     "#00f5d4",
            "center_line":   "#1e293b",
            "aisle_text":    "rgba(0, 245, 212, 0.28)",
            "aisle_zoom":    "#00f5d4",
            "pillar":        "#334155",
            "facility_fill": "#1b2333",
            "facility_line": "#3b4c6b",
            "facility_text": "#94a3b8",
            "special_fill":  "#241b2f",
            "special_line":  "#9b5de5",
            "inactive":      "#1e293b",
            "booth_num":     "#f8fafc",
            "booth_fill_op": "0.22",
            "use_glow":      True,
            # ピン止め：白ベタ＋赤太枠＋赤★（どのジャンル色とも被らない）
            "pin_fill":      "#ffffff",
            "pin_fill_op":   "0.92",
            "pin_stroke":    "#ff1744",
            "pin_star":      "#ff1744",
        },
    },
    "ud": {
        "genres": {
            "小説":             "#005aff",  # CUD 青
            "評論・研究":       "#ff4b00",  # CUD 赤橙
            "ノンフィクション": "#f6aa00",  # CUD 黄
            "詩歌":             "#03af7a",  # CUD 緑
            "その他":           "#6b7280",  # ニュートラルグレー
        },
        "extra": ["#4dc4ff", "#990099", "#804000", "#ff8082", "#1971ff", "#008060"],
        "map": {
            "canvas_bg":     "#f8fafc",
            "hall_fill":     "#ffffff",
            "hall_line":     "#334155",
            "center_line":   "#cbd5e1",
            "aisle_text":    "rgba(15, 23, 42, 0.25)",
            "aisle_zoom":    "#0f172a",
            "pillar":        "#94a3b8",
            "facility_fill": "#e2e8f0",
            "facility_line": "#64748b",
            "facility_text": "#1e293b",
            "special_fill":  "#f1f5f9",
            "special_line":  "#475569",
            "inactive":      "#cbd5e1",
            "booth_num":     "#0f172a",
            "booth_fill_op": "0.28",
            "use_glow":      False,
            # ピン止め：黒ベタ＋白枠＋白抜★（CUD配色の中で絶対に被らない）
            "pin_fill":      "#111827",
            "pin_fill_op":   "0.96",
            "pin_stroke":    "#ffffff",
            "pin_star":      "#ffffff",
        },
    },
}

VENUE_MAPS = {
    "1F": {
        "title": "みやこめっせ 1F 第二展示場（A〜L列）",
        "blocks": BLOCKS_1F,
        "block_y": {b: 8.5 + i * 7.8 for i, b in enumerate(BLOCKS_1F)},
        "pillars": ["D", "H", "L"],
        "facilities": [
            {"x": 1,  "y": 4,   "w": 9,  "h": 9,  "label": "WC"},
            {"x": 1,  "y": 15,  "w": 9,  "h": 8,  "label": "宅急便"},
            {"x": 1,  "y": 122, "w": 9,  "h": 10, "label": "WC"},
            {"x": 14, "y": 104, "w": 15, "h": 24, "label": "試し読み", "special": True},
            {"x": 31, "y": 104, "w": 47, "h": 24, "label": "一般来場者待機スペース", "special": True},
            {"x": 85, "y": 4,   "w": 13, "h": 8,  "label": "WC"},
            {"x": 85, "y": 14,  "w": 13, "h": 15, "label": "チケット"},
            {"x": 85, "y": 31,  "w": 13, "h": 17, "label": "▲ESC"},
            {"x": 85, "y": 50,  "w": 13, "h": 14, "label": "出入口"},
            {"x": 85, "y": 66,  "w": 13, "h": 10, "label": "本部"},
            {"x": 85, "y": 78,  "w": 13, "h": 16, "label": "▲ESC"},
            {"x": 85, "y": 96,  "w": 13, "h": 14, "label": "入場口(東)"},
            {"x": 85, "y": 112, "w": 13, "h": 8,  "label": "WC"},
            {"x": 85, "y": 122, "w": 13, "h": 8,  "label": "EV(ロビー)"},
        ],
    },
    "3F": {
        "title": "みやこめっせ 3F 第三展示場（あ〜す列）",
        "blocks": BLOCKS_3F,
        "block_y": {b: 8.5 + i * 7.4 for i, b in enumerate(BLOCKS_3F)},
        "pillars": [],
        "facilities": [
            {"x": 1,  "y": 4,   "w": 9,  "h": 9,  "label": "WC"},
            {"x": 1,  "y": 122, "w": 9,  "h": 10, "label": "WC"},
            {"x": 14, "y": 92,  "w": 14, "h": 26, "label": "試し読み", "special": True},
            {"x": 30, "y": 109, "w": 11, "h": 12, "label": "宅急便"},
            {"x": 43, "y": 109, "w": 35, "h": 19, "label": "一般来場者待機スペース", "special": True},
            {"x": 85, "y": 4,   "w": 13, "h": 8,  "label": "WC"},
            {"x": 85, "y": 14,  "w": 13, "h": 14, "label": "出入口"},
            {"x": 85, "y": 30,  "w": 13, "h": 10, "label": "本部"},
            {"x": 85, "y": 42,  "w": 13, "h": 18, "label": "▼ESC"},
            {"x": 85, "y": 64,  "w": 13, "h": 18, "label": "▼ESC"},
            {"x": 85, "y": 86,  "w": 13, "h": 14, "label": "入場口"},
            {"x": 85, "y": 104, "w": 13, "h": 8,  "label": "EV(ロビー)"},
        ],
    },
}


def get_countdown_text(target_date: date) -> str:
    diff = (target_date - date.today()).days
    if diff > 0:
        return f"開催まであと {diff} 日"
    elif diff == 0:
        return "本日開催！"
    return "開催終了"


def get_pinned_set():
    return pinned_by_event[current_event["key"]]


def get_genre_color(genre_name: str) -> str:
    pal = THEME_PALETTES[theme_state["mode"]]
    if genre_name in pal["genres"]:
        return pal["genres"][genre_name]
    idx = all_genres.index(genre_name) if genre_name in all_genres else 0
    return pal["extra"][idx % len(pal["extra"])]


# ② ブース番号 → 公式図面の (floor, x, y) 座標へ変換
def booth_to_xy(floor_name, booth_id):
    floor = "3F" if ("3F" in floor_name or "3階" in floor_name or "第三" in floor_name) else "1F"
    parts = booth_id.split("-")
    if len(parts) < 2:
        return floor, 47.0, 50.0

    block = parts[0]
    num_str = parts[1].split("〜")[0].split("~")[0]
    num = int(num_str) if num_str.isdigit() else 1

    venue = VENUE_MAPS[floor]
    base_y = venue["block_y"].get(block, 50.0)

    if floor == "1F" and block in ("D", "H", "L"):
        if num <= 24 or block == "L":
            y = base_y - 1.5
            x = 77.5 - ((min(num, 24) - 1) / 23.0) * 62.0
        else:
            y = base_y + 1.5
            x = 15.5 + ((min(num - 24, 24) - 1) / 23.0) * 62.0
    elif floor == "3F" and block in ("し", "す"):
        if num <= 28:
            y = base_y - 1.4
            x = 77.5 - ((num - 1) / 27.0) * 46.0
        else:
            y = base_y + 1.4
            x = 31.5 + ((min(num - 28, 28) - 1) / 27.0) * 46.0
    else:
        if num <= 18:
            y = base_y - 1.4
            x = 77.5 - ((num - 1) / 17.0) * 28.0
        elif num <= 36:
            y = base_y - 1.4
            x = 43.5 - ((num - 19) / 17.0) * 28.0
        elif num <= 54:
            y = base_y + 1.4
            x = 15.5 + ((num - 37) / 17.0) * 28.0
        else:
            y = base_y + 1.4
            x = 49.5 + ((min(num, 72) - 55) / 17.0) * 28.0

    return floor, round(x, 2), round(y, 2)


def load_kyoto_booths(filepath="kyoto_raw.txt"):
    rows = []
    if not os.path.exists(filepath):
        return pd.DataFrame([
            {"floor": "1F", "id": "A-01", "name": "サンプルサークル(1F)", "genre": "小説", "x": 77.5, "y": 7.1, "main_genre": "小説"},
            {"floor": "3F", "id": "あ-01", "name": "サンプルサークル(3F)", "genre": "評論・研究", "x": 77.5, "y": 7.1, "main_genre": "評論・研究"},
        ])
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            cols = line.strip().split("\t")
            if len(cols) < 3 or cols[0].startswith("チェック"):
                continue
            booth_col, genre, name = cols[0], cols[1], cols[2]
            booth_id = booth_col.split()[-1]
            floor, x, y = booth_to_xy(booth_col, booth_id)
            rows.append({"floor": floor, "id": booth_id, "name": name, "genre": genre, "x": x, "y": y})
    loaded_df = pd.DataFrame(rows)
    loaded_df["main_genre"] = loaded_df["genre"].str.split("|").str[0]
    return loaded_df


df = load_kyoto_booths()
all_genres = list(dict.fromkeys(df["main_genre"].dropna().tolist()))
active_genres = set(all_genres)


def fetch_booths_from_api(keyword):
    ev = current_event["key"]
    keyword = keyword.strip()
    if not keyword:
        return []
    cache_key = (ev, keyword)
    if cache_key in search_cache:
        return search_cache[cache_key]
    url = f"https://c.bunfree.net/c/api/v1/{ev}/search/results"
    res = requests.get(url, params={"s": keyword, "per_page": 30}, timeout=10)
    res.raise_for_status()
    merged = {}
    for row in res.json().get("results", []):
        entry = row["entry"]
        if not entry.get("booths"):
            continue
        b0 = entry["booths"][0]
        floor, x, y = booth_to_xy(b0["floor_name"], b0["name"])
        bid = b0["name"]
        if bid not in merged:
            cat = entry["category"]["name"] if entry.get("category") else "その他"
            merged[bid] = {"floor": floor, "id": bid, "name": entry["name"], "genre": cat, "x": x, "y": y}
    result_list = list(merged.values())
    search_cache[cache_key] = result_list
    return result_list


# ③ SVG地図の生成（ダーク / UDライト両対応）
def create_svg_map(target_floor):
    venue = VENUE_MAPS[target_floor]
    floor_df = df[df["floor"] == target_floor].copy()
    pinned_ids = get_pinned_set()
    mc = THEME_PALETTES[theme_state["mode"]]["map"]
    glow_attr = 'filter="url(#glow)"' if mc["use_glow"] else ""

    parts = [
        f'<svg id="venue-svg" viewBox="0 0 100 136" style="width:100%; height:auto; display:block; background:{mc["canvas_bg"]};" class="select-none">',
        '<defs>',
        '  <filter id="glow" x="-40%" y="-40%" width="180%" height="180%">',
        '    <feGaussianBlur stdDeviation="0.55" result="blur"/>',
        '    <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>',
        '  </filter>',
        '</defs>',
        f'<rect x="12" y="3" width="70" height="129" rx="2.5" fill="{mc["hall_fill"]}" stroke="{mc["hall_line"]}" stroke-width="0.55" {glow_attr}/>',
        f'<line x1="46.5" y1="5" x2="46.5" y2="100" stroke="{mc["center_line"]}" stroke-width="0.4" stroke-dasharray="1.5,1.5"/>',
    ]

    for b, by in venue["block_y"].items():
        if not (target_floor == "3F" and b in ("し", "す")):
            parts.append(f'<text x="29.5" y="{by + 0.9:.1f}" text-anchor="middle" font-size="2.9" font-weight="bold" fill="{mc["aisle_text"]}">{b}</text>')
            parts.append(f'<text class="lod-aisle" x="29.5" y="{by + 0.9:.1f}" text-anchor="middle" font-size="2.5" font-weight="bold" fill="{mc["aisle_zoom"]}">{b}列</text>')
        parts.append(f'<text x="63.5" y="{by + 0.9:.1f}" text-anchor="middle" font-size="2.9" font-weight="bold" fill="{mc["aisle_text"]}">{b}</text>')
        parts.append(f'<text class="lod-aisle" x="63.5" y="{by + 0.9:.1f}" text-anchor="middle" font-size="2.5" font-weight="bold" fill="{mc["aisle_zoom"]}">{b}列</text>')
        parts.append(f'<text class="lod-aisle" x="46.5" y="{by + 0.8:.1f}" text-anchor="middle" font-size="1.9" font-weight="bold" fill="{mc["aisle_zoom"]}">{b}</text>')
        if b in venue["pillars"]:
            for px in (18, 35, 58, 75):
                parts.append(f'<circle cx="{px}" cy="{by:.1f}" r="0.9" fill="{mc["pillar"]}"/>')

    for fac in venue["facilities"]:
        is_sp = fac.get("special", False)
        fill = mc["special_fill"] if is_sp else mc["facility_fill"]
        stroke = mc["special_line"] if is_sp else mc["facility_line"]
        parts.append(f'<rect x="{fac["x"]}" y="{fac["y"]}" width="{fac["w"]}" height="{fac["h"]}" rx="1.2" fill="{fill}" stroke="{stroke}" stroke-width="0.35"/>')
        parts.append(f'<text x="{fac["x"] + fac["w"]/2}" y="{fac["y"] + fac["h"]/2 + 0.9}" text-anchor="middle" font-size="2.3" fill="{mc["facility_text"]}">{fac["label"]}</text>')

    for _, row in floor_df.iterrows():
        bid = row["id"]
        is_pin = bid in pinned_ids
        is_active = row["main_genre"] in active_genres

        sx = row["x"] - 0.85
        sy = row["y"] - 0.85

        if is_pin:
            parts.append(
                f'<rect class="booth-rect" data-bid="{bid}" x="{sx:.2f}" y="{sy:.2f}" width="1.7" height="1.7" rx="0.35" '
                f'fill="{mc["pin_fill"]}" fill-opacity="{mc["pin_fill_op"]}" stroke="{mc["pin_stroke"]}" stroke-width="0.45" '
                f'{glow_attr} style="cursor:pointer"><title>{bid} {row["name"]}</title></rect>'
            )
            parts.append(f'<text x="{row["x"]:.2f}" y="{row["y"] + 0.65:.2f}" text-anchor="middle" font-size="1.95" font-weight="bold" fill="{mc["pin_star"]}" pointer-events="none">★</text>')
        else:
            if is_active:
                color = get_genre_color(row["main_genre"])
                fill_op, sw, g_attr = mc["booth_fill_op"], "0.26", glow_attr
            else:
                color, fill_op, sw, g_attr = mc["inactive"], "0.12", "0.15", ""
            parts.append(
                f'<rect class="booth-rect" data-bid="{bid}" x="{sx:.2f}" y="{sy:.2f}" width="1.7" height="1.7" rx="0.35" '
                f'fill="{color}" fill-opacity="{fill_op}" stroke="{color}" stroke-width="{sw}" '
                f'{g_attr} style="cursor:pointer"><title>{bid} {row["name"]}</title></rect>'
            )
            if is_active:
                short_num = bid.split("-")[-1].split("〜")[0].split("~")[0]
                parts.append(f'<text class="lod-booth" x="{row["x"]:.2f}" y="{row["y"] + 0.35:.2f}" text-anchor="middle" font-size="0.82" font-weight="bold" fill="{mc["booth_num"]}" pointer-events="none">{short_num}</text>')

    parts.append('</svg>')
    return "\n".join(parts)


# ④ 画面UI
dark_mode = ui.dark_mode(value=True)
ui.query(".nicegui-content").classes("max-w-md mx-auto px-3 py-3 gap-2.5 pb-16")

ui.add_head_html('''
<style>
body { background-color: #0b0e14; color: #f1f5f9; transition: background-color 0.2s, color 0.2s; }
.neon-toggle { background: #161d2b; border: 1px solid #263147; border-radius: 9999px; padding: 3px; }
.neon-toggle .q-btn { border-radius: 9999px !important; color: #94a3b8 !important; font-weight: 600; }
.neon-toggle .q-btn[aria-pressed="true"] {
    background: rgba(0, 245, 212, 0.14) !important; color: #ffffff !important;
    border: 1.5px solid #00f5d4 !important; box-shadow: 0 0 12px rgba(0, 245, 212, 0.45);
}
@keyframes float-chara { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(-8px); } }
.chara-float { animation: float-chara 2.6s ease-in-out infinite; cursor: pointer; transition: transform 0.15s; }
.chara-float:active { transform: scale(0.9); }

#map-viewport .lod-aisle,
#map-viewport .lod-booth { opacity: 0; transition: opacity 0.15s ease; pointer-events: none; }
#map-viewport.zoom-mid .lod-aisle { opacity: 1; }
#map-viewport.zoom-high .lod-aisle,
#map-viewport.zoom-high .lod-booth { opacity: 1; }
.safe-bottom-card { padding-bottom: calc(16px + env(safe-area-inset-bottom, 0px)) !important; }

/* テーマ切替アイコンボタン（太陽／月） */
.theme-toggle-btn {
    background-color: #161d2b !important;
    color: #fee440 !important;
    border: 1.5px solid #3b4c6b !important;
}
.theme-toggle-btn .q-icon { color: #fee440 !important; }

/* ピン一覧ボタン（ダーク時：白地＋赤文字＆赤枠で白飛び防止） */
.pin-top-btn {
    background-color: #ffffff !important;
    color: #ff1744 !important;
    border: 1.5px solid #ff1744 !important;
}
.pin-top-btn .q-btn__content { color: #ff1744 !important; }

/* UDライトモード一括上書き */
body.ud-light { background-color: #f8fafc !important; color: #0f172a !important; }
body.ud-light .ui-surface { background-color: #ffffff !important; border-color: #cbd5e1 !important; color: #0f172a !important; }
body.ud-light .ui-muted { color: #475569 !important; }
body.ud-light .ui-accent { color: #005aff !important; }
body.ud-light .ui-badge { background: #e0edff !important; color: #005aff !important; border-color: #005aff !important; }
body.ud-light .neon-toggle { background: #e2e8f0 !important; border-color: #cbd5e1 !important; }
body.ud-light .neon-toggle .q-btn { color: #334155 !important; }
body.ud-light .neon-toggle .q-btn[aria-pressed="true"] {
    background: #005aff !important; color: #ffffff !important;
    border: 1.5px solid #005aff !important; box-shadow: none !important;
}
body.ud-light .q-field__native, body.ud-light .q-field__input, body.ud-light .q-field__marginal { color: #0f172a !important; }
body.ud-light .q-field--outlined .q-field__control:before { border-color: #94a3b8 !important; }
body.ud-light .theme-toggle-btn {
    background-color: #ffffff !important;
    color: #1e293b !important;
    border: 1.5px solid #94a3b8 !important;
}
body.ud-light .theme-toggle-btn .q-icon { color: #1e293b !important; }
body.ud-light .pin-top-btn {
    background-color: #111827 !important;
    color: #ffffff !important;
    border: 1.5px solid #111827 !important;
}
body.ud-light .pin-top-btn .q-btn__content { color: #ffffff !important; }
</style>
''')

# トップ：会場切替プルダウン ＋ テーマ切替アイコン ＋ ★ピン一覧
event_options = {
    k: f"{v['name']}（{'公開中' if v['status'] == 'open' else '準備中'}）"
    for k, v in EVENTS.items()
}


def toggle_theme():
    if theme_state["mode"] == "dark":
        theme_state["mode"] = "ud"
        dark_mode.disable()
        ui.run_javascript('document.body.classList.add("ud-light");')
        theme_btn.props("icon=dark_mode")
    else:
        theme_state["mode"] = "dark"
        dark_mode.enable()
        ui.run_javascript('document.body.classList.remove("ud-light");')
        theme_btn.props("icon=light_mode")
    theme_btn.update()
    for g, b in genre_buttons.items():
        style_genre_btn(b, g)
    refresh_pin_button()
    if EVENTS[current_event["key"]]["status"] == "open":
        map_view.set_content(create_svg_map(floor_toggle.value))


with ui.row().classes("w-full items-center justify-between gap-1.5 pt-1 no-wrap"):
    event_select = ui.select(
        options=event_options,
        value="kyoto11",
        on_change=lambda e: switch_event(e.value),
    ).props("dense outlined options-dense").classes("flex-grow text-sm font-bold")
    theme_btn = ui.button(icon="light_mode", on_click=toggle_theme, color=None).props("round unelevated dense").classes(
        "w-9 h-9 shrink-0 theme-toggle-btn"
    )
    pin_list_btn = ui.button("★ 0", on_click=lambda: open_pin_dialog(), color=None).props("no-caps unelevated").classes(
        "rounded-full text-xs font-bold px-3 py-1.5 shrink-0 pin-top-btn"
    )

# 開催日時・会場名・カウントダウンバナー
with ui.row().classes("w-full items-center justify-between bg-[#161d2b] border border-[#00f5d4]/35 rounded-xl px-3 py-2 gap-2 ui-surface"):
    with ui.column().classes("gap-0"):
        ev_date_label = ui.label("").classes("text-xs font-bold text-cyan-300 ui-accent")
        ev_venue_label = ui.label("").classes("text-[11px] text-slate-400 ui-muted")
    ev_countdown_badge = ui.label("").classes(
        "text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-[#00f5d4]/15 text-[#00f5d4] border border-[#00f5d4]/40 shrink-0 ui-badge"
    )

# --- 公開済み会場用のメインエリア ---
map_section = ui.column().classes("w-full gap-2.5")
with map_section:
    def update_map():
        map_view.set_content(create_svg_map(floor_toggle.value))
        ui.run_javascript("window.resetMapZoom && window.resetMapZoom();")

    floor_toggle = ui.toggle(
        {"1F": "1F 第二展示場", "3F": "3F 第三展示場"},
        value="1F",
        on_change=update_map
    ).classes("w-full neon-toggle").props("spread no-caps unelevated")

    def run_api_search():
        global df
        kw = (search_input.value or "").strip()
        if not kw:
            ui.notify("検索したい言葉を入れてね")
            return
        try:
            hits = fetch_booths_from_api(kw)
        except Exception as e:
            ui.notify(f"検索エラー：{e}", type="negative")
            return
        if not hits:
            ui.notify("見つからなかった……")
            return
        pinned_keep = df[df["id"].isin(get_pinned_set())]
        new_df = pd.DataFrame(hits)
        new_df["main_genre"] = new_df["genre"].str.split("|").str[0]
        df = pd.concat([pinned_keep, new_df], ignore_index=True).drop_duplicates(subset=["id"], keep="last")
        c1 = len(new_df[new_df["floor"] == "1F"])
        c3 = len(new_df[new_df["floor"] == "3F"])
        ui.notify(f"{len(new_df)}件ヒット！（1F: {c1}件 / 3F: {c3}件）")
        if floor_toggle.value == "1F" and c1 == 0 and c3 > 0:
            floor_toggle.value = "3F"
        elif floor_toggle.value == "3F" and c3 == 0 and c1 > 0:
            floor_toggle.value = "1F"
        else:
            update_map()

    with ui.row().classes("w-full items-center bg-[#161d2b] border border-[#2c3a54] rounded-full px-4 py-0.5 ui-surface"):
        search_input = ui.input(placeholder="サークル名・キーワードで検索").props("borderless dense").classes("flex-grow text-sm")
        search_input.on("keydown.enter", run_api_search)
        ui.button(icon="search", on_click=run_api_search).props("flat round dense").classes("text-cyan-300 ui-accent")

    genre_buttons = {}

    def style_genre_btn(btn, genre_name):
        col = get_genre_color(genre_name)
        is_ud = theme_state["mode"] == "ud"
        if genre_name in active_genres:
            txt = "#0f172a" if is_ud else "#f8fafc"
            bg = f"{col}24" if is_ud else f"{col}26"
            btn.style(f"background: {bg}; color: {txt}; border: 1.5px solid {col};")
        else:
            if is_ud:
                btn.style("background: #f1f5f9; color: #94a3b8; border: 1px solid #cbd5e1;")
            else:
                btn.style("background: #131824; color: #64748b; border: 1px solid #263147;")

    def toggle_genre(genre_name):
        if genre_name in active_genres:
            active_genres.remove(genre_name)
        else:
            active_genres.add(genre_name)
        style_genre_btn(genre_buttons[genre_name], genre_name)
        map_view.set_content(create_svg_map(floor_toggle.value))

    def set_all_genres(on: bool):
        active_genres.clear()
        if on:
            active_genres.update(all_genres)
        for g, b in genre_buttons.items():
            style_genre_btn(b, g)
        map_view.set_content(create_svg_map(floor_toggle.value))

    with ui.expansion("ジャンルの色を揃えるフィルター", icon="palette").classes(
        "w-full bg-[#161d2b] border border-[#2c3a54] rounded-2xl text-xs text-slate-200 ui-surface"
    ).props("dense"):
        with ui.row().classes("w-full gap-1.5 pb-2"):
            ui.button("すべてON", on_click=lambda: set_all_genres(True)).props("flat dense no-caps size=sm").classes("text-cyan-300 ui-accent")
            ui.button("すべてOFF", on_click=lambda: set_all_genres(False)).props("flat dense no-caps size=sm").classes("text-slate-400 ui-muted")
        with ui.row().classes("w-full flex-wrap gap-1.5 pb-1"):
            for g in all_genres:
                btn = ui.button(f"● {g}", on_click=lambda _, gn=g: toggle_genre(gn), color=None).props("no-caps unelevated dense").classes(
                    "rounded-full text-[11px] px-2.5 py-0.5"
                )
                genre_buttons[g] = btn
                style_genre_btn(btn, g)

    with ui.element("div").props('id="map-viewport"').classes(
        "w-full overflow-hidden rounded-2xl border border-[#1e293b] bg-[#0b0e14] touch-none relative ui-surface"
    ):
        with ui.element("div").props('id="map-stage"').style("transform-origin: 0 0; will-change: transform;"):
            map_view = ui.html(create_svg_map("1F"), sanitize=False).classes("w-full")

# --- 準備中（未公開）会場用の案内カード ---
upcoming_section = ui.card().classes(
    "w-full bg-[#161d2b] border border-[#9b5de5]/50 rounded-2xl p-6 items-center text-center gap-3 ui-surface"
)
with upcoming_section:
    ui.icon("event_note", size="44px").classes("text-[#9b5de5] ui-accent")
    upcoming_title = ui.label("").classes("text-lg font-bold")
    upcoming_date = ui.label("").classes("text-sm font-bold text-cyan-300 ui-accent")
    upcoming_desc = ui.label(
        "公式の会場配置図・ブース番号が公開され次第、マップを追加します。"
    ).classes("text-xs text-slate-400 leading-relaxed ui-muted")
    ui.button("京都11のマップに戻る", on_click=lambda: event_select.set_value("kyoto11"), color=None).props(
        "no-caps unelevated"
    ).classes("rounded-full bg-[#00f5d4]/15 text-[#00f5d4] border border-[#00f5d4]/50 text-xs font-bold px-4 py-1.5 mt-2 ui-badge")


def update_pin_badge():
    pin_list_btn.set_text(f"★ {len(get_pinned_set())}")


def switch_event(ev_key, is_init=False):
    current_event["key"] = ev_key
    ev = EVENTS[ev_key]
    ev_date_label.set_text(f"📅 {ev['date_str']}")
    ev_venue_label.set_text(f"📍 {ev['venue']}")
    ev_countdown_badge.set_text(get_countdown_text(ev["date_obj"]))
    update_pin_badge()

    if ev["status"] == "open":
        map_section.set_visibility(True)
        upcoming_section.set_visibility(False)
        pin_list_btn.set_visibility(True)
        if not is_init:
            update_map()
    else:
        map_section.set_visibility(False)
        upcoming_section.set_visibility(True)
        pin_list_btn.set_visibility(False)
        upcoming_title.set_text(ev["name"])
        upcoming_date.set_text(f"開催日：{ev['date_str']}（{get_countdown_text(ev['date_obj'])}）")


switch_event("kyoto11", is_init=True)

# --- 詳細カード（ボトムシート） ---
detail_cache = {}
selected_booth = {"id": None, "name": "", "genre": ""}


def fetch_circle_detail(name):
    ev = current_event["key"]
    key = (ev, name)
    if key in detail_cache:
        return detail_cache[key]
    try:
        url = f"https://c.bunfree.net/c/api/v1/{ev}/search/results"
        res = requests.get(url, params={"name": name, "per_page": 5}, timeout=8)
        res.raise_for_status()
        results = res.json().get("results", [])
        detail_cache[key] = results
        return results
    except Exception:
        return []


detail_dialog = ui.dialog().props('position="bottom"')
with detail_dialog, ui.card().classes(
    "w-full max-w-md bg-[#161d2b] border-t border-x border-[#00f5d4]/50 rounded-t-3xl p-4 gap-2 safe-bottom-card ui-surface"
):
    with ui.row().classes("w-full items-start justify-between no-wrap gap-2"):
        with ui.column().classes("gap-1 flex-grow"):
            detail_title = ui.label("").classes("text-base font-bold leading-snug")
            detail_genre = ui.label("").classes("text-xs px-3 py-0.5 rounded-full bg-[#ff2a85]/15 border border-[#ff2a85] text-[#ff7ab6] w-fit ui-badge")
        ui.button(icon="close", on_click=detail_dialog.close).props("flat round dense")

    with ui.row().classes("w-full items-center justify-between no-wrap gap-3 pt-2"):
        with ui.row().classes("items-center gap-3 no-wrap"):
            detail_cover = ui.image("").classes("w-12 h-16 rounded-md object-cover bg-[#0b0e14] shrink-0")
            detail_cover.set_visibility(False)
            with ui.column().classes("gap-0"):
                detail_work = ui.label("").classes("text-xs font-medium")
                detail_price = ui.label("").classes("text-xs text-slate-400 ui-muted")
        pin_btn = ui.button("☆ ピン止め", on_click=lambda: toggle_pin(), color=None).props("no-caps unelevated").classes(
            "rounded-full text-xs font-bold px-4 py-2 shrink-0"
        )


def refresh_pin_button():
    bid = selected_booth["id"]
    if not bid:
        return
    is_ud = theme_state["mode"] == "ud"
    if bid in get_pinned_set():
        pin_btn.set_text("★ ピン止め中")
        if is_ud:
            pin_btn.style("background: #111827 !important; color: #ffffff !important; border: 1.5px solid #111827 !important;")
        else:
            pin_btn.style("background: #ffffff !important; color: #ff1744 !important; border: 1.5px solid #ff1744 !important;")
    else:
        pin_btn.set_text("☆ ピン止め")
        if is_ud:
            pin_btn.style("background: #f1f5f9 !important; color: #0f172a !important; border: 1px solid #94a3b8 !important;")
        else:
            pin_btn.style("background: #1e293b !important; color: #f8fafc !important; border: 1px solid #475569 !important;")


def toggle_pin():
    bid = selected_booth["id"]
    if not bid:
        return
    pinned_ids = get_pinned_set()
    if bid in pinned_ids:
        pinned_ids.remove(bid)
        chara_img.set_source("chara.png")
        chara_speech.set_text(f"{bid} のピンを外しておいたよ。")
    else:
        pinned_ids.add(bid)
        chara_img.set_source("chara_pin.png")
        chara_speech.set_text(f"{bid}、一緒に回ろうねっ。")
        ui.timer(3.0, lambda: chara_img.set_source("chara.png"), once=True)
    update_pin_badge()
    refresh_pin_button()
    map_view.set_content(create_svg_map(floor_toggle.value))


def select_booth_by_id(bid):
    hit = df[df["id"] == bid]
    if hit.empty:
        return
    row = hit.iloc[0]
    booth_id, name, genre = row["id"], row["name"], row["genre"]
    selected_booth.update({"id": booth_id, "name": name, "genre": genre})
    detail_title.set_text(f"{booth_id}  {name}")
    detail_genre.set_text(genre)
    refresh_pin_button()

    detail_work.set_text("読み込み中…")
    detail_price.set_text("")
    detail_cover.set_visibility(False)
    detail_dialog.open()

    items = fetch_circle_detail(name)
    first_item = next((r["item"] for r in items if r.get("item")), None)
    if first_item:
        detail_work.set_text(f"『{first_item['title']}』")
        price_val = first_item.get("price")
        detail_price.set_text(f"¥{int(float(price_val)):,}" if price_val else "価格未定")
        imgs = first_item.get("images") or {}
        if imgs.get("small"):
            detail_cover.set_source(imgs["small"])
            detail_cover.set_visibility(True)
    else:
        detail_work.set_text("（作品情報の登録なし）")
        detail_price.set_text("")


ui.on("booth_click", lambda e: select_booth_by_id(e.args))

# --- ★ ピン止め一覧ダイアログ ---
pin_dialog = ui.dialog()
with pin_dialog, ui.card().classes("w-full max-w-md bg-[#0b0e14] border border-[#ff1744]/60 rounded-2xl p-4 gap-3 ui-surface"):
    with ui.row().classes("w-full items-center justify-between"):
        ui.label("★ ピン止めブース一覧").classes("text-base font-bold text-[#ff1744] ui-accent")
        ui.button(icon="close", on_click=pin_dialog.close).props("flat round dense")
    pin_list_container = ui.column().classes("w-full gap-2 max-h-[65vh] overflow-auto")


def jump_to_pinned(bid, fl):
    pin_dialog.close()
    if floor_toggle.value != fl:
        floor_toggle.value = fl
    select_booth_by_id(bid)


def remove_from_pin_list(bid):
    get_pinned_set().discard(bid)
    update_pin_badge()
    refresh_pin_button()
    map_view.set_content(create_svg_map(floor_toggle.value))
    render_pin_list()


def render_pin_list():
    pin_list_container.clear()
    pinned_ids = get_pinned_set()
    with pin_list_container:
        if not pinned_ids:
            ui.label("まだピン止めしたブースはありません。").classes("text-xs text-slate-400 py-6 text-center w-full ui-muted")
            return
        pinned_df = df[df["id"].isin(pinned_ids)].sort_values(["floor", "id"])
        for _, row in pinned_df.iterrows():
            bid, fl, name, genre = row["id"], row["floor"], row["name"], row["main_genre"]
            with ui.row().classes("w-full items-center justify-between bg-[#161d2b] border border-[#2c3a54] rounded-xl px-3 py-2 no-wrap ui-surface"):
                with ui.column().classes("gap-0 cursor-pointer flex-grow").on("click", lambda _, b=bid, f=fl: jump_to_pinned(b, f)):
                    ui.label(f"[{fl}] {bid}  {name}").classes("text-xs font-bold")
                    ui.label(genre).classes("text-[10px] text-slate-400 ui-muted")
                ui.button(icon="delete", on_click=lambda _, b=bid: remove_from_pin_list(b)).props("flat round dense size=sm color=red-4")


def open_pin_dialog():
    render_pin_list()
    pin_dialog.open()


# --- 画面右下の案内キャラ＆吹き出し（ドラッグ移動対応） ---
chara_lines = [
    "気になるブース、★でピン止めしよ♪",
    "右上のボタンでダークモードと通常モードの変更できるよ！",
    "2本指で地図を広げると番号が出るよっ",
    "邪魔だったら指で隅っこに動かしてね〜",
    "待ってる間にシミュレーションしとこ？"
    "あれ？もしかして……迷子？"
]
line_idx = {"i": 0}


def on_chara_tap():
    line_idx["i"] = (line_idx["i"] + 1) % len(chara_lines)
    chara_speech.set_text(chara_lines[line_idx["i"]])


with ui.column().props('id="chara-dock"').classes(
    "fixed bottom-3 right-3 z-50 items-end gap-1 pointer-events-none"
):
    chara_speech = ui.label(chara_lines[0]).classes(
        "bg-[#161d2b]/95 border border-[#00f5d4]/60 text-slate-100 text-xs "
        "px-3 py-1.5 rounded-2xl rounded-br-sm shadow-lg max-w-[180px] ui-surface"
    )
    chara_img = ui.image("chara.png").props('id="chara-img"').on("click", on_chara_tap).classes(
        "w-24 h-24 object-contain chara-float pointer-events-auto drop-shadow-lg touch-none select-none"
    )

ui.add_body_html('''
<script>
(() => {
  const initMapZoom = () => {
    const vp = document.getElementById("map-viewport");
    const stage = document.getElementById("map-stage");
    if (!vp || !stage || vp.dataset.zoomBound) return;
    vp.dataset.zoomBound = "1";

    let scale = 1, tx = 0, ty = 0;
    let pointers = new Map();
    let startDist = 0, startScale = 1, startMid = {x: 0, y: 0}, startTx = 0, startTy = 0;
    let moved = false, dragStart = {x: 0, y: 0};

    const clamp = () => {
      const w = vp.clientWidth, h = vp.clientHeight;
      tx = Math.max(Math.min(0, w - w * scale), Math.min(0, tx));
      ty = Math.max(Math.min(0, h - h * scale), Math.min(0, ty));
    };

    const apply = () => {
      clamp();
      stage.style.transform = `translate3d(${tx}px, ${ty}px, 0) scale(${scale})`;
      vp.classList.toggle("zoom-mid", scale >= 1.6);
      vp.classList.toggle("zoom-high", scale >= 2.2);
    };

    window.resetMapZoom = () => { scale = 1; tx = 0; ty = 0; apply(); };

    const getDist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
    const getMid = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });

    vp.addEventListener("pointerdown", (e) => {
      vp.setPointerCapture(e.pointerId);
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pointers.size === 1) {
        moved = false;
        dragStart = { x: e.clientX, y: e.clientY };
        startTx = tx; startTy = ty;
      } else if (pointers.size === 2) {
        moved = true;
        const pts = [...pointers.values()];
        startDist = getDist(pts[0], pts[1]);
        startScale = scale;
        const rect = vp.getBoundingClientRect();
        const mid = getMid(pts[0], pts[1]);
        startMid = { x: mid.x - rect.left, y: mid.y - rect.top };
        startTx = tx; startTy = ty;
      }
    });

    vp.addEventListener("pointermove", (e) => {
      if (!pointers.has(e.pointerId)) return;
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pointers.size === 1 && scale > 1) {
        const dx = e.clientX - dragStart.x, dy = e.clientY - dragStart.y;
        if (Math.hypot(dx, dy) > 6) moved = true;
        tx = startTx + dx; ty = startTy + dy;
        apply();
      } else if (pointers.size === 2) {
        const pts = [...pointers.values()];
        const dist = getDist(pts[0], pts[1]);
        if (startDist > 0) {
          const newScale = Math.max(1, Math.min(4.0, startScale * (dist / startDist)));
          const ratio = newScale / startScale;
          tx = startMid.x - (startMid.x - startTx) * ratio;
          ty = startMid.y - (startMid.y - startTy) * ratio;
          scale = newScale;
          apply();
        }
      }
    });

    const onUp = (e) => {
      if (pointers.size === 1 && !moved) {
        const el = document.elementFromPoint(e.clientX, e.clientY);
        const rect = el && el.closest(".booth-rect");
        if (rect && rect.dataset.bid) emitEvent("booth_click", rect.dataset.bid);
      }
      pointers.delete(e.pointerId);
      if (pointers.size === 1) {
        const p = [...pointers.values()][0];
        dragStart = { x: p.x, y: p.y };
        startTx = tx; startTy = ty;
      }
    };
    vp.addEventListener("pointerup", onUp);
    vp.addEventListener("pointercancel", onUp);

    vp.addEventListener("wheel", (e) => {
      e.preventDefault();
      const rect = vp.getBoundingClientRect();
      const mx = e.clientX - rect.left, my = e.clientY - rect.top;
      const newScale = Math.max(1, Math.min(4.0, scale * (e.deltaY < 0 ? 1.15 : 0.87)));
      const ratio = newScale / scale;
      tx = mx - (mx - tx) * ratio;
      ty = my - (my - ty) * ratio;
      scale = newScale;
      apply();
    }, { passive: false });
  };

  const initDrag = () => {
    const dock = document.getElementById("chara-dock");
    const img = document.getElementById("chara-img");
    if (!dock || !img || img.dataset.dragBound) return;
    img.dataset.dragBound = "1";
    let dragging = false, moved = false, suppressClick = false;
    let startX = 0, startY = 0, origLeft = 0, origTop = 0, dockW = 0, dockH = 0;

    img.addEventListener("pointerdown", (e) => {
      const rect = dock.getBoundingClientRect();
      dragging = true; moved = false;
      startX = e.clientX; startY = e.clientY;
      origLeft = rect.left; origTop = rect.top;
      dockW = rect.width; dockH = rect.height;
      img.setPointerCapture(e.pointerId);
    });
    img.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      const dx = e.clientX - startX, dy = e.clientY - startY;
      if (Math.hypot(dx, dy) > 8) moved = true;
      if (!moved) return;
      dock.style.left = Math.max(8, Math.min(window.innerWidth - dockW - 8, origLeft + dx)) + "px";
      dock.style.top = Math.max(8, Math.min(window.innerHeight - dockH - 8, origTop + dy)) + "px";
      dock.style.right = "auto"; dock.style.bottom = "auto";
    });
    const endDrag = () => {
      if (!dragging) return;
      dragging = false;
      if (moved) { suppressClick = true; setTimeout(() => { suppressClick = false; }, 150); }
    };
    img.addEventListener("pointerup", endDrag);
    img.addEventListener("pointercancel", endDrag);
    img.addEventListener("click", (e) => {
      if (suppressClick) { e.stopImmediatePropagation(); e.preventDefault(); }
    }, true);
  };

  setTimeout(() => { initMapZoom(); initDrag(); }, 300);
  const obs = new MutationObserver(() => { initMapZoom(); initDrag(); });
  obs.observe(document.body, { childList: true, subtree: true });
})();
</script>
''')

ui.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), reload=False, show=False)
