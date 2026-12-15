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

MAP_COLORS = {
    "canvas_bg":     "#0b0e14",
    "hall_fill":     "#131824",
    "hall_line":     "#00f5d4",
    "aisle_text":    "rgba(0, 245, 212, 0.25)",
    "facility_fill": "#1b2333",
    "facility_line": "#3b4c6b",
    "facility_text": "#94a3b8",
    "special_fill":  "#241b2f",
    "special_line":  "#9b5de5",
}

# 公式図面準拠の施設配置（viewBox: 0 0 100 136）
VENUE_MAPS = {
    "1F": {
        "title": "みやこめっせ 1F 第二展示場（A〜L列）",
        "blocks": BLOCKS_1F,
        "block_y": {b: 8.5 + i * 7.8 for i, b in enumerate(BLOCKS_1F)},
        "pillars": ["D", "H", "L"],
        "facilities": [
            # 左側エリア
            {"x": 1,  "y": 4,   "w": 9,  "h": 9,  "label": "WC"},
            {"x": 1,  "y": 15,  "w": 9,  "h": 8,  "label": "宅急便"},
            {"x": 1,  "y": 122, "w": 9,  "h": 10, "label": "WC"},
            # 下部エリア（展示場内）
            {"x": 14, "y": 104, "w": 15, "h": 24, "label": "試し読み", "special": True},
            {"x": 31, "y": 104, "w": 47, "h": 24, "label": "一般来場者待機スペース", "special": True},
            # 右側ロビーエリア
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
            # 左側エリア
            {"x": 1,  "y": 4,   "w": 9,  "h": 9,  "label": "WC"},
            {"x": 1,  "y": 122, "w": 9,  "h": 10, "label": "WC"},
            # 下部エリア（展示場内：し・す列の横に試し読み）
            {"x": 14, "y": 92,  "w": 14, "h": 26, "label": "試し読み", "special": True},
            {"x": 30, "y": 109, "w": 11, "h": 12, "label": "宅急便"},
            {"x": 43, "y": 109, "w": 35, "h": 19, "label": "一般来場者待機スペース", "special": True},
            # 右側ロビーエリア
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
    if "3" in floor_name or "第三" in floor_name:
        floor = "3F"
    else:
        floor = "1F"

    parts = booth_id.split("-")
    if len(parts) < 2:
        return floor, 47.0, 50.0

    block = parts[0]
    num_str = parts[1].split("〜")[0].split("~")[0]
    num = int(num_str) if num_str.isdigit() else 1

    venue = VENUE_MAPS[floor]
    base_y = venue["block_y"].get(block, 50.0)

    # 展示場内の左右範囲: 左ブロック(15〜44), 右ブロック(49〜78)
    # 公式図面は右上01→左上36（上辺）、左下37→右下72（下辺）
    if floor == "1F" and block in ("D", "H", "L"):
        # 柱のある変則列（上辺1〜24、下辺25〜48、Lは片面）
        if num <= 24 or block == "L":
            y = base_y - 1.5
            ratio = (min(num, 24) - 1) / 23.0
            x = 77.5 - ratio * 62.0
        else:
            y = base_y + 1.5
            ratio = (min(num - 24, 24) - 1) / 23.0
            x = 15.5 + ratio * 62.0
    elif floor == "3F" and block in ("し", "す"):
        # 左に試し読みコーナーがあるため右寄り（x: 31〜78）
        if num <= 28:
            y = base_y - 1.4
            ratio = (num - 1) / 27.0
            x = 77.5 - ratio * 46.0
        else:
            y = base_y + 1.4
            ratio = (min(num - 28, 28) - 1) / 27.0
            x = 31.5 + ratio * 46.0
    else:
        # 通常列（1〜18:右上, 19〜36:左上, 37〜54:左下, 55〜72:右下）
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


# kyoto_raw.txt を読み込んで全ブースの表(df)を作る
def load_kyoto_booths(filepath="kyoto_raw.txt"):
    rows = []
    if not os.path.exists(filepath):
        # 万が一ファイルが無い場合のダミーデータ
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
            rows.append({
                "floor": floor,
                "id": booth_id,
                "name": name,
                "genre": genre,
                "x": x,
                "y": y,
            })
    loaded_df = pd.DataFrame(rows)
    loaded_df["main_genre"] = loaded_df["genre"].str.split("|").str[0]
    return loaded_df

df = load_kyoto_booths()


# 公式APIから検索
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
            merged[bid] = {
                "floor": floor,
                "id": bid,
                "name": entry["name"],
                "genre": cat,
                "x": x,
                "y": y,
            }

    result_list = list(merged.values())
    search_cache[keyword] = result_list
    return result_list


# ③ SVG地図の生成（公式図面準拠・縦長）
def create_svg_map(target_floor, keyword=""):
    venue = VENUE_MAPS[target_floor]
    floor_df = df[df["floor"] == target_floor].copy()
    if keyword:
        floor_df["hit"] = floor_df["name"].str.contains(keyword, na=False)
    else:
        floor_df["hit"] = True

    parts = [
        '<svg viewBox="0 0 100 136" class="w-full h-auto select-none" style="background:#0b0e14; border-radius:14px;">',
        '<defs>',
        '  <filter id="glow" x="-40%" y="-40%" width="180%" height="180%">',
        '    <feGaussianBlur stdDeviation="0.6" result="blur"/>',
        '    <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>',
        '  </filter>',
        '</defs>',
        # 1. 展示場の外枠（縦長・角丸ネオン）
        f'<rect x="12" y="3" width="70" height="129" rx="2.5" fill="{MAP_COLORS["hall_fill"]}" stroke="{MAP_COLORS["hall_line"]}" stroke-width="0.5" filter="url(#glow)"/>',
        # 中央通路のうっすらしたガイド線
        '<line x1="46.5" y1="5" x2="46.5" y2="100" stroke="#1e293b" stroke-width="0.4" stroke-dasharray="1.5,1.5"/>',
    ]

    # 2. 列ラベル（A〜L / あ〜す）と柱マーク
    for b, by in venue["block_y"].items():
        # 左ブロックと右ブロックの中央に列文字をうっすら表示
        if not (target_floor == "3F" and b in ("し", "す")):
            parts.append(f'<text x="29.5" y="{by + 1.0:.1f}" text-anchor="middle" font-size="3.0" font-weight="bold" fill="{MAP_COLORS["aisle_text"]}">{b}</text>')
        parts.append(f'<text x="63.5" y="{by + 1.0:.1f}" text-anchor="middle" font-size="3.0" font-weight="bold" fill="{MAP_COLORS["aisle_text"]}">{b}</text>')

        # 1FのD・H・L列にある柱（●）
        if b in venue["pillars"]:
            for px in (18, 35, 58, 75):
                parts.append(f'<circle cx="{px}" cy="{by:.1f}" r="0.9" fill="#334155"/>')

    # 3. 施設（WC・エスカレーター・本部・試し読み・待機スペースなど）
    for fac in venue["facilities"]:
        is_sp = fac.get("special", False)
        fill = MAP_COLORS["special_fill"] if is_sp else MAP_COLORS["facility_fill"]
        stroke = MAP_COLORS["special_line"] if is_sp else MAP_COLORS["facility_line"]
        parts.append(
            f'<rect x="{fac["x"]}" y="{fac["y"]}" width="{fac["w"]}" height="{fac["h"]}" rx="1.2" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="0.3"/>'
        )
        parts.append(
            f'<text x="{fac["x"] + fac["w"]/2}" y="{fac["y"] + fac["h"]/2 + 0.9}" '
            f'text-anchor="middle" font-size="2.3" fill="{MAP_COLORS["facility_text"]}">{fac["label"]}</text>'
        )

    # 4. 角丸ネオンブース本体
    for _, row in floor_df.iterrows():
        bid = row["id"]
        is_pin = bid in pinned_ids
        hit = row["hit"]
        color = "#fee440" if is_pin else (GENRE_COLORS.get(row["main_genre"], "#6c7a89") if hit else "#253047")
        fill_op = "0.35" if is_pin else ("0.22" if hit else "0.08")
        glow = 'filter="url(#glow)"' if (is_pin or hit) else ""
        sx = row["x"] - 0.85
        sy = row["y"] - 0.85

        parts.append(
            f'<rect x="{sx:.2f}" y="{sy:.2f}" width="1.7" height="1.7" rx="0.35" '
            f'fill="{color}" fill-opacity="{fill_op}" stroke="{color}" stroke-width="{"0.35" if is_pin else "0.22"}" '
            f'{glow} style="cursor:pointer" onclick="emitEvent(\'booth_click\', \'{bid}\')">'
            f'<title>{bid} {row["name"]}</title></rect>'
        )
        if is_pin:
            parts.append(f'<text x="{row["x"]:.2f}" y="{row["y"] + 0.7:.2f}" text-anchor="middle" font-size="2.2" fill="#fee440" pointer-events="none">★</text>')

    parts.append('</svg>')
    return "\n".join(parts)


# ④ 画面UI
ui.dark_mode().enable()
ui.query("body").style("background-color: #0b0e14; color: #f1f5f9;")
ui.query(".nicegui-content").classes("max-w-md mx-auto px-3 py-4 gap-3")

ui.add_head_html('''
<style>
.neon-toggle {
    background: #161d2b;
    border: 1px solid #263147;
    border-radius: 9999px;
    padding: 3px;
}
.neon-toggle .q-btn {
    border-radius: 9999px !important;
    color: #94a3b8 !important;
    font-weight: 600;
}
.neon-toggle .q-btn[aria-pressed="true"] {
    background: rgba(0, 245, 212, 0.14) !important;
    color: #ffffff !important;
    border: 1.5px solid #00f5d4 !important;
    box-shadow: 0 0 12px rgba(0, 245, 212, 0.45);
}
@keyframes float-chara {
    0%, 100% { transform: translateY(0px); }
    50%      { transform: translateY(-8px); }
}
.chara-float {
    animation: float-chara 2.6s ease-in-out infinite;
    cursor: pointer;
    transition: transform 0.15s;
}
.chara-float:active {
    transform: scale(0.9);
}
</style>
''')

with ui.column().classes("w-full items-center gap-0 pt-1"):
    ui.label("文フリ京都11 地図アプリ").classes("text-xl font-bold tracking-wide text-slate-100")
    ui.label("みやこめっせ 1F・3F").classes("text-xs text-slate-400")

def update_map():
    map_view.set_content(create_svg_map(floor_toggle.value, ""))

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

floor_toggle = ui.toggle(
    {"1F": "1F 第二展示場", "3F": "3F 第三展示場"},
    value="1F",
    on_change=update_map
).classes("w-full neon-toggle").props("spread no-caps unelevated")

with ui.row().classes("w-full items-center bg-[#161d2b] border border-[#2c3a54] rounded-full px-4 py-1"):
    search_input = ui.input(placeholder="サークル名・キーワードで検索").props("borderless dense dark").classes("flex-grow text-sm")
    search_input.on("keydown.enter", run_api_search)
    ui.button(icon="search", on_click=run_api_search).props("flat round dense color=cyan-3")

map_view = ui.html(create_svg_map("1F", ""), sanitize=False).classes("w-full")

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
    detail_genre = ui.label("").classes(
        "text-xs px-3 py-0.5 rounded-full bg-[#ff2a85]/15 border border-[#ff2a85] text-[#ff7ab6] w-fit"
    )
    detail_genre.set_visibility(False)

    with ui.row().classes("w-full items-center justify-between no-wrap gap-3 pt-1"):
        with ui.row().classes("items-center gap-3 no-wrap"):
            detail_cover = ui.image("").classes("w-12 h-16 rounded-md object-cover bg-[#0b0e14] shrink-0")
            detail_cover.set_visibility(False)
            with ui.column().classes("gap-0"):
                detail_work = ui.label("").classes("text-xs text-slate-200 font-medium")
                detail_price = ui.label("").classes("text-xs text-slate-400")

        pin_btn = ui.button("☆ ピン止め", on_click=lambda: toggle_pin()).props("no-caps unelevated").classes(
            "rounded-full text-xs font-bold px-3 py-1 shrink-0"
        )
        pin_btn.set_visibility(False)

def refresh_pin_button():
    bid = selected_booth["id"]
    if not bid:
        pin_btn.set_visibility(False)
        return
    pin_btn.set_visibility(True)
    if bid in pinned_ids:
        pin_btn.set_text(f"★ ピン止め中 ({bid.split('〜')[0]})")
        pin_btn.style("background: rgba(254, 228, 64, 0.18); color: #fee440; border: 1.5px solid #fee440; box-shadow: 0 0 10px rgba(254, 228, 64, 0.35);")
    else:
        pin_btn.set_text(f"☆ ピン止め ({bid.split('〜')[0]})")
        pin_btn.style("background: #1e293b; color: #cbd5e1; border: 1px solid #475569; box-shadow: none;")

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
    refresh_pin_button()
    update_map()

def on_booth_click(e):
    bid = e.args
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

ui.on("booth_click", on_booth_click)

# --- 画面右下の案内キャラ＆吹き出し ---
chara_lines = [
    "気になるブース、★でピン止めしよ♪",
    "1Fと3F、上のタブで切り替えられるよ！",
    "検索バーから好きなジャンル探してみよっか",
    "みやこめっせ広いから迷わんようにね〜",
]
line_idx = {"i": 0}

def on_chara_tap():
    line_idx["i"] = (line_idx["i"] + 1) % len(chara_lines)
    chara_speech.set_text(chara_lines[line_idx["i"]])

with ui.column().classes("fixed bottom-3 right-3 z-50 items-end gap-1 pointer-events-none"):
    chara_speech = ui.label(chara_lines[0]).classes(
        "bg-[#161d2b]/95 border border-[#00f5d4]/60 text-slate-100 text-xs "
        "px-3 py-1.5 rounded-2xl rounded-br-sm shadow-lg max-w-[180px]"
    )
    chara_img = ui.image("chara.png").on("click", on_chara_tap).classes(
        "w-24 h-24 object-contain chara-float pointer-events-auto drop-shadow-lg"
    )

ui.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), reload=False, show=False)
