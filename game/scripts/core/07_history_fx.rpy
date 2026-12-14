## 07_history_fx.rpy - 历史记录页：过场时间、音效、滚动规则
##
## 规则（都是可调的，常量在最上面）：
##   · 唤出（↑ / 上滚轮）：书本摩擦声响起的同时开始淡入，淡入时长 == 音效时长
##   · 退出（右键 / 空格 / ESC）：瞬间切回游戏，不淡出 + 一声"咔"
##   · 已经滚到最下方时继续"往下"（↓ / 下滚轮 / PgDn）：同样直接回到游戏
##   · 历史页中每次鼠标滚轮事件立即播放一声；键盘、内容拖动和滚动条拖动静音。
##
## 音效全部走 sfx 混音通道，受设置里的"音效音量"控制。

## 历史页用到的音效
## 原素材 audio/sfx/sfx_page_turn.ogg 解码后前 40ms 是完全静音、40-140ms 只有
## 满量程 1%-9% 的能量（峰值在 308ms），所以"按键到听见"那一百多毫秒是素材自带的。
## 用 test/tools/trim_sfx.py 剪掉前 100ms 并把起手抬 2.2 倍，另存为 *_trim.wav：
## 现在 0.9ms 就出声、20ms 达到可闻，全长 0.6247s（淡入时长跟着它走）。
define HIST_SFX_OPEN = "audio/sfx/sfx_page_turn_trim.wav"
define HIST_SFX_TICK = "audio/sfx/blip_default.ogg"        # 打字机拨片
define HIST_SFX_CLOSE = "audio/sfx/ui_history_close.wav"   # "咔"（tools/gen_ui_sfx.py 生成）

## 唤出淡入时长：None = 自动等于书本音效的实际长度（两者同时开始、同时结束）。
## 想强制指定就写成秒数，例如 0.45。
define HIST_ENTER_DISSOLVE = None

## 读不出音效长度时的兜底值（秒）
define HIST_ENTER_DISSOLVE_FALLBACK = 0.7

## 滚动音效的增益：1.0 = 原始音量，越大越明显（历史页期间背景音乐会被压到
## HIST_DUCK_VOLUME，所以两者叠加后这一声是很清楚的）
define HIST_TICK_VOLUME = 3

## 滚动音效使用单独的 UI 音轨，每次滚轮事件立即播放，不排队。
define HIST_TICK_CHANNEL = "ui_tick_0"

## 唤出（书本声）的增益：1.0 = 原始音量。翻页声本身偏响，压到 0.6 左右更不抢戏
define HIST_OPEN_VOLUME = 0.6

