import os
import pandas as pd
import requests
from nicegui import ui

# ① 設定・カラーパレット
EVENT_ABBREV = "kyoto11"
BLOCKS_1F = list("ABCDEFGHIJKL")
BLOCKS_3F = list("あいうえおかきくけこさしす")
search_cache = {}
pinned_ids = set()

GENRE_COLORS = {
    "小説":             "#00f5d4",  # ネオンシアン
    "評論・研究":       "#ff2a85",  # ネオンマゼンタ
    "ノンフィクション": "#fee440",  # ネオンイエロー
    "詩歌":             "#9b5de5",  # ネオンパープル
    "その他":           "#6c7a89",  # クールグレー
}
EXTRA_PALETTE = ["#38bdf8", "#fb7185", "#4ade80", "#f97316", "#c084fc", "#2dd4bf"]

MAP_COLORS = {
    "canvas_bg":     "#0b0e14",
    "hall_fill":     "#131824",
    "hall_line":     "#00f5d4",
    "aisle_text":    "rgba(0, 245, 212, 0.25)",
    "aisle_zoom":    "rgba(0, 245, 212, 0.85)",
    "facility_fill": "#1b2333",
    "facility_line": "#3b4c6b",
    "facility_text": "#94a3b8",
    "special_fill":  "#241b2f",
    "special_line":  "#9b5de5",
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


# ② ブース番号 → 公式図面の (floor, x, y) 座標へ変換
def booth_to_xy(floor_name, booth_id):
    floor = "3F" if ("3" in floor_name or "第三" in floor_name) else "1F"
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

# 全ジャンルに色を割り当て
all_genres = list(dict.fromkeys(df["main_genre"].dropna().tolist()))
for idx, g in enumerate(all_genres):
    if g not in GENRE_COLORS:
        GENRE_COLORS[g] = EXTRA_PALETTE[idx % len(EXTRA_PALETTE)]

active_genres = set(all_genres)
zoom_state = {"level": 1.0}  # 1.0 / 1.8 / 2.6


def fetch_booths_from_api(keyword):
    keyword = keyword.strip()
    if not keyword:
        return []
    if keyword in search_cache:
        return search_cache[keyword]
    url = f"https://c.bunfree.net/c/api/v1/{EVENT_ABBREV}/search/results"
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
    search_cache[keyword] = result_list
    return result_list


# ③ SVG地図の生成（拡大倍率に応じたLOD表示付き）
def create_svg_map(target_floor, zoom=1.0):
    venue = VENUE_MAPS[target_floor]
    floor_df = df[df["floor"] == target_floor].copy()

    width_pct = int(zoom * 100)
    show_aisle_detail = zoom >= 1.8
    show_booth_num = zoom >= 2.4

    parts = [
        f'<svg viewBox="0 0 100 136" style="width:{width_pct}%; height:auto; display:block; background:#0b0e14; border-radius:14px;" class="select-none">',
        '<defs>',
        '  <filter id="glow" x="-40%" y="-40%" width="180%" height="180%">',
        '    <feGaussianBlur stdDeviation="0.55" result="blur"/>',
        '    <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>',
        '  </filter>',
        '</defs>',
        f'<rect x="12" y="3" width="70" height="129" rx="2.5" fill="{MAP_COLORS["hall_fill"]}" stroke="{MAP_COLORS["hall_line"]}" stroke-width="0.5" filter="url(#glow)"/>',
        '<line x1="46.5" y1="5" x2="46.5" y2="100" stroke="#1e293b" stroke-width="0.4" stroke-dasharray="1.5,1.5"/>',
    ]

    # 列ラベル（拡大すると通路番号がくっきり表示される）
    aisle_color = MAP_COLORS["aisle_zoom"] if show_aisle_detail else MAP_COLORS["aisle_text"]
    aisle_size = "2.6" if show_aisle_detail else "3.0"
    for b, by in venue["block_y"].items():
        if not (target_floor == "3F" and b in ("し", "す")):
            parts.append(f'<text x="29.5" y="{by + 0.9:.1f}" text-anchor="middle" font-size="{aisle_size}" font-weight="bold" fill="{aisle_color}">{b}{"列" if show_aisle_detail else ""}</text>')
        parts.append(f'<text x="63.5" y="{by + 0.9:.1f}" text-anchor="middle" font-size="{aisle_size}" font-weight="bold" fill="{aisle_color}">{b}{"列" if show_aisle_detail else ""}</text>')
        if show_aisle_detail:
            parts.append(f'<text x="46.5" y="{by + 0.8:.1f}" text-anchor="middle" font-size="1.9" font-weight="bold" fill="#00f5d4">{b}</text>')
        if b in venue["pillars"]:
            for px in (18, 35, 58, 75):
                parts.append(f'<circle cx="{px}" cy="{by:.1f}" r="0.9" fill="#334155"/>')

    # 施設
    for fac in venue["facilities"]:
        is_sp = fac.get("special", False)
        fill = MAP_COLORS["special_fill"] if is_sp else MAP_COLORS["facility_fill"]
        stroke = MAP_COLORS["special_line"] if is_sp else MAP_COLORS["facility_line"]
        parts.append(f'<rect x="{fac["x"]}" y="{fac["y"]}" width="{fac["w"]}" height="{fac["h"]}" rx="1.2" fill="{fill}" stroke="{stroke}" stroke-width="0.3"/>')
        parts.append(f'<text x="{fac["x"] + fac["w"]/2}" y="{fac["y"] + fac["h"]/2 + 0.9}" text-anchor="middle" font-size="2.3" fill="{MAP_COLORS["facility_text"]}">{fac["label"]}</text>')

    # ブース本体（ジャンルフィルタ＋ピン止め＋拡大時ブース番号）
    for _, row in floor_df.iterrows():
        bid = row["id"]
        is_pin = bid in pinned_ids
        is_active = row["main_genre"] in active_genres

        if is_pin:
            color, fill_op, sw, glow = "#fee440", "0.42", "0.35", 'filter="url(#glow)"'
        elif is_active:
            color = GENRE_COLORS.get(row["main_genre"], "#6c7a89")
            fill_op, sw, glow = "0.22", "0.22", 'filter="url(#glow)"'
        else:
            color, fill_op, sw, glow = "#1e293b", "0.10", "0.14", ""

        sx = row["x"] - 0.85
        sy = row["y"] - 0.85
        parts.append(
            f'<rect x="{sx:.2f}" y="{sy:.2f}" width="1.7" height="1.7" rx="0.35" '
            f'fill="{color}" fill-opacity="{fill_op}" stroke="{color}" stroke-width="{sw}" '
            f'{glow} style="cursor:pointer" onclick="emitEvent(\'booth_click\', \'{bid}\')">'
            f'<title>{bid} {row["name"]}</title></rect>'
        )

        if is_pin:
            parts.append(f'<text x="{row["x"]:.2f}" y="{row["y"] + 0.65:.2f}" text-anchor="middle" font-size="2.0" fill="#fee440" pointer-events="none">★</text>')
        elif show_booth_num and is_active:
            short_num = bid.split("-")[-1].split("〜")[0].split("~")[0]
            parts.append(f'<text x="{row["x"]:.2f}" y="{row["y"] + 0.35:.2f}" text-anchor="middle" font-size="0.85" font-weight="bold" fill="#f8fafc" pointer-events="none">{short_num}</text>')

    parts.append('</svg>')
    return "\n".join(parts)


# ④ 画面UI
ui.dark_mode().enable()
ui.query("body").style("background-color: #0b0e14; color: #f1f5f9;")
ui.query(".nicegui-content").classes("max-w-md mx-auto px-3 py-3 gap-2.5")

ui.add_head_html('''
<style>
.neon-toggle { background: #161d2b; border: 1px solid #263147; border-radius: 9999px; padding: 3px; }
.neon-toggle .q-btn { border-radius: 9999px !important; color: #94a3b8 !important; font-weight: 600; }
.neon-toggle .q-btn[aria-pressed="true"] {
    background: rgba(0, 245, 212, 0.14) !important; color: #ffffff !important;
    border: 1.5px solid #00f5d4 !important; box-shadow: 0 0 12px rgba(0, 245, 212, 0.45);
}
@keyframes float-chara { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(-8px); } }
.chara-float { animation: float-chara 2.6s ease-in-out infinite; cursor: pointer; transition: transform 0.15s; }
.chara-float:active { transform: scale(0.9); }
</style>
''')

# トップヘッダー ＋ ★ピン一覧へのリンクボタン
with ui.row().classes("w-full items-center justify-between pt-1"):
    with ui.column().classes("gap-0"):
        ui.label("文フリ京都11 地図アプリ").classes("text-lg font-bold tracking-wide text-slate-100")
        ui.label("みやこめっせ 1F・3F").classes("text-[11px] text-slate-400")
    pin_list_btn = ui.button("★ ピン一覧 (0)", on_click=lambda: open_pin_dialog()).props("no-caps unelevated").classes(
        "rounded-full text-xs font-bold px-3 py-1 bg-[#fee440]/15 text-[#fee440] border border-[#fee440]/60"
    )

def update_map():
    map_view.set_content(create_svg_map(floor_toggle.value, zoom_state["level"]))
    zoom_label.set_text(f"{int(zoom_state['level'] * 100)}%")

def update_pin_badge():
    pin_list_btn.set_text(f"★ ピン一覧 ({len(pinned_ids)})")

# フロア切替タブ
floor_toggle = ui.toggle(
    {"1F": "1F 第二展示場", "3F": "3F 第三展示場"},
    value="1F",
    on_change=update_map
).classes("w-full neon-toggle").props("spread no-caps unelevated")

# 検索バー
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
    pinned_keep = df[df["id"].isin(pinned_ids)]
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

with ui.row().classes("w-full items-center bg-[#161d2b] border border-[#2c3a54] rounded-full px-4 py-0.5"):
    search_input = ui.input(placeholder="サークル名・キーワードで検索").props("borderless dense dark").classes("flex-grow text-sm")
    search_input.on("keydown.enter", run_api_search)
    ui.button(icon="search", on_click=run_api_search).props("flat round dense color=cyan-3")

# カレンダー風ジャンル切替トグル（折りたたみ式）
genre_buttons = {}

def style_genre_btn(btn, genre_name):
    col = GENRE_COLORS.get(genre_name, "#6c7a89")
    if genre_name in active_genres:
        btn.style(f"background: {col}26; color: #f8fafc; border: 1.5px solid {col};")
    else:
        btn.style("background: #131824; color: #64748b; border: 1px solid #263147;")

def toggle_genre(genre_name):
    if genre_name in active_genres:
        active_genres.remove(genre_name)
    else:
        active_genres.add(genre_name)
    style_genre_btn(genre_buttons[genre_name], genre_name)
    update_map()

def set_all_genres(on: bool):
    active_genres.clear()
    if on:
        active_genres.update(all_genres)
    for g, b in genre_buttons.items():
        style_genre_btn(b, g)
    update_map()

with ui.expansion("ジャンルで色分けが出来るよ", icon="palette").classes(
    "w-full bg-[#161d2b] border border-[#2c3a54] rounded-2xl text-xs text-slate-200"
).props("dense"):
    with ui.row().classes("w-full gap-1.5 pb-2"):
        ui.button("すべてON", on_click=lambda: set_all_genres(True)).props("flat dense no-caps size=sm").classes("text-cyan-300")
        ui.button("すべてOFF", on_click=lambda: set_all_genres(False)).props("flat dense no-caps size=sm").classes("text-slate-400")
    with ui.row().classes("w-full flex-wrap gap-1.5 pb-1"):
        for g in all_genres:
            btn = ui.button(f"● {g}", on_click=lambda _, gn=g: toggle_genre(gn)).props("no-caps unelevated dense").classes(
                "rounded-full text-[11px] px-2.5 py-0.5"
            )
            genre_buttons[g] = btn
            style_genre_btn(btn, g)

# ズーム操作バー
def change_zoom(delta):
    levels = [1.0, 1.8, 2.6]
    idx = levels.index(zoom_state["level"]) if zoom_state["level"] in levels else 0
    new_idx = max(0, min(len(levels) - 1, idx + delta))
    zoom_state["level"] = levels[new_idx]
    update_map()

def reset_zoom():
    zoom_state["level"] = 1.0
    update_map()

with ui.row().classes("w-full items-center justify-between px-1"):
    ui.label("拡大すると通路・ブース番号を表示").classes("text-[11px] text-slate-400")
    with ui.row().classes("items-center gap-1"):
        ui.button("－", on_click=lambda: change_zoom(-1)).props("dense unelevated").classes("bg-[#161d2b] border border-[#2c3a54] text-slate-200 px-2 rounded-lg text-xs")
        zoom_label = ui.label("100%").classes("text-xs text-cyan-300 font-mono w-10 text-center")
        ui.button("＋", on_click=lambda: change_zoom(1)).props("dense unelevated").classes("bg-[#161d2b] border border-[#2c3a54] text-slate-200 px-2 rounded-lg text-xs")
        ui.button("戻す", on_click=reset_zoom).props("dense flat no-caps").classes("text-[11px] text-slate-400")

# スクロール可能なマップ枠
with ui.element("div").classes("w-full overflow-auto rounded-2xl border border-[#1e293b] max-h-[62vh]"):
    map_view = ui.html(create_svg_map("1F", 1.0), sanitize=False).classes("w-full")

# --- 詳細カード ---
detail_cache = {}
selected_booth = {"id": None, "name": "", "genre": ""}

def fetch_circle_detail(name):
    if name in detail_cache:
        return detail_cache[name]
    try:
        url = f"https://c.bunfree.net/c/api/v1/{EVENT_ABBREV}/search/results"
        res = requests.get(url, params={"name": name, "per_page": 5}, timeout=8)
        res.raise_for_status()
        results = res.json().get("results", [])
        detail_cache[name] = results
        return results
    except Exception:
        return []

with ui.card().classes("w-full bg-[#161d2b] border border-[#2c3a54] rounded-2xl p-4 gap-2"):
    detail_title = ui.label("ブースをタップして詳細を表示").classes("text-base font-bold text-slate-100")
    detail_genre = ui.label("").classes("text-xs px-3 py-0.5 rounded-full bg-[#ff2a85]/15 border border-[#ff2a85] text-[#ff7ab6] w-fit")
    detail_genre.set_visibility(False)
    with ui.row().classes("w-full items-center justify-between no-wrap gap-3 pt-1"):
        with ui.row().classes("items-center gap-3 no-wrap"):
            detail_cover = ui.image("").classes("w-12 h-16 rounded-md object-cover bg-[#0b0e14] shrink-0")
            detail_cover.set_visibility(False)
            with ui.column().classes("gap-0"):
                detail_work = ui.label("").classes("text-xs text-slate-200 font-medium")
                detail_price = ui.label("").classes("text-xs text-slate-400")
        pin_btn = ui.button("☆ ピン止め", on_click=lambda: toggle_pin()).props("no-caps unelevated").classes("rounded-full text-xs font-bold px-3 py-1 shrink-0")
        pin_btn.set_visibility(False)

def refresh_pin_button():
    bid = selected_booth["id"]
    if not bid:
        pin_btn.set_visibility(False)
        return
    pin_btn.set_visibility(True)
    if bid in pinned_ids:
        pin_btn.set_text(f"★ ピン止め中 ({bid.split('〜')[0]})")
        pin_btn.style("background: rgba(254, 228, 64, 0.18); color: #fee440; border: 1.5px solid #fee440;")
    else:
        pin_btn.set_text(f"☆ ピン止め ({bid.split('〜')[0]})")
        pin_btn.style("background: #1e293b; color: #cbd5e1; border: 1px solid #475569;")

def toggle_pin():
    bid = selected_booth["id"]
    if not bid:
        return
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
    update_map()

def select_booth_by_id(bid):
    hit = df[df["id"] == bid]
    if hit.empty:
        return
    row = hit.iloc[0]
    booth_id, name, genre = row["id"], row["name"], row["genre"]
    selected_booth.update({"id": booth_id, "name": name, "genre": genre})
    detail_title.set_text(f"{booth_id}  {name}")
    detail_genre.set_text(genre)
    detail_genre.set_visibility(True)
    refresh_pin_button()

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
            detail_cover.set_visibility(False)
    else:
        detail_work.set_text("（作品情報の登録なし）")
        detail_price.set_text("")
        detail_cover.set_visibility(False)

ui.on("booth_click", lambda e: select_booth_by_id(e.args))

# --- ★ ピン止め一覧ダイアログ（ページ） ---
pin_dialog = ui.dialog()
with pin_dialog, ui.card().classes("w-full max-w-md bg-[#0b0e14] border border-[#fee440]/50 rounded-2xl p-4 gap-3"):
    with ui.row().classes("w-full items-center justify-between"):
        ui.label("★ ピン止めブース一覧").classes("text-base font-bold text-[#fee440]")
        ui.button(icon="close", on_click=pin_dialog.close).props("flat round dense color=grey-4")
    pin_list_container = ui.column().classes("w-full gap-2 max-h-[65vh] overflow-auto")

def jump_to_pinned(bid, fl):
    pin_dialog.close()
    if floor_toggle.value != fl:
        floor_toggle.value = fl
    select_booth_by_id(bid)

def remove_from_pin_list(bid):
    pinned_ids.discard(bid)
    update_pin_badge()
    refresh_pin_button()
    update_map()
    render_pin_list()

def render_pin_list():
    pin_list_container.clear()
    with pin_list_container:
        if not pinned_ids:
            ui.label("まだピン止めしたブースはありません。").classes("text-xs text-slate-400 py-6 text-center w-full")
            return
        pinned_df = df[df["id"].isin(pinned_ids)].sort_values(["floor", "id"])
        for _, row in pinned_df.iterrows():
            bid, fl, name, genre = row["id"], row["floor"], row["name"], row["main_genre"]
            with ui.row().classes("w-full items-center justify-between bg-[#161d2b] border border-[#2c3a54] rounded-xl px-3 py-2 no-wrap"):
                with ui.column().classes("gap-0 cursor-pointer flex-grow").on("click", lambda _, b=bid, f=fl: jump_to_pinned(b, f)):
                    ui.label(f"[{fl}] {bid}  {name}").classes("text-xs font-bold text-slate-100")
                    ui.label(genre).classes("text-[10px] text-slate-400")
                ui.button(icon="delete", on_click=lambda _, b=bid: remove_from_pin_list(b)).props("flat round dense size=sm color=red-4")

def open_pin_dialog():
    render_pin_list()
    pin_dialog.open()

# --- 画面右下の案内キャラ＆吹き出し（ドラッグ移動対応） ---
chara_lines = [
    "気になるブースを★でピン止めしよ♪",
    "1Fと3F、上のタブで切り替えられるよ！",
    "＋ボタンで拡大すると番号が出るよ",
    "ジャンル色フィルターで押し作家探してみて",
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
        "px-3 py-1.5 rounded-2xl rounded-br-sm shadow-lg max-w-[180px]"
    )
    chara_img = ui.image("chara.png").props('id="chara-img"').on("click", on_chara_tap).classes(
        "w-24 h-24 object-contain chara-float pointer-events-auto drop-shadow-lg touch-none select-none"
    )

ui.add_body_html('''
<script>
(() => {
  const initDrag = () => {
    const dock = document.getElementById("chara-dock");
    const img = document.getElementById("chara-img");
    if (!dock || !img || img.dataset.dragBound) return;
    img.dataset.dragBound = "1";

    let dragging = false, moved = false, suppressClick = false;
    let startX = 0, startY = 0, origLeft = 0, origTop = 0, dockW = 0, dockH = 0;

    img.addEventListener("pointerdown", (e) => {
      const rect = dock.getBoundingClientRect();
      dragging = true;
      moved = false;
      startX = e.clientX;
      startY = e.clientY;
      origLeft = rect.left;
      origTop = rect.top;
      dockW = rect.width;
      dockH = rect.height;
      img.setPointerCapture(e.pointerId);
    });

    img.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      const dx = e.clientX - startX;
      const dy = e.clientY - startY;
      if (Math.hypot(dx, dy) > 8) moved = true;
      if (!moved) return;

      const x = Math.max(8, Math.min(window.innerWidth - dockW - 8, origLeft + dx));
      const y = Math.max(8, Math.min(window.innerHeight - dockH - 8, origTop + dy));
      dock.style.left = x + "px";
      dock.style.top = y + "px";
      dock.style.right = "auto";
      dock.style.bottom = "auto";
    });

    const endDrag = () => {
      if (!dragging) return;
      dragging = false;
      if (moved) {
        suppressClick = true;
        setTimeout(() => { suppressClick = false; }, 150);
      }
    };
    img.addEventListener("pointerup", endDrag);
    img.addEventListener("pointercancel", endDrag);

    img.addEventListener("click", (e) => {
      if (suppressClick) {
        e.stopImmediatePropagation();
        e.preventDefault();
      }
    }, true);
  };

  setTimeout(initDrag, 300);
  const obs = new MutationObserver(initDrag);
  obs.observe(document.body, { childList: true, subtree: true });
})();
</script>
''')

ui.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), reload=False, show=False)