init -1 python:

    import struct
    import time
    import uuid

    _hist_last_cached_entry = [None]

    def hist_cache_entry(entry):
        """把刚产生的对白历史条目放进当前章节的历史页缓存。"""

        ## 同一个 HistoryEntry 如果因脚本重载导致回调重复注册，只缓存一次。
        if _hist_last_cached_entry[0] is entry:
            return
        _hist_last_cached_entry[0] = entry

        ## 兼容更新前的存档：首次在旧存档继续推进时，从当前章开始建立缓存。
        if store.hist_page_chapter != store.current_chapter:
            store.hist_page_cache = []
            store.hist_page_chapter = store.current_chapter
            store.hist_page_cache_version = 2

        if getattr(store, "hist_page_cache_version", 0) < 2:
            hist_normalize_cache()

        source_token = getattr(entry, "_hist_page_token", None)
        if source_token is None:
            source_token = uuid.uuid4().hex
            entry._hist_page_token = source_token

        if (store.hist_page_cache
                and isinstance(store.hist_page_cache[-1], dict)
                and store.hist_page_cache[-1].get("source_token") == source_token):
            return

        ## Ren'Py 在 extend / 当前对白替换时会先从原生历史中移除上一条。
        ## 用条目令牌同步这个移除，避免缓存把半句和完整句都留着。
        live_tokens = {
            getattr(item, "_hist_page_token", None)
            for item in getattr(store, "_history_list", [])
        }
        while store.hist_page_cache:
            last = store.hist_page_cache[-1]
            last_token = (last.get("source_token")
                          if isinstance(last, dict)
                          else getattr(last, "_hist_page_token", None))
            if last_token is None or last_token in live_tokens:
                break
            store.hist_page_cache.pop()

        store.hist_page_cache.append(
            hist_make_entry(entry.who, entry.what, source_token)
        )

    def hist_make_entry(who, what, source_token=None):
        """缓存已处理的显示文本，避免打开历史页时再解析 Ren'Py 标签。"""

        try:
            display_what = renpy.filter_text_tags(
                what or "", allow=gui.history_allow_tags
            )
        except Exception:
            display_what = what or ""

        return {
            "who": who or "旁白",
            "display_what": display_what,
            "source_token": source_token,
        }

    ## 保留其他回调，并清掉脚本重载前留下的同名旧函数，确保只注册一次。
    config.history_callbacks[:] = [
        callback for callback in config.history_callbacks
        if getattr(callback, "__name__", None) != "hist_cache_entry"
    ]
    config.history_callbacks.append(hist_cache_entry)

    ## ---- 音效长度 ---------------------------------------------------------
    ## 淡入要跟音效等长，所以直接读文件头算时长。
    ## 支持 wav（RIFF，读 data 块大小）、ogg/Opus（granule 固定按 48kHz）、
    ## ogg/Vorbis（读头里的采样率）。

    _hist_open_len = []

    def audio_file_length(path):
        """返回音效文件时长（秒），读不出来返回 None。"""

        try:
            f = renpy.open_file(path)
            if f is None:
                return None
            data = f.read()
            f.close()
        except Exception:
            return None

        ## ---- wav ----
        if data[:4] == b"RIFF" and data[8:12] == b"WAVE":

            pos = 12
            rate = 0
            block = 0

            while pos + 8 <= len(data):

                cid = data[pos:pos + 4]
                size = struct.unpack("<I", data[pos + 4:pos + 8])[0]
                body = pos + 8

                if cid == b"fmt " and body + 14 <= len(data):
                    rate = struct.unpack("<I", data[body + 4:body + 8])[0]
                    block = struct.unpack("<H", data[body + 12:body + 14])[0]
                elif cid == b"data":
                    if rate > 0 and block > 0:
                        return size / float(rate * block)
                    return None

                pos = body + size + (size & 1)

            return None

        ## ---- ogg ----
        pos = data.rfind(b"OggS")
        if pos < 0 or pos + 14 > len(data):
            return None

        granule = struct.unpack("<q", data[pos + 6:pos + 14])[0]
        if granule <= 0:
            return None

        if data.find(b"OpusHead") >= 0:
            rate = 48000
        else:
            v = data.find(b"\x01vorbis")
            if v < 0 or v + 16 > len(data):
                return None
            rate = struct.unpack("<I", data[v + 12:v + 16])[0]
            if rate <= 0:
                return None

        return granule / float(rate)

    def hist_open_dissolve():
        """唤出淡入时长：优先用手动值，否则等于书本音效时长。"""

        if HIST_ENTER_DISSOLVE is not None:
            return HIST_ENTER_DISSOLVE

        if _hist_open_len:
            return _hist_open_len[0]

        length = audio_file_length(HIST_SFX_OPEN) or HIST_ENTER_DISSOLVE_FALLBACK
        _hist_open_len.append(length)
        return length

    def hist_enter_time_warp(complete):
        """
        淡入曲线（总时长不变，只改透明度上升的节奏）。

        默认的线性淡入，前 0.2 秒面板还只有两三成不透明，看上去像"声音先响、
        页面后出现"。这里把透明度往前压：音效刚起的头几十毫秒，页面就已经明显
        在浮现了，后面慢慢收尾到全不透明。
        """

        return 1.0 - pow(1.0 - complete, 5.0)

    ## ---- 音效 ------------------------------------------------------------

    ## 本次打开是否已经响过书本声（防止界面重建时重复播放）
    _hist_open_played = [False]

    ## 是不是走 OpenHistory 进来的（是的话声音交给转场的第一帧去播，
    ## 因为页面第一帧可能要排版好几百条历史，慢的时候要几百毫秒）
    _hist_enter_active = [False]

    def hist_stop_ticks():
        """离开历史页时停止当前滚动音效。"""

        renpy.sound.stop(channel=HIST_TICK_CHANNEL)

    def hist_reset_open():
        """下一次显示历史页时要重新播放书本声。"""
        _hist_open_played[0] = False
        _hist_enter_active[0] = False
        hist_page_begin()

    def hist_play_open():
        """
        书本摩擦声，只响一次。

        调用点有三处，谁先到谁响：
          · OpenHistory（按 ↑ / 上滚轮 / 点"日志"的那一刻，最早）
          · HistEnterDissolve.render（第一帧画完，兜底）
          · hist_on_show（从设置/保存的侧栏进历史页时）
        """

        if _hist_open_played[0]:
            return False

        _hist_open_played[0] = True
        _hist_enter_active[0] = False
        renpy.sound.play(HIST_SFX_OPEN, channel="sound",
                         relative_volume=HIST_OPEN_VOLUME)
        return True

    def hist_on_show():
        """
        历史页被显示出来。

        从快捷菜单/设置里进历史页时没有专用转场，就在这里直接响；
        从 OpenHistory 进来时声音在按键那一刻已经响了，这里只是兜底。
        """

        if _hist_open_played[0]:
            return

        if _hist_enter_active[0]:
            hist_play_open()
            return

        ## 从菜单侧栏进来的：没有专用转场，也没人调 hist_reset_open()，
        ## 在这里把分页状态收回到"最新的几十条、停在底部"。
        hist_page_begin()

        hist_play_open()

    ## ---- 唤出转场 --------------------------------------------------------

    import renpy.display.transition as _hist_transition

    class HistEnterDissolve(_hist_transition.Dissolve):
        """
        历史页的淡入转场。

        声音现在在 OpenHistory 里、按键那一刻就播；这里保留一次兜底，
        免得哪条路径没经过 OpenHistory 时静音。
        """

        def render(self, width, height, st, at):

            rv = super(HistEnterDissolve, self).render(width, height, st, at)

            hist_play_open()

            return rv

    class HistEnterTransition(object):
        """
        config.enter_transition 用的转场工厂。

        引擎会以 `(old_widget=..., new_widget=...)` 调用它并期望拿回一个 displayable
        （和 `Dissolve(...)` 返回的东西是同一种），所以这里只是一个可调用的壳。
        """

        def __call__(self, old_widget, new_widget):
            return HistEnterDissolve(
                hist_open_dissolve(),
                old_widget=old_widget,
                new_widget=new_widget,
                time_warp=hist_enter_time_warp,
            )

    def hist_play_tick():
        """立即播放一声鼠标滚轮音效，不排队。"""

        renpy.sound.play(
            HIST_SFX_TICK,
            channel=HIST_TICK_CHANNEL,
            relative_volume=HIST_TICK_VOLUME,
        )
        return True

    def hist_tick(value):
        """
        历史页滚动位置变化时同步滚动条，并在到顶时追加更早文本。

        滚到顶端还继续往上时，顺手把更早的历史追加进来（拖动滚动条也走这里）。
        """

        ## 追加旧条目时的自动补偿不应触发滚动音效；玩家手动操作则取消动画。
        if _hist_scroll_anim_active[0]:
            if _hist_scroll_anim_writing[0]:
                return
            _hist_scroll_anim_active[0] = False
            _hist_scroll_anim_ready[0] = False
            hist_bar_sync()
        else:
            hist_bar_sync()

        ## 新分页内容刚插入时，viewport 可能会先校正一次范围；那不是玩家滚动。
        if _hist_pending_comp[0]:
            return

        _hist_bottom_on_ranged[0] = False

        if value <= 0.5:
            hist_page_more()

    ## ---- 背景音乐闪避 ----------------------------------------------------
    ## 滚动音效是一声很短、很轻的打字机拨片，BGM 一起响就被盖住了。
    ## 所以历史页开着的时候把背景音乐往下压，退出历史页再恢复：
    ## 这里改的是通道音量（set_volume），不是混音器音量，所以玩家在设置里
    ## 调的音量比例保持不变，只是历史页期间额外乘一个系数。

    ## 历史页开着时要压下去的音轨（sfx 层的滚轴音效通道不在此列）
    HIST_DUCK_CHANNELS = ("music", "bgs", "psycho")

    ## 压到原来的多少（0.2 ≈ -14dB），想更狠就写 0.1
    HIST_DUCK_VOLUME = 0.2

    ## 压下去 / 恢复各用多少秒渐变，避免声音"啪"地跳一下
    HIST_DUCK_DELAY = 0.2
    HIST_UNDUCK_DELAY = 0.35

    ## 记录"现在是否处在压低状态"。历史页没开、也没压过的时候，回调什么都不做
    ## （引擎自己有一套"有人说话时压低音乐"的逻辑，别去和它打架）
    _hist_ducked = [False]

    ## 压下去之前的音量，退出历史页时还原成它（而不是硬写回 1.0）
    _hist_duck_saved = {}

    def _hist_channel_volume(channel):
        """读通道当前的（乘在混音器之上的）音量，读不到返回 None。"""

        try:
            return renpy.audio.audio.get_channel(channel).context.secondary_volume
        except Exception:
            return None

    def hist_duck_update():
        """
        每次交互开始时对齐一次：历史页 / 临时设置菜单开着就压背景，关着就恢复。

        用轮询而不是"进/出各调一次"，是因为历史页有好几个退出路径
        （右键/空格/ESC、贴底继续往下、从菜单侧栏点返回），
        只要页面消失，下一次交互就会自动把音量还回去。
        """

        shown = (renpy.get_screen("history") is not None
                 or renpy.get_screen("ui_game_menu") is not None)

        ## 页面没开、也不是我们压下去的：不碰音量
        if not shown and not _hist_ducked[0]:
            return

        for channel in HIST_DUCK_CHANNELS:

            current = _hist_channel_volume(channel)

            if shown:

                target = HIST_DUCK_VOLUME
                delay = HIST_DUCK_DELAY

                ## 已经压着了（同一个历史页会话里的后续交互）：不重复设置
                if current is not None and abs(current - target) < 0.002:
                    continue

                ## 只记第一次压之前的音量（之后 current 是我们自己压过的值）
                if channel not in _hist_duck_saved:
                    _hist_duck_saved[channel] = 1.0 if current is None else current

            else:

                target = _hist_duck_saved.pop(channel, 1.0)
                delay = HIST_UNDUCK_DELAY

                if current is not None and abs(current - target) < 0.002:
                    continue

            renpy.music.set_volume(target, delay, channel=channel)

        _hist_ducked[0] = shown

    if hist_duck_update not in config.interact_callbacks:
        config.interact_callbacks.append(hist_duck_update)

    ## ---- 增量渲染 --------------------------------------------------------

    ## 历史页一次只排这么多条（从本章最新的一句往前数）。首帧只排
    ## HIST_LOAD_FIRST，玩家往上翻到顶了再追加 HIST_LOAD_MORE 条。
    ## 为什么：viewport 里的 vbox 会把每条历史都建成 text 显示对象，条数越多
    ## 首帧排版越慢；而玩家进历史页总是先看最近的几句，所以没必要一上来就把
    ## 几百条全排出来（那会把唤出历史页的第一帧拖长）。
    HIST_LOAD_FIRST = 15
    HIST_LOAD_MORE = 15
    HIST_VIEWPORT_PAGE = 796

    ## 当前渲染了多少条（从末尾往前数）
    _hist_loaded = [HIST_LOAD_FIRST]

    ## 刚追加了条目、但还没拿到新内容的像素高度：等 viewport 报出新 range 再补偿
    _hist_pending_comp = [False]
    _hist_range_before = [0.0]

    ## 新增旧记录后，快速平滑地补偿滚动距离，保持原来看到的那条记录在视口内。
    HIST_SCROLL_COMP_TIME = 0.16
    _hist_scroll_anim_active = [False]
    _hist_scroll_anim_ready = [False]
    _hist_scroll_anim_writing = [False]
    _hist_scroll_anim_from = [0.0]
    _hist_scroll_anim_to = [0.0]
    _hist_scroll_anim_range_from = [0.0]
    _hist_scroll_anim_range_to = [0.0]
    _hist_scroll_anim_bar_from = [0.0]
    _hist_scroll_anim_bar_to = [0.0]
    _hist_scroll_anim_started = [0.0]
    _hist_bottom_on_ranged = [False]

    def hist_scroll_anim_running():
        return _hist_scroll_anim_active[0]

    def hist_scroll_anim_tick():
        """推进分页补偿动画；手动滚动时由 hist_tick 取消。"""

        if not _hist_scroll_anim_active[0]:
            ## 动画被用户打断后，重建屏幕以移除重复计时器。
            renpy.restart_interaction()
            return

        if not _hist_scroll_anim_ready[0]:
            return

        elapsed = max(time.monotonic() - _hist_scroll_anim_started[0], 0.0)
        progress = min(elapsed / HIST_SCROLL_COMP_TIME, 1.0)
        eased = 1.0 - pow(1.0 - progress, 3.0)
        value = (_hist_scroll_anim_from[0]
                 + (_hist_scroll_anim_to[0] - _hist_scroll_anim_from[0]) * eased)
        visual_range = (_hist_scroll_anim_range_from[0]
                        + (_hist_scroll_anim_range_to[0]
                           - _hist_scroll_anim_range_from[0]) * eased)
        visual_value = (_hist_scroll_anim_bar_from[0]
                        + (_hist_scroll_anim_bar_to[0]
                           - _hist_scroll_anim_bar_from[0]) * eased)

        _hist_scroll_anim_writing[0] = True
        hist_yadj.change(value)
        hist_bar_adj._range = visual_range
        hist_bar_adj._page = HIST_VIEWPORT_PAGE
        hist_bar_adj._value = visual_value
        hist_bar_adj.update()

        if progress >= 1.0:
            hist_yadj.change(_hist_scroll_anim_to[0])
            _hist_scroll_anim_active[0] = False
            _hist_scroll_anim_ready[0] = False
            hist_bar_sync()
            ## 动画结束后移除屏幕上的重复计时器。
            renpy.restart_interaction()

        _hist_scroll_anim_writing[0] = False

    def hist_page_entries():
        """这一屏要渲染的历史条目：本章缓存中最新的 _hist_loaded 条。"""

        count = max(_hist_loaded[0], 0)
        if count == 0:
            return []

        ## 旧存档里可能保存的是 Ren'Py HistoryEntry；只迁移当前正在显示的一页。
        start = max(len(store.hist_page_cache) - count, 0)
        for i in range(start, len(store.hist_page_cache)):
            entry = store.hist_page_cache[i]
            if isinstance(entry, dict) and "display_what" in entry:
                continue

            store.hist_page_cache[i] = hist_make_entry(
                getattr(entry, "who", None), getattr(entry, "what", "")
            )

        return store.hist_page_cache[start:]

    _hist_bar_syncing = [False]

    def hist_bar_sync():
        """让显示用滚动条追上 viewport，避免两边的回调互相触发。"""

        if _hist_bar_syncing[0]:
            return

        _hist_bar_syncing[0] = True
        hist_bar_adj._range = max(hist_yadj.range, 0.0)
        hist_bar_adj._page = HIST_VIEWPORT_PAGE
        hist_bar_adj._value = min(max(hist_yadj.value, 0.0), hist_yadj.range)
        hist_bar_adj.update()
        _hist_bar_syncing[0] = False

    def hist_bar_changed(value):
        """把独立滚动条的拖动位置映射回历史文本 viewport。"""

        if _hist_bar_syncing[0]:
            return

        if _hist_scroll_anim_active[0]:
            _hist_scroll_anim_active[0] = False
            _hist_scroll_anim_ready[0] = False

        visual_range = max(hist_bar_adj.range, 1.0)
        fraction = min(max(value / visual_range, 0.0), 1.0)
        hist_yadj.change(fraction * hist_yadj.range)

    def hist_chapter_begin():
        """章节开头清空历史页缓存，并准备从本章第一条对白开始记录。"""

        store.hist_page_cache = []
        store.hist_page_chapter = store.current_chapter
        store.hist_page_cache_version = 2
        _hist_loaded[0] = 0
        _hist_pending_comp[0] = False
        _hist_scroll_anim_active[0] = False
        _hist_scroll_anim_ready[0] = False
        _hist_bottom_on_ranged[0] = False
        hist_stop_ticks()
        hist_yadj._value = 1e9

    def hist_normalize_cache():
        """迁移旧缓存，清理重复回调记录，并与 Ren'Py 原生历史对齐。"""

        cleaned = []
        previous = None

        for entry in store.hist_page_cache:
            if isinstance(entry, dict) and "display_what" in entry:
                normalized = entry
            else:
                source_token = getattr(entry, "_hist_page_token", None)
                if source_token is None:
                    source_token = uuid.uuid4().hex
                    try:
                        entry._hist_page_token = source_token
                    except Exception:
                        pass
                normalized = hist_make_entry(
                    getattr(entry, "who", None), getattr(entry, "what", ""),
                    source_token,
                )

            key = (normalized.get("who"), normalized.get("display_what"))
            if key != previous:
                cleaned.append(normalized)
            previous = key

        native = []
        for item in getattr(store, "_history_list", []):
            token = getattr(item, "_hist_page_token", None)
            if token is None:
                token = uuid.uuid4().hex
                try:
                    item._hist_page_token = token
                except Exception:
                    pass
            native.append(hist_make_entry(item.who, item.what, token))

        ## 从末尾对应，删除旧版 extend 缓存里被原生历史替换掉的半句。
        matched = []
        ci = len(cleaned) - 1
        ni = len(native) - 1

        while ci >= 0 and ni >= 0:
            cached = cleaned[ci]
            actual = native[ni]
            cached_key = (cached.get("who"), cached.get("display_what"))
            actual_key = (actual.get("who"), actual.get("display_what"))

            if cached_key == actual_key:
                cached["source_token"] = actual["source_token"]
                matched.append(actual)
                ci -= 1

                ## 同一扩展句前面的片段不是独立历史；若原生列表也有该句则保留。
                while ci >= 0:
                    earlier = cleaned[ci]
                    earlier_text = earlier.get("display_what") or ""
                    actual_text = actual.get("display_what") or ""
                    earlier_key = (earlier.get("who"), earlier_text)
                    previous_actual = native[ni - 1] if ni > 0 else None
                    if (earlier.get("who") != actual.get("who")
                            or not earlier_text
                            or earlier_text == actual_text
                            or not actual_text.startswith(earlier_text)
                            or (previous_actual is not None
                                and earlier_key == (
                                    previous_actual.get("who"),
                                    previous_actual.get("display_what")
                                ))):
                        break
                    ci -= 1

                ni -= 1

            elif (cached.get("who") == actual.get("who")
                  and (actual.get("display_what") or "").startswith(
                      cached.get("display_what") or "\x00"
                  )):
                ## 匹配到 extend 的旧片段；原生完整句仍留在 ni 等待匹配。
                ci -= 1

            else:
                break

        store.hist_page_cache = cleaned[:ci + 1] + list(reversed(matched))
        store.hist_page_cache_version = 2

    def hist_page_begin():
        """新开一次历史页：显示本章最近 15 条并停在最底部。"""

        hist_stop_ticks()

        if getattr(store, "hist_page_cache_version", 0) < 2:
            hist_normalize_cache()

        _hist_loaded[0] = min(HIST_LOAD_FIRST, len(store.hist_page_cache))
        _hist_pending_comp[0] = False
        _hist_scroll_anim_active[0] = False
        _hist_scroll_anim_ready[0] = False
        _hist_bottom_on_ranged[0] = True

        ## 先给一个远超内容高度的值，viewport 读 value 时会自己钳到 range 上，
        ## 于是第一帧就停在最底部（不依赖 yinitial，屏幕重建也不会被拉回顶部）。
        hist_yadj._value = 1e9
        hist_yadj.update()

    def hist_page_more():
        """往上翻到头了：再放一段更早的历史进来。"""

        if _hist_pending_comp[0]:
            return False

        total = len(store.hist_page_cache)

        if _hist_loaded[0] >= total:
            return False

        _hist_bottom_on_ranged[0] = False
        _hist_range_before[0] = hist_yadj.range
        _hist_pending_comp[0] = True
        _hist_loaded[0] = min(total, _hist_loaded[0] + HIST_LOAD_MORE)
        ## 提前让重建后的屏幕挂上计时器；新内容的高度稍后由 ranged 回调给出。
        _hist_scroll_anim_active[0] = True
        _hist_scroll_anim_ready[0] = False

        ## 重新走一遍屏幕，让 hist_page_entries() 的返回值生效
        renpy.restart_interaction()
        return True

    def hist_page_ranged(adj):
        """
        viewport 算出新的 range 时被调用（由 yadjustment 的 ranged 参数转发）。

        追加条目之后内容变高了 H 像素，把滚动值在短时间内平滑推高 H 像素，
        让原本在视口顶部附近的那条记录顺畅地接回原位。
        """

        if not _hist_pending_comp[0] and _hist_bottom_on_ranged[0]:
            _hist_bottom_on_ranged[0] = False
            adj._value = adj.range
            adj.update()
            hist_bar_sync()
            return

        if not _hist_pending_comp[0]:
            if not _hist_scroll_anim_active[0]:
                hist_bar_sync()
            return

        _hist_pending_comp[0] = False

        added = max(adj.range - _hist_range_before[0], 0.0)
        if added <= 0.0:
            _hist_scroll_anim_active[0] = False
            _hist_scroll_anim_ready[0] = False
            hist_bar_sync()
            return

        _hist_scroll_anim_from[0] = adj.value
        _hist_scroll_anim_to[0] = min(adj.value + added, adj.range)
        _hist_scroll_anim_range_from[0] = hist_bar_adj.range
        _hist_scroll_anim_range_to[0] = adj.range
        _hist_scroll_anim_bar_from[0] = hist_bar_adj.value
        _hist_scroll_anim_bar_to[0] = _hist_scroll_anim_to[0]
        _hist_scroll_anim_started[0] = time.monotonic()
        _hist_scroll_anim_ready[0] = True

    ## 全局唯一的滚动值对象。放在这里（而不是屏幕里的 default），是因为
    ## 加载更早的历史要重建屏幕，屏幕重建不该把滚动位置或滚动条重置掉。
    hist_yadj = renpy.display.behavior.Adjustment(
        1,
        0,
        changed=hist_tick,
        ranged=hist_page_ranged,
    )

    ## 独立显示滚动条可在分页时平滑改变滑块长度；viewport 仍使用 hist_yadj。
    hist_bar_adj = renpy.display.behavior.Adjustment(
        1,
        0,
        changed=hist_bar_changed,
    )
    hist_vbar = renpy.display.behavior.Bar(
        adjustment=hist_bar_adj,
        style="ui_hist_vbar",
        vertical=True,
        width=10,
        height=796,
    )

    ## ---- 动作 ------------------------------------------------------------

    class OpenHistory(Action):
        """
        唤出历史记录页。

        页面本身由屏幕里的 ATL 从右侧滑出（见 10_ui_menu.rpy 的 ui_right_slide），
        这里只负责：按键那一刻就响书本声 + 把进出菜单的全局转场关掉，
        免得淡入淡出跟滑动动画叠在一起。
        """

        def __init__(self, screen="history"):
            self.screen = screen

        def __call__(self):

            hist_reset_open()
            _hist_enter_active[0] = True

            ## 按键/点击的瞬间就响，不等转场、不等第一帧画完
            hist_play_open()

            old_enter = config.enter_transition
            old_exit = config.exit_transition

            config.enter_transition = None
            config.exit_transition = None

            try:
                renpy.run(ShowMenu(self.screen))
            finally:
                config.enter_transition = old_enter
                config.exit_transition = old_exit

    class CloseHistory(Action):
        """关闭历史记录页：先一声"咔"，再瞬间回到游戏。"""

        def __call__(self):
            renpy.sound.play(HIST_SFX_CLOSE, channel="sound")
            hist_stop_ticks()
            hist_reset_open()

            ## Return() 在菜单里是靠返回 True 结束交互的，必须把返回值往上抛，
            ## 否则外面包一层 action 就会"只响音效、不退出"。
            return renpy.run(Return())

    class HistoryScroll(Action):
        """
        历史页滚动。

        `yadj`  当前历史页 viewport 的 yadjustment
        `delta` 负数向上、正数向下
        `page`  True 时按整页滚动（PgUp / PgDn），否则按一格 step

        贴到最下方（value == range）之后继续"向下"，就直接回到游戏；
        如果给了 on_close（临时菜单里的历史栏），就只收起那一栏。
        """

        def __init__(self, yadj=None, delta=-1, page=False, on_close=None,
                     wheel=False):
            self.yadj = yadj
            self.delta = delta
            self.page = page
            self.on_close = on_close
            self.wheel = wheel

        def __call__(self):

            yadj = self.yadj

            if yadj is None:
                return

            ## 已经在最下方还继续往下 → 退出（右键/空格不受此限制，随时可退）
            if self.delta > 0 and yadj.value >= yadj.range - 0.5:
                ## 同样要把返回值往上抛，菜单才会真的关掉
                if self.on_close is not None:
                    return renpy.run(self.on_close)
                return renpy.run(CloseHistory())

            ## 每个实际翻动历史页的鼠标滚轮事件只播放一次，不进入队列。
            if self.wheel:
                hist_play_tick()

        ## 已经在最上方还继续往上 → 把更早的历史追加进来。
            if self.delta < 0 and yadj.value <= 0.5 and hist_page_more():
                return

            amount = yadj.page if self.page else yadj.step
            yadj.change(yadj.value + self.delta * amount)

