## 02_defines.rpy - 角色声明、立绘映射、头像（Side Image）、传说之下拨片音效回调与转场
## 严格对标 Lemma Soft 规范与 01_renpy_basic_style_guide.md

## 立绘统一尺寸：原始 PNG 是 3000x4000，直接上屏会把整个画面撑满。
## 这里统一按高度缩放，并用 yoffset 把"顶到屏幕上沿"的构图整体压回去一点，
## 使头部不被裁掉、脚部自然落到对话框后面。
define STANDEE_H = 1420
define STANDEE_Y = 180
## 原始素材统一是 3000x4000，按高度 1000 缩放 => zoom = 1000/4000
define STANDEE_ZOOM = 0.315
## 默认站位：水平居中、顶对齐（yalign 0.0）+ 少量 yoffset。
## 缩放后人物约 0.355 * 3348 ≈ 1190 px 高：头部贴画面上沿，腹部正好落在对话框上沿，
## 腿部继续向下延伸出画面底部，不留空边。改这三个值即可整体调整取景。
define STANDEE_X = 0.5
define STANDEE_AY = 0.0
define TOMORI_STANDEE_EMOTIONS = (
    "ah", "ah2", "annoyed", "awkward", "babble", "babble2", "bitter",
    "calm", "concern", "shy", "shy2", "ehh", "hmm", "pout", "smile",
    "smile2", "pain", "pain2", "tears", "tears2", "surprised", "ramble",
    "sadaway", "sullen", "sullen2", "soft", "wtf", "hm", "lol", "lol2"
)

default _tomori_line_image_attributes = ()
default _tomori_thought_intro_sequence_done = False
default _tomori_thought_intro_active = False
default _tomori_thought_intro_completed = False

init python:
    # 传说之下风格：打字机打字时播放专属乐器拨片/杂音音效
    # 智能立绘展出：当非主视角（非高松灯第一视角）角色发言时，若场上尚未展出该角色，自动呈现立绘！

    ## 打字机状态（供 10_ui_menu.rpy 的进出菜单逻辑判断要不要接回拨片音）
    if not hasattr(store, "_blip_typing"):
        store._blip_typing = False
    if not hasattr(store, "_blip_sound"):
        store._blip_sound = None

    ## 立绘嘴型差分：每对 (闭嘴属性, 张嘴属性)，说话者切张嘴，其余立绘一律闭嘴。
    ## 只切换同一表情内部的嘴型差分；没有嘴型差分的表情保持原样（神态/情绪优先）。
    ## 注：soyo 的 smile↔normal 按闭嘴/张嘴处理（用户确认）：不说话 smile，说话 normal。
    _MOUTH_PAIRS = {
        "anon": [
            (("hosp", "03", "curious_2"), ("hosp", "03", "curious_3")),
            (("hosp", "05", "annoyed_2"), ("hosp", "05", "annoyed_1")),
            (("hosp", "07", "normal_1"), ("hosp", "07", "normal_2")),
            (("hosp", "07", "normal_1"), ("hosp", "07", "normal_3")),
        ],
        "taki": [
            (("01", "glare"), ("01", "glare_2")),
            (("01", "glare_1"), ("01", "glare_2")),
            (("02", "normal_1"), ("02", "normal_2")),
        ],
        "soyo": [
            (("01", "smile"), ("01", "normal")),
        ],
    }

    def _mouth_sync(speaker_tag=None):
        """
        按当前说话者切换场上立绘的嘴型差分。
        只用 renpy.show 替换属性：at_list 为空且 zorder=None，既保留正在运行的
        transform（聚焦/退焦、zorder 都不受影响），也不会重播 ATL。
        """
        for tag, pairs in _MOUTH_PAIRS.items():
            attrs = renpy.get_attributes(tag)
            if not attrs:
                continue
            current = frozenset(attrs)
            new = None
            for closed, opened in pairs:
                if current == frozenset(closed) or current == frozenset(opened):
                    new = opened if tag == speaker_tag else closed
                    break
            if new is None or current == frozenset(new):
                continue
            renpy.show(" ".join((tag,) + new))

    def make_blip_callback(blip_sound, mouth_tag=None):
        def _blip_cb(event, interact=True, **kwargs):
            if not interact:
                return
            if event == "show":
                store._blip_typing = True
                store._blip_sound = blip_sound
                renpy.sound.play(blip_sound, channel="blip", loop=True)
                _mouth_sync(mouth_tag)
            elif event in ("slow_done", "end"):
                store._blip_typing = False
                renpy.sound.stop(channel="blip")
                if event == "end":
                    _mouth_sync(None)
        return _blip_cb

    ## 内心旁白期间暂时收起场上已有角色立绘，并在该句结束后按原表情、站位和层级恢复。
    _TOMORI_THOUGHT_SPRITE_TAGS = frozenset((
        "tomori", "anon", "taki", "soyo", "mutsumi", "sakiko",
        "doctor", "nurse", "nurse_a", "nurse_b", "nurse_c",
        "patrol_nurse", "nurse_head", "intern_doctor", "mother", "father",
        "grandpa", "unknown", "pink_girl"
    ))
    if not hasattr(store, "_tomori_thought_hidden_standees"):
        store._tomori_thought_hidden_standees = []

    def _hide_standees_for_tomori_thought():
        if store._tomori_thought_hidden_standees:
            return

        zorders = dict(renpy.get_zorder_list("master"))
        hidden = []

        for tag in sorted(set(renpy.get_showing_tags("master")) & _TOMORI_THOUGHT_SPRITE_TAGS):
            attrs = renpy.get_attributes(tag, "master") or ()
            at_list = renpy.get_at_list(tag, "master") or []
            hidden.append((tag, attrs, at_list, zorders.get(tag, 0)))
            renpy.hide(tag, layer="master")

        store._tomori_thought_hidden_standees = hidden

    def _restore_standees_after_tomori_thought():
        hidden = store._tomori_thought_hidden_standees
        store._tomori_thought_hidden_standees = []

        if not hidden:
            return

        showing = set(renpy.get_showing_tags("master"))
        for tag, attrs, at_list, zorder in hidden:
            ## 剧本若已在内心段落间重新展示这个角色，保留新表情和新位置。
            if tag in showing:
                continue

            name = " ".join((tag,) + tuple(attrs))
            renpy.show(name, at_list=at_list, layer="master", zorder=zorder)

    def tomori_thought_callback(event, interact=True, **kwargs):
        if event == "show" and interact:
            if store._tomori_thought_intro_active:
                renpy.hide_screen("tomori_thought_intro")
                store._tomori_thought_intro_active = False
                store._tomori_thought_intro_completed = True
            _hide_standees_for_tomori_thought()

        blip_cb_tomori(event, interact=interact, **kwargs)

        if event == "end":
            store._tomori_thought_intro_completed = False
            _restore_standees_after_tomori_thought()

    def start_tomori_thought_intro(emotion):
        """Show Tomori's first thought portrait, then pause before its dialogue starts."""
        if store._tomori_thought_intro_sequence_done or renpy.warp.warping:
            return

        if emotion not in TOMORI_STANDEE_EMOTIONS:
            emotion = "calm"

        store._tomori_thought_intro_sequence_done = True
        store._tomori_thought_intro_active = True
        store._tomori_thought_intro_completed = False
        _hide_standees_for_tomori_thought()
        renpy.hide_screen("say")
        renpy.show_screen("tomori_thought_intro", emotion=emotion)
        renpy.pause(2.4, hard=True)

    class TomoriCharacter(renpy.character.ADVCharacter):
        """Capture only attributes written on this specific Tomori dialogue line."""
        def __call__(self, what, *args, **kwargs):
            attrs = renpy.game.context().say_attributes
            store._tomori_line_image_attributes = tuple(attrs or ())
            return super(TomoriCharacter, self).__call__(what, *args, **kwargs)

    blip_cb_tomori = make_blip_callback("audio/sfx/blip_tomori.ogg")
    blip_cb_anon = make_blip_callback("audio/sfx/blip_anon.ogg", "anon")
    blip_cb_soyo = make_blip_callback("audio/sfx/blip_soyo.ogg", "soyo")
    blip_cb_sakiko = make_blip_callback("audio/sfx/blip_sakiko.ogg")
    blip_cb_taki = make_blip_callback("audio/sfx/blip_default.ogg", "taki")
    blip_cb_mutsumi = make_blip_callback("audio/sfx/blip_default.ogg")
    blip_cb_doctor = make_blip_callback("audio/sfx/blip_default.ogg")
    blip_cb_nurse = make_blip_callback("audio/sfx/blip_default.ogg")
    blip_cb_default = make_blip_callback("audio/sfx/blip_default.ogg")
    # 声线是 anon 但不代表千早爱音本人（未知角色/粉发少女），不驱动 anon 立绘张嘴
    blip_cb_anon_voice = make_blip_callback("audio/sfx/blip_anon.ogg")

## 角色定义 ####################################################################

# 旁白
define narrator = Character(
    None,
    callback=blip_cb_default,
    what_color="#000000",
    what_italic=False,
    what_prefix="“",
    what_suffix="”",
    what_slow_cps=35
)

# 主要角色（绑定立绘与头像标签 image="...", 支持自动属性联动与 SideImage）
define tomori = TomoriCharacter(
    "高松灯",
    image="tomori",
    who_color="#000000",
    who_outlines=[],
    what_color="#000000",
    callback=blip_cb_tomori,
    what_prefix="“",
    what_suffix="”",
    what_slow_cps=32
)

# 高松灯的心理描写：使用无姓名的旁白栏；say 界面按 image tag 显示对应全身立绘。
define tomori_thought = TomoriCharacter(
    None,
    image="tomori",
    who_color="#000000",
    who_outlines=[],
    what_color="#000000",
    callback=tomori_thought_callback,
    what_slow_cps=32
)

define anon = Character(
    "千早爱音",
    image="anon",
    who_color="#000000",
    who_outlines=[],
    what_color="#000000",
    callback=blip_cb_anon,
    what_prefix="“",
    what_suffix="”",
    what_slow_cps=38
)

define soyo = Character(
    "长崎素世",
    image="soyo",
    who_color="#000000",
    who_outlines=[],
    what_color="#000000",
    callback=blip_cb_soyo,
    what_prefix="“",
    what_suffix="”",
    what_slow_cps=34
)

define sakiko = Character(
    "丰川祥子",
    image="sakiko",
    who_color="#000000",
    who_outlines=[],
    what_color="#000000",
    callback=blip_cb_sakiko,
    what_prefix="“",
    what_suffix="”",
    what_slow_cps=32
)

define taki = Character(
    "椎名立希",
    image="taki",
    who_color="#000000",
    who_outlines=[],
    what_color="#000000",
    callback=blip_cb_taki,
    what_prefix="“",
    what_suffix="”",
    what_slow_cps=36
)

define mutsumi = Character(
    "若叶睦",
    image="mutsumi",
    who_color="#000000",
    who_outlines=[],
    what_color="#000000",
    callback=blip_cb_mutsumi,
    what_prefix="“",
    what_suffix="”",
    what_slow_cps=30
)

# 配角与医护人员
define doctor = Character("主治医生", image="doctor", who_color="#000000", what_color="#000000", callback=blip_cb_doctor, what_prefix="“", what_suffix="”")
define nurse_a = Character("护士A", who_color="#000000", what_color="#000000", callback=blip_cb_nurse, what_prefix="“", what_suffix="”")
define nurse_b = Character("护士B", who_color="#000000", what_color="#000000", callback=blip_cb_nurse, what_prefix="“", what_suffix="”")
define nurse_c = Character("护士C", who_color="#000000", what_color="#000000", callback=blip_cb_nurse, what_prefix="“", what_suffix="”")
define nurse = Character("护士", image="nurse", who_color="#000000", what_color="#000000", callback=blip_cb_nurse, what_prefix="“", what_suffix="”")
define patrol_nurse = Character("巡房护士", image="nurse", who_color="#000000", what_color="#000000", callback=blip_cb_nurse, what_prefix="“", what_suffix="”")
define nurse_head = Character("护士长", image="nurse", who_color="#000000", what_color="#000000", callback=blip_cb_nurse, what_prefix="“", what_suffix="”")
define intern_doctor = Character("实习医生", who_color="#000000", what_color="#000000", callback=blip_cb_default, what_prefix="“", what_suffix="”")
define mother = Character("灯的母亲", who_color="#000000", what_color="#000000", callback=blip_cb_default, what_prefix="“", what_suffix="”")
define father = Character("灯的父亲", who_color="#000000", what_color="#000000", callback=blip_cb_default, what_prefix="“", what_suffix="”")
define grandpa = Character("老爷爷", who_color="#000000", what_color="#000000", callback=blip_cb_default, what_prefix="“", what_suffix="”")

# 未知角色阶段过渡
define unknown = Character("？？？", who_color="#000000", what_color="#000000", callback=blip_cb_anon_voice, what_prefix="“", what_suffix="”")
define pink_girl = Character("粉发少女", who_color="#000000", what_color="#000000", callback=blip_cb_anon_voice, what_prefix="“", what_suffix="”")

## NVL 全屏小说模式专属角色（纯黑/纯白背景，优雅留白，不显底部对话底框）
define vn_white = Character(
    None,
    kind=nvl,
    what_color="#ffffff",
    what_size=30,
    what_line_spacing=18,
    what_font=gui.text_font,
    callback=intro_snow_dialogue_callback
)

define vn_black = Character(
    None,
    kind=nvl,
    what_color="#000000",
    what_size=30,
    what_line_spacing=18,
    what_font=gui.text_font,
    callback=intro_snow_dialogue_callback
)

## 纯色背景
image bg white = Solid("#ffffff")
image bg black = Solid("#000000")

## 雪花微粒特效：细小雪花正向飘落（白）与倒转升腾（黑）
image snow_white = SnowBlossom("images/vfx/particle_snow_white.png", count=45, border=50, xspeed=(-15, 15), yspeed=(35, 80), fast=True)
image snow_black_reverse = SnowBlossom("images/vfx/particle_snow_black.png", count=45, border=50, xspeed=(-15, 15), yspeed=(-80, -35), fast=True)

## 非线性苏醒睁眼效果 (Eyelids Awakening)
transform eye_upper:
    xsize 1920 ysize 560
    xpos 0 ypos 0 yanchor 0.0
    # 第一次虚弱微睁 (基于 easings.net 的 easeInOutQuad 非线性平滑曲线)
    pause 0.2
    warp ease_in_out_quad 0.6 ypos -160
    pause 0.2
    warp ease_in_out_quad 0.4 ypos 0
    pause 0.35
    # 第二次苏醒彻底张开 (基于 easings.net 的 easeInOutCubic 曲线)
    warp ease_in_out_cubic 1.3 ypos -560

transform eye_lower:
    xsize 1920 ysize 560
    xpos 0 ypos 1080 yanchor 1.0
    # 第一次虚弱微睁
    pause 0.2
    warp ease_in_out_quad 0.6 ypos 1240
    pause 0.2
    warp ease_in_out_quad 0.4 ypos 1080
    pause 0.35
    # 第二次苏醒彻底张开
    warp ease_in_out_cubic 1.3 ypos 1640

screen eyes_opening():
    zorder 180
    add Solid("#000000") at eye_upper
    add Solid("#000000") at eye_lower

## 闭眼效果 (Eyelids Closing)：上下眼皮由两侧合拢，盖满整屏
transform eye_close_upper:
    xsize 1920 ysize 560
    xpos 0 ypos -560 yanchor 0.0
    warp ease_in_quad 0.5 ypos 0

transform eye_close_lower:
    xsize 1920 ysize 560
    xpos 0 ypos 1640 yanchor 1.0
    warp ease_in_quad 0.5 ypos 1080

screen eyes_closing():
    zorder 180
    add Solid("#000000") at eye_close_upper
    add Solid("#000000") at eye_close_lower


## 第九章唱歌段：背景压暗、歌词荧光与聚光灯
transform lyric_dim_fx:
    alpha 0.0
    linear 0.45 alpha 1.0

transform lyric_pop_in:
    function _lyric_pop_sway

## 唱歌段持续压暗背景（say 屏幕之下）
screen singing_stage():
    zorder -1
    add "ed_lyric_dim" at lyric_dim_fx

## 歌词角色专用 say 屏幕：歌词块按 (lx, ly) 为中心摆放，位置不会超出画面
screen lyric_say(who, what, lx=960, ly=540, lalign=0.5, lstyle="lyric_s1"):
    text what:
        id "what"
        style lstyle
        xanchor 0.5
        yanchor 0.5
        xpos lx
        ypos ly
        text_align lalign
        at lyric_pop_in

## 歌词基础样式：字号/字距各自在 s1~s9 覆写，描边=深色阴影+彩色荧光
style lyric_base is default:
    size 40
    line_spacing 14
    kerning 2
    color "#ffffff"
    textshader "lyric.in"
    outlines [(3, "#0a0e12d8", 0, 2), (7, "#0a0e1280", 0, 0), (12, "#9fdcff88", 0, 0), (18, "#9fdcff3a", 0, 0)]

style lyric_s1 is lyric_base:
    font "fonts/ChillHuoSong_F_Regular.otf"
    size 40
    color "#ffffff"
    kerning 2
    outlines [(3, "#0a0e12d8", 0, 2), (7, "#0a0e1280", 0, 0), (12, "#9fdcff88", 0, 0), (18, "#9fdcff3a", 0, 0)]

style lyric_s2 is lyric_base:
    font "fonts/ShangguSerif-Light.ttf"
    size 41
    color "#ffd9a8"
    kerning 3
    outlines [(3, "#14100ad8", 0, 2), (7, "#14100a80", 0, 0), (12, "#ffc27a88", 0, 0), (18, "#ffc27a3a", 0, 0)]

style lyric_s3 is lyric_base:
    font "fonts/ChillHuoSong_F_Bold.otf"
    size 38
    color "#b8ecff"
    kerning 2
    outlines [(3, "#0a0e12d8", 0, 2), (7, "#0a0e1280", 0, 0), (12, "#7fd4ff88", 0, 0), (18, "#7fd4ff3a", 0, 0)]

style lyric_s4 is lyric_base:
    font "fonts/SourceHanSerifCN-ExtraLight.otf"
    size 43
    color "#dccfff"
    kerning 4
    outlines [(3, "#0d0a16d8", 0, 2), (7, "#0d0a1680", 0, 0), (12, "#c7b8ff88", 0, 0), (18, "#c7b8ff3a", 0, 0)]

style lyric_s5 is lyric_base:
    font "fonts/HarmonyOS_Sans_SC_Thin.ttf"
    size 42
    color "#bfffe0"
    kerning 3
    outlines [(3, "#08120ed8", 0, 2), (7, "#08120e80", 0, 0), (12, "#8effc688", 0, 0), (18, "#8effc63a", 0, 0)]

style lyric_s6 is lyric_base:
    font "fonts/ChillHuoSong_F_ConRegular.otf"
    size 40
    color "#ffbfe0"
    kerning 2
    outlines [(3, "#120a10d8", 0, 2), (7, "#120a1080", 0, 0), (12, "#ff9fd488", 0, 0), (18, "#ff9fd43a", 0, 0)]

style lyric_s7 is lyric_base:
    font "fonts/Xiaolai-Regular.ttf"
    size 44
    color "#fff2b8"
    kerning 2
    outlines [(3, "#14100ad8", 0, 2), (7, "#14100a80", 0, 0), (12, "#ffd27a88", 0, 0), (18, "#ffd27a3a", 0, 0)]

style lyric_s8 is lyric_base:
    font "fonts/ChillHuoSong_F_ExBold.otf"
    size 38
    color "#c2d6ff"
    kerning 2
    outlines [(3, "#0a0e12d8", 0, 2), (7, "#0a0e1280", 0, 0), (12, "#9fc4ff88", 0, 0), (18, "#9fc4ff3a", 0, 0)]

style lyric_s9 is lyric_base:
    font "fonts/SourceHanSerifCN-ExtraLight.otf"
    size 41
    color "#ffd9c2"
    kerning 5
    outlines [(3, "#14100ad8", 0, 2), (7, "#14100a80", 0, 0), (12, "#ffc9a088", 0, 0), (18, "#ffc9a03a", 0, 0)]

init -5 python:
    def _lyric_char(cx, cy, align=0.5, sty="lyric_s1"):
        return Character(None, screen="lyric_say", show_lx=cx, show_ly=cy, show_lalign=align, show_lstyle=sty)

## 九段歌词的落点（中心坐标；文字块最大约 800x420，均留在画面内）
define lyric_1 = _lyric_char(480, 300, 0.0, "lyric_s1")     # 左上，左对齐
define lyric_2 = _lyric_char(1440, 770, 1.0, "lyric_s2")    # 右下，右对齐
define lyric_3 = _lyric_char(480, 540, 0.0, "lyric_s3")     # 左中，左对齐
define lyric_4 = _lyric_char(960, 280, 0.5, "lyric_s4")     # 上中，居中
define lyric_5 = _lyric_char(480, 790, 0.0, "lyric_s5")     # 左下，左对齐
define lyric_6 = _lyric_char(1440, 300, 1.0, "lyric_s6")    # 右上，右对齐
define lyric_7 = _lyric_char(960, 540, 0.5, "lyric_s7")     # 正中，居中
define lyric_8 = _lyric_char(1440, 540, 1.0, "lyric_s8")    # 右中，右对齐
define lyric_9 = _lyric_char(960, 780, 0.5, "lyric_s9")     # 下中，居中

## 转场与变换 ##################################################################

define slow_dissolve = Dissolve(2.0)
define fast_dissolve = Dissolve(0.3)
define cut_white_fade = Fade(0.15, 0.05, 0.35, color="#ffffff")
define cut_black_fade = Fade(0.15, 0.05, 0.35, color="#000000")
define slow_whiteout = Fade(0.8, 0.2, 1.5, color="#ffffff")
define push_right = PushMove(0.50, "pushright")
define push_left = PushMove(0.45, "pushleft")
define flash_white = Fade(0.1, 0.0, 0.4, color="#ffffff")
define flash_red = Fade(0.1, 0.0, 0.4, color="#e53e3e")
define flash_warm = Fade(0.15, 0.05, 0.45, color="#fff0f5")
define flash_cyan = Fade(0.12, 0.04, 0.40, color="#e6fffa")
define shake_h = Move((12, 0), (-12, 0), .08, bounce=True, repeat=True, delay=.24, subpixel=True)
define shake_v = Move((0, -12), (0, 12), .08, bounce=True, repeat=True, delay=.24, subpixel=True)

transform center_standee:
    xalign 0.5
    yalign 0.0
    yoffset -60

transform left_standee:
    xalign 0.22
    yalign 0.0
    yoffset -60

transform right_standee:
    xalign 0.78
    yalign 0.0
    yoffset -60

transform slight_shake:
    linear 0.05 xoffset -8
    linear 0.05 xoffset 8
    linear 0.05 xoffset -4
    linear 0.05 xoffset 4
    linear 0.05 xoffset 0

## 双人对峙与争吵动态镜头视线流转系统 (基于 easings.net 非线性缓动) ##############
# 占位色块立绘（正式立绘替换前供测试观察镜头与站位）
image standee_block_taki = Composite(
    (500, 1100),
    (0, 0), Solid("#2B3D54", xsize=500, ysize=1100),
    (10, 10), Solid("#384E6B", xsize=480, ysize=1080),
    (0, 480), Text("椎名立希\n(Taki)", size=44, color="#ffffff", bold=True, xalign=0.5, text_align=0.5)
)

image standee_block_soyo = Composite(
    (500, 1100),
    (0, 0), Solid("#7A542E", xsize=500, ysize=1100),
    (10, 10), Solid("#9E6C3B", xsize=480, ysize=1080),
    (0, 480), Text("长崎爽世\n(Soyo)", size=44, color="#ffffff", bold=True, xalign=0.5, text_align=0.5)
)

# 站位与镜头焦点动态流转变换
# 双人同框开场：两人一开始都是未激活态（加深、落下）
transform standee_duo_init_left:
    xalign 0.22
    yalign 0.0
    yoffset -15
    zoom 0.98
    alpha 1.0
    matrixcolor BrightnessMatrix(-0.22)

transform standee_duo_init_right:
    xalign 0.78
    yalign 0.0
    yoffset -15
    zoom 0.98
    alpha 1.0
    matrixcolor BrightnessMatrix(-0.22)

# 对话轮替：说话的立绘略微抬高提亮，不说话的立绘回落并压暗（站位不动、保持不透明）
transform focus_standee_left(d=0.55):
    xalign 0.22
    warp ease_in_out_cubic d yoffset -95 zoom 1.02 alpha 1.0 matrixcolor BrightnessMatrix(0.0)

transform unfocus_standee_right(d=0.55):
    xalign 0.78
    warp ease_in_out_cubic d yoffset -15 zoom 0.98 alpha 1.0 matrixcolor BrightnessMatrix(-0.22)

transform focus_standee_right(d=0.55):
    xalign 0.78
    warp ease_in_out_cubic d yoffset -95 zoom 1.02 alpha 1.0 matrixcolor BrightnessMatrix(0.0)

transform unfocus_standee_left(d=0.55):
    xalign 0.22
    warp ease_in_out_cubic d yoffset -15 zoom 0.98 alpha 1.0 matrixcolor BrightnessMatrix(-0.22)

# 左侧迫近质问（上前者略高于对方、略大于对方）
transform standee_left_press(d=0.45):
    warp ease_out_quart d xalign 0.44 yoffset -105 zoom 1.10 alpha 1.0 matrixcolor BrightnessMatrix(0.0)

# 右侧厉声喝止（比左侧上前者再略高一点、略大一点）
transform standee_right_burst(d=0.35):
    warp ease_out_quart d xalign 0.66 yoffset -122 zoom 1.12 alpha 1.0 matrixcolor BrightnessMatrix(0.0)

## 第二章离场行走演出：卡通式上下起伏行走 ###################################
## 每步步幅固定为 stride，水平匀速移动；每步一次明显的上下起伏（前 58% 上升、
## 后 42% 下降，向上缓、向下快）；fade=True 时最后一步随进度渐隐离开。
init python:
    import math as _walk_math

    def _walk_bob(f, up_frac=0.58):
        """一步之内 0..1 的起伏值：上升缓、下降快。"""
        if f < up_frac:
            return 0.5 * (1.0 - _walk_math.cos(_walk_math.pi * f / up_frac))
        return 0.5 * (1.0 + _walk_math.cos(_walk_math.pi * (f - up_frac) / (1.0 - up_frac)))

    def _walk_fn(steps, stride, step_time, base_y, bob, delay=0.0, fade=False, base_x=0.0):
        total = steps * step_time

        def _fn(trans, st, at):
            if st < delay:
                trans.xoffset = base_x
                trans.yoffset = base_y
                if fade:
                    trans.alpha = 1.0
                return 0.016

            t = st - delay
            if t >= total:
                trans.xoffset = base_x + steps * stride
                trans.yoffset = base_y
                if fade:
                    trans.alpha = 0.0
                return None

            p = t / step_time
            i = min(int(p), steps - 1)
            f = p - i

            trans.xoffset = base_x + p * stride
            trans.yoffset = base_y - bob * _walk_bob(f)

            if fade:
                if i == steps - 1:
                    trans.alpha = 1.0 - (f * f * (3.0 - 2.0 * f))
                else:
                    trans.alpha = 1.0

            return 0.016

        return _fn

    def _walk_total(steps, step_time, delay=0.0):
        """行走动画总时长（含起始延迟）。"""
        return delay + steps * step_time

    # 统一步幅：每一步都走同样的距离
    WALK_STRIDE = 130.0

    # 爽世走错方向：未激活态，向右缓缓两下（速度慢、起步稍迟）
    SOYO_WRONG_STEPS = 2
    SOYO_WRONG_STRIDE = WALK_STRIDE
    SOYO_WRONG_STEP_TIME = 0.85
    SOYO_WRONG_DELAY = 0.20
    SOYO_WRONG_BOB = 34.0
    SOYO_WRONG_END_OFFSET = SOYO_WRONG_STEPS * SOYO_WRONG_STRIDE

    # 立希向左快步三下（立即起步、速度快）；爽世稍迟片刻紧跟，向左快步五下（更快）
    EXIT_TAKI_STEPS = 3
    EXIT_TAKI_STRIDE = -WALK_STRIDE
    EXIT_TAKI_STEP_TIME = 0.36
    EXIT_TAKI_DELAY = 0.0
    EXIT_TAKI_BOB = 42.0

    EXIT_SOYO_STEPS = 5
    EXIT_SOYO_STRIDE = -WALK_STRIDE
    EXIT_SOYO_STEP_TIME = 0.30
    EXIT_SOYO_DELAY = 0.22
    EXIT_SOYO_BOB = 42.0

transform soyo_wrong_way_pace:
    xalign 0.78
    yalign 0.0
    zoom 0.98
    alpha 1.0
    matrixcolor BrightnessMatrix(-0.22)
    function _walk_fn(SOYO_WRONG_STEPS, SOYO_WRONG_STRIDE, SOYO_WRONG_STEP_TIME, -15.0, SOYO_WRONG_BOB, SOYO_WRONG_DELAY, False)

transform exit_taki_pace:
    xalign 0.22
    yalign 0.0
    zoom 1.02
    alpha 1.0
    matrixcolor BrightnessMatrix(0.0)
    function _walk_fn(EXIT_TAKI_STEPS, EXIT_TAKI_STRIDE, EXIT_TAKI_STEP_TIME, -95.0, EXIT_TAKI_BOB, EXIT_TAKI_DELAY, True)

transform exit_soyo_pace:
    xalign 0.78
    yalign 0.0
    zoom 0.98
    alpha 1.0
    matrixcolor BrightnessMatrix(-0.22)
    function _walk_fn(EXIT_SOYO_STEPS, EXIT_SOYO_STRIDE, EXIT_SOYO_STEP_TIME, -15.0, EXIT_SOYO_BOB, EXIT_SOYO_DELAY, True, SOYO_WRONG_END_OFFSET)

## 第三章与单人叙事角色站位与动效 (基于 easings.net 非线性曲线，固定坐标锚点) ##############
transform anon_center:
    warp ease_in_out_cubic 0.6 xalign 0.50 yalign 0.0 yoffset -60 zoom 1.0

transform anon_sit:
    warp ease_in_out_cubic 0.65 xalign 0.62 yalign 0.0 yoffset 40 zoom 0.94

transform anon_wander:
    warp ease_in_out_cubic 0.65 xalign 0.38 yalign 0.0 yoffset -60 zoom 1.0

transform anon_table:
    warp ease_in_out_cubic 0.55 xalign 0.34 yalign 0.0 yoffset -60 zoom 1.02

transform anon_retreat:
    warp ease_in_out_cubic 0.50 xalign 0.58 yalign 0.0 yoffset -60 zoom 0.98

transform anon_lean_in:
    warp ease_in_out_cubic 0.50 xalign 0.44 yalign 0.0 yoffset -55 zoom 1.05

transform anon_door:
    warp ease_in_out_cubic 0.60 xalign 0.72 yalign 0.0 yoffset -60 zoom 0.96

transform anon_pace_right(d=0.75):
    warp ease_in_out_sine d xalign 0.62 yalign 0.0 yoffset -60 zoom 1.0

transform anon_pace_left(d=0.80):
    warp ease_in_out_sine d xalign 0.36 yalign 0.0 yoffset -60 zoom 1.0

transform anon_pace_center(d=0.70):
    warp ease_in_out_sine d xalign 0.50 yalign 0.0 yoffset -60 zoom 1.0

transform anon_burst_in:
    xalign 0.50 yalign 0.0 yoffset 60 zoom 0.95 alpha 0.0
    parallel:
        easein 0.20 alpha 1.0
    parallel:
        warp ease_out_back 0.55 yoffset -60 zoom 1.0
    easein 0.10 xoffset -10
    easeout 0.10 xoffset 10
    easein 0.08 xoffset -5
    easeout 0.08 xoffset 0

## 爱音被戳穿后的焦躁演出：以原位置(0.58)为中心左右对称连晃六下，最后回到屏幕中央
## 总时长 1.98s：左-右-左-右-左-右，每下幅度相同（±0.10），最后 0.32s 收中
transform anon_panic_fidget:
    xalign 0.58 yalign 0.0 yoffset -60 zoom 0.98
    warp ease_out_quart 0.26 xalign 0.48 yoffset -80 zoom 1.03
    warp ease_in_out_cubic 0.28 xalign 0.68 yoffset -48 zoom 0.97
    warp ease_in_out_cubic 0.28 xalign 0.48 yoffset -84 zoom 1.03
    warp ease_in_out_cubic 0.28 xalign 0.68 yoffset -46 zoom 0.97
    warp ease_in_out_cubic 0.28 xalign 0.48 yoffset -82 zoom 1.02
    warp ease_in_out_cubic 0.28 xalign 0.68 yoffset -48 zoom 0.98
    warp ease_in_out_cubic 0.32 xalign 0.50 yoffset -60 zoom 1.0

transform stand_up_stagger:
    easein 0.22 yoffset -30
    easeout 0.35 yoffset -85 xoffset -10
    easein 0.20 yoffset -50 xoffset 8
    easeout 0.25 yoffset -60 xoffset 0


transform standee_shake_h:
    easein 0.04 xoffset -12
    easeout 0.04 xoffset 12
    easein 0.04 xoffset -8
    easeout 0.04 xoffset 8
    easein 0.04 xoffset -4
    easeout 0.04 xoffset 4
    easeout 0.04 xoffset 0

transform standee_jump:
    easein 0.14 yoffset -102
    easeout 0.14 yoffset -56
    easein 0.10 yoffset -76
    easeout 0.12 yoffset -60

transform standee_nod:
    easein 0.18 yoffset -36
    easeout 0.22 yoffset -60

transform standee_tremble:
    block:
        linear 0.04 xoffset -3
        linear 0.04 xoffset 3
        linear 0.04 xoffset -2
        linear 0.04 xoffset 2
        linear 0.04 xoffset 0
        repeat 4

transform standee_step_in:
    warp ease_in_out_cubic 0.55 xalign 0.50 yalign 0.0 yoffset -42 zoom 1.08

transform standee_step_back:
    warp ease_in_out_cubic 0.55 xalign 0.56 yalign 0.0 yoffset -60 zoom 0.95

transform camera_heartbeat:
    anchor (0.5, 0.5)
    pos (0.5, 0.5)
    easein 0.12 zoom 1.035
    easeout 0.16 zoom 1.005
    easein 0.10 zoom 1.022
    easeout 0.35 zoom 1.0

transform camera_gentle_sway:
    anchor (0.5, 0.5)
    pos (0.5, 0.5)
    zoom 1.02
    block:
        ease 3.2 xoffset 8 yoffset -4
        ease 3.2 xoffset -8 yoffset 4
        repeat

## 苏醒倾斜与高斯模糊镜头变换 (Ren'Py 8 Camera Transform，动态动作曲线系统) ############
transform waking_camera_intro:
    rotate_pad False
    anchor (0.5, 0.5)
    pos (0.5, 0.5)
    # 旋转 -3° 时若要完全盖住 16:9 画面，理论上至少需要约 1.092 倍；在原来 1.05 的基础上再放大 10%（1.05*1.10）
    zoom 1.155
    rotate -3.0
    # 自定义散焦（ob.defocus）：替代内置 blur，避免倾斜/放大时把背景网点采出摩尔纹与锯齿
    mesh True
    gl_mipmap True
    gl_texture_scaling "linear_mipmap_linear"
    shader "ob.defocus"
    # 阶段一：初醒时完全失焦 (50.0 彻底失焦，仅能隐约感知大片粉色色块)
    u_defocus 50.0
    # 第一次虚弱微睁 (与 eyelids 0.2s pause + 0.6s warp ease_in_out_quad 同步进光)
    pause 0.2
    warp ease_in_out_quad 0.6 u_defocus 28.0
    # 闭眼短暂回缩 (0.2s pause + 0.4s warp ease_in_out_quad)
    pause 0.2
    warp ease_in_out_quad 0.4 u_defocus 38.0
    pause 0.35
    # 第二次苏醒彻底张开：沿 ease_in_out_cubic 运动函数收敛至约 9.5 初始焦距
    warp ease_in_out_cubic 1.3 u_defocus 9.5
    # 阶段二：镜头角度保持固定微倾（不晃镜头），单纯由散焦在“模糊与清楚”之间往复游移（模拟刚睁眼对不上焦的视觉感受）
    # 最低值保持在 7.5 以上：倾斜状态下再低会把网点的半色调颗粒重新露出来
    block:
        warp ease_in_out_sine 2.2 u_defocus 15.0
        warp ease_in_out_sine 2.2 u_defocus 8.0
        warp ease_in_out_sine 2.0 u_defocus 13.5
        warp ease_in_out_sine 2.0 u_defocus 7.5
        repeat

transform waking_tilt_blur:
    rotate_pad False
    anchor (0.5, 0.5)
    pos (0.5, 0.5)
    zoom 1.155
    rotate -3.0
    mesh True
    gl_mipmap True
    gl_texture_scaling "linear_mipmap_linear"
    shader "ob.defocus"
    u_defocus 10.0
    block:
        warp ease_in_out_sine 2.2 u_defocus 15.0
        warp ease_in_out_sine 2.2 u_defocus 8.0
        warp ease_in_out_sine 2.0 u_defocus 13.5
        warp ease_in_out_sine 2.0 u_defocus 7.5
        repeat

transform waking_focus_restore:
    # 阶段三：认出“千早爱音”后，模糊度与倾斜度通过非线性动作曲线彻底回归正常
    # 先回正倾斜与缩放（散焦保持在不露网点的最低值），回正后再把散焦收回 0，避免回正途中露出网点
    # 时长按原来的 d=1.6 秒设计：倾斜回正 0.6d、等待 0.45d、收焦 0.55d
    parallel:
        warp ease_out_cubic 0.96 rotate 0.0 zoom 1.0
    parallel:
        pause 0.72
        warp ease_out_cubic 0.88 u_defocus 0.0




## 实际背景资产定义（58张 2K NovelAI V5 风格图）
image bg arcade_01_blue = Transform("images/bg/arcade_01_mix_blue.png", function=_bg_sway)
image bg arcade_01_orange = Transform("images/bg/arcade_01_mix_orange.png", function=_bg_sway)
image bg bedroom_01_blue = Transform("images/bg/bedroom_01_mix_blue.png", function=_bg_sway)
image bg bedroom_01_magenta = Transform("images/bg/bedroom_01_magenta.png", function=_bg_sway)
image bg bedroom_01_orange = Transform("images/bg/bedroom_01_mix_orange.png", function=_bg_sway)
image bg bedroom_01_purple = Transform("images/bg/bedroom_01_purple.png", function=_bg_sway)
image bg bedroom_01_red = Transform("images/bg/bedroom_01_red.png", function=_bg_sway)
image bg bedroom_01_rose = Transform("images/bg/bedroom_01_rose.png", function=_bg_sway)
image bg car_window_01_blue = Transform("images/bg/car_window_01_mix_blue.png", function=_bg_sway)
image bg car_window_01_orange = Transform("images/bg/car_window_01_mix_orange.png", function=_bg_sway)
image bg city_01_blue = Transform("images/bg/city_01_mix_blue.png", function=_bg_sway)
image bg city_01_orange = Transform("images/bg/city_01_mix_orange.png", function=_bg_sway)
image bg city_02_blue = Transform("images/bg/city_02_mix_blue.png", function=_bg_sway)
image bg city_02_orange = Transform("images/bg/city_02_mix_orange.png", function=_bg_sway)
image bg cloud_01_blue = Transform("images/bg/cloud_01_mix_blue.png", function=_bg_sway)
image bg cloud_01_orange = Transform("images/bg/cloud_01_mix_orange.png", function=_bg_sway)
image bg cloud_02_blue = Transform("images/bg/cloud_02_mix_blue.png", function=_bg_sway)
image bg cloud_02_orange = Transform("images/bg/cloud_02_mix_orange.png", function=_bg_sway)
image bg corridor_01_blue = Transform("images/bg/corridor_01_mix_blue.png", function=_bg_sway)
image bg corridor_01_orange = Transform("images/bg/corridor_01_mix_orange.png", function=_bg_sway)
image bg corridor_02_blue = Transform("images/bg/corridor_02_mix_blue.png", function=_bg_sway)
image bg corridor_02_orange = Transform("images/bg/corridor_02_mix_orange.png", function=_bg_sway)
image bg corridor_03_blue = Transform("images/bg/corridor_03_mix_blue.png", function=_bg_sway)
image bg corridor_03_orange = Transform("images/bg/corridor_03_mix_orange.png", function=_bg_sway)
image bg corridor_04_blue = Transform("images/bg/corridor_04_mix_blue.png", function=_bg_sway)
image bg corridor_04_orange = Transform("images/bg/corridor_04_mix_orange.png", function=_bg_sway)
image bg corridor_05_blue = Transform("images/bg/corridor_05_mix_blue.png", function=_bg_sway)
image bg corridor_05_orange = Transform("images/bg/corridor_05_mix_orange.png", function=_bg_sway)
image bg hospital_bed_01_blue = Transform("images/bg/hospital_bed_01_mix_blue.png", function=_bg_sway)
image bg hospital_bed_01_orange = Transform("images/bg/hospital_bed_01_mix_orange.png", function=_bg_sway)
image bg hospital_bed_02_blue = Transform("images/bg/hospital_bed_02_mix_blue.png", function=_bg_sway)
image bg hospital_bed_02_orange = Transform("images/bg/hospital_bed_02_mix_orange.png", function=_bg_sway)
image bg hospital_exterior_01_blue = Transform("images/bg/hospital_exterior_01_mix_blue.png", function=_bg_sway)
image bg hospital_exterior_01_orange = Transform("images/bg/hospital_exterior_01_mix_orange.png", function=_bg_sway)
image bg hospital_interior_01_blue = Transform("images/bg/hospital_interior_01_mix_blue.png", function=_bg_sway)
image bg hospital_interior_01_orange = Transform("images/bg/hospital_interior_01_mix_orange.png", function=_bg_sway)
image bg rehearsal_room_01_blue = Transform("images/bg/rehearsal_room_01_mix_blue.png", function=_bg_sway)
image bg rehearsal_room_01_orange = Transform("images/bg/rehearsal_room_01_mix_orange.png", function=_bg_sway)
image bg restaurant_01_blue = Transform("images/bg/restaurant_01_mix_blue.png", function=_bg_sway)
image bg restaurant_01_orange = Transform("images/bg/restaurant_01_mix_orange.png", function=_bg_sway)
image bg road_01_blue = Transform("images/bg/road_01_mix_blue.png", function=_bg_sway)
image bg road_01_orange = Transform("images/bg/road_01_mix_orange.png", function=_bg_sway)
image bg road_02_blue = Transform("images/bg/road_02_mix_blue.png", function=_bg_sway)
image bg road_02_orange = Transform("images/bg/road_02_mix_orange.png", function=_bg_sway)
image bg school_01_blue = Transform("images/bg/school_01_mix_blue.png", function=_bg_sway)
image bg school_01_orange = Transform("images/bg/school_01_mix_orange.png", function=_bg_sway)
image bg sea_01_blue = Transform("images/bg/sea_01_mix_blue.png", function=_bg_sway)
image bg sea_01_orange = Transform("images/bg/sea_01_mix_orange.png", function=_bg_sway)
image bg sea_02_blue = Transform("images/bg/sea_02_mix_blue.png", function=_bg_sway)
image bg sea_02_orange = Transform("images/bg/sea_02_mix_orange.png", function=_bg_sway)
image bg sea_03_blue = Transform("images/bg/sea_03_mix_blue.png", function=_bg_sway)
image bg sea_03_orange = Transform("images/bg/sea_03_mix_orange.png", function=_bg_sway)
image bg sea_04_blue = Transform("images/bg/sea_04_mix_blue.png", function=_bg_sway)
image bg sea_04_orange = Transform("images/bg/sea_04_mix_orange.png", function=_bg_sway)
image bg station_01_blue = Transform("images/bg/station_01_mix_blue.png", function=_bg_sway)
image bg station_01_orange = Transform("images/bg/station_01_mix_orange.png", function=_bg_sway)
image bg station_02_blue = Transform("images/bg/station_02_mix_blue.png", function=_bg_sway)
image bg station_02_orange = Transform("images/bg/station_02_mix_orange.png", function=_bg_sway)
## 兼容别名映射
image bg whiteout = Solid("#ffffff")
image bg hospital_room = Transform("images/bg/hospital_bed_01_blue.png", function=_bg_sway)
image bg hospital_corridor = Transform("images/bg/corridor_01_blue.png", function=_bg_sway)
image bg hospital = Transform("images/bg/hospital_interior_01_blue.png", function=_bg_sway)
image bg music_room = Transform("images/bg/rehearsal_room_01_blue.png", function=_bg_sway)
image bg school = Transform("images/bg/school_01_blue.png", function=_bg_sway)
image bg school_rooftop = Transform("images/bg/cloud_01_blue.png", function=_bg_sway)
image bg street = Transform("images/bg/road_01_blue.png", function=_bg_sway)
image bg night_street = Transform("images/bg/road_02_blue.png", function=_bg_sway)
image bg bus_stop = Transform("images/bg/road_01_blue.png", function=_bg_sway)
image bg cafe = Transform("images/bg/restaurant_01_blue.png", function=_bg_sway)
image bg arcade = Transform("images/bg/arcade_01_blue.png", function=_bg_sway)
image bg seaside = Transform("images/bg/sea_01_blue.png", function=_bg_sway)
image bg sunset_beach = Transform("images/bg/sea_01_orange.png", function=_bg_sway)
image bg station_platform = Transform("images/bg/station_01_blue.png", function=_bg_sway)
image bg apartment_bedroom = Transform("images/bg/bedroom_01_blue.png", function=_bg_sway)
image bg apartment_bedroom_dark = Transform("images/bg/bedroom_01_purple.png", function=_bg_sway)
image bg apartment_entrance = Transform("images/bg/corridor_01_blue.png", function=_bg_sway)
image bg aquarium_tunnel = Transform("images/bg/sea_02_blue.png", function=_bg_sway)
image bg bus_interior = Transform("images/bg/car_window_01_blue.png", function=_bg_sway)
image bg train_window = Transform("images/bg/car_window_01_blue.png", function=_bg_sway)
## 角色立绘定义 ################################################################
image anon casual blush = Transform("images/characters/anon/anon_casual_blush.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual confident = Transform("images/characters/anon/anon_casual_grin.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual excited = Transform("images/characters/anon/anon_casual_excited.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual grin = Transform("images/characters/anon/anon_casual_grin.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual smirk = Transform("images/characters/anon/anon_casual_smirk.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon coat confident = Transform("images/characters/anon/anon_casual_grin.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon coat grin = Transform("images/characters/anon/anon_casual_grin.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon coat smirk = Transform("images/characters/anon/anon_casual_smirk.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital blush = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital confident = Transform("images/characters/anon/anon_hospital_confident.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital embarrassed = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital excited = Transform("images/characters/anon/anon_casual_excited.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital flustered = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital gun = Transform("images/characters/anon/anon_hospital_smug.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital happy = Transform("images/characters/anon/anon_hospital_happy.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital sad = Transform("images/characters/anon/anon_hospital_tears.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital shy = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital sign = Transform("images/characters/anon/anon_pose_gyaru_peace.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital smile = Transform("images/characters/anon/anon_hospital_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital smirk = Transform("images/characters/anon/anon_hospital_smirk.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital smug = Transform("images/characters/anon/anon_hospital_smug.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital surprised = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital tears = Transform("images/characters/anon/anon_hospital_tears.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital up = Transform("images/characters/anon/anon_hospital_up.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital v = Transform("images/characters/anon/anon_hospital_v.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital viewer = Transform("images/characters/anon/anon_hospital_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital waving = Transform("images/characters/anon/anon_pose_pray.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori casual expressionless = "images/characters/tomori/tomori_default_expressionless.png"
image tomori casual happy = "images/characters/tomori/tomori_default_happy.png"
image tomori casual pensive = "images/characters/tomori/tomori_default_pensive.png"
image tomori casual shy = "images/characters/tomori/tomori_default_shy.png"
image tomori casual smile = "images/characters/tomori/tomori_default_smile.png"
image tomori coat pensive = "images/characters/tomori/tomori_coat_pensive.png"
image tomori coat serious = "images/characters/tomori/tomori_coat_serious.png"
image tomori coat smile = "images/characters/tomori/tomori_coat_smile.png"
image tomori hospital chin = "images/characters/tomori/tomori_hospital_pensive.png"
image tomori hospital confused = "images/characters/tomori/tomori_hospital_confused.png"
image tomori hospital determined = "images/characters/tomori/tomori_hospital_determined.png"
image tomori hospital expressionless = "images/characters/tomori/tomori_hospital_expressionless.png"
image tomori hospital fidgeting = "images/characters/tomori/tomori_hospital_confused.png"
image tomori hospital fingers = "images/characters/tomori/tomori_hospital_fingers.png"
image tomori hospital hands = "images/characters/tomori/tomori_hospital_hands.png"
image tomori hospital happy = "images/characters/tomori/tomori_hospital_smile.png"
image tomori hospital pensive = "images/characters/tomori/tomori_hospital_pensive.png"
image tomori hospital serious = "images/characters/tomori/tomori_coat_serious.png"
image tomori hospital shushing = "images/characters/tomori/tomori_meme_hide.png"
image tomori hospital smile = "images/characters/tomori/tomori_hospital_smile.png"
image tomori hospital surprised = "images/characters/tomori/tomori_hospital_surprised.png"
image tomori hospital tears = "images/characters/tomori/tomori_hospital_tears.png"
image tomori wedding shy = "images/characters/tomori/tomori_wedding_shy.png"
image tomori wedding smile = "images/characters/tomori/tomori_wedding_smile.png"
image tomori wedding tears = "images/characters/tomori/tomori_wedding_tears.png"
image soyo annoyed annoyed = "images/characters/soyo/soyo_annoyed_annoyed.png"
image soyo annoyed disdain = "images/characters/soyo/soyo_annoyed_disdain.png"

# 素世立绘别名
image soyo = "images/characters/soyo/soyo_annoyed_annoyed.png"
image soyo annoyed = "images/characters/soyo/soyo_annoyed_annoyed.png"
image soyo disdain = "images/characters/soyo/soyo_annoyed_disdain.png"
image side soyo = Null()
image side soyo annoyed = Null()
image side soyo disdain = Null()
image side tomori = Null()
image side anon = Null()
image side sakiko = Null()

# 立希、睦、医生、护士立绘定义
image taki = "images/characters/taki/taki_serious.png"
image taki serious = "images/characters/taki/taki_serious.png"
image taki concerned = "images/characters/taki/taki_concerned.png"
image taki angry = "images/characters/taki/taki_angry.png"
image taki frown = "images/characters/taki/taki_frown.png"
image taki sad = "images/characters/taki/taki_sad.png"
image taki surprised = "images/characters/taki/taki_surprised.png"
image taki soft_smile = "images/characters/taki/taki_soft_smile.png"
image taki flustered = "images/characters/taki/taki_flustered.png"

image side taki = Null()
image side taki serious = Null()
image side taki concerned = Null()
image side taki angry = Null()
image side taki frown = Null()
image side taki sad = Null()
image side taki surprised = Null()
image side taki soft_smile = Null()
image side taki flustered = Null()

image mutsumi = "images/characters/mutsumi/mutsumi_expressionless.png"
image mutsumi expressionless = "images/characters/mutsumi/mutsumi_expressionless.png"

image doctor = Null()
image doctor calm = Null()

image nurse = Null()
image nurse gentle = Null()
image nurse_a = Null()
image nurse_b = Null()
image nurse_c = Null()

# 灯属性别名（支持常用剧本感情词）
image tomori hospital light_smile = "images/characters/tomori/tomori_hospital_smile.png"
image tomori hospital sad = "images/characters/tomori/tomori_hospital_tears.png"
image tomori hospital flustered = "images/characters/tomori/tomori_hospital_confused.png"
image tomori hospital crossed_fingers = "images/characters/tomori/tomori_hospital_fingers.png"

# 爱音属性别名
image anon hospital light_smile = Transform("images/characters/anon/anon_hospital_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital annoyed = Transform("images/characters/anon/anon_hospital_tears.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital curious = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital double_thumbs_up = Transform("images/characters/anon/anon_hospital_up.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital shushing = Transform("images/characters/anon/anon_hospital_smirk.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital crossed_fingers = Transform("images/characters/anon/anon_pose_gyaru_peace.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital determined = Transform("images/characters/anon/anon_hospital_confident.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital pensive = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital gentle = Transform("images/characters/anon/anon_hospital_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital serious = Transform("images/characters/anon/anon_hospital_confident.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital angry = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hospital confused = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
# Side Image 对应别名
image side tomori hospital light_smile = Null()
image side tomori hospital sad = Null()
image side tomori hospital flustered = Null()
image side tomori hospital crossed_fingers = Null()

image side anon hospital light_smile = Null()
image side anon hospital annoyed = Null()
image side anon hospital curious = Null()
image side anon hospital double_thumbs_up = Null()
image side anon hospital shushing = Null()
image side anon hospital crossed_fingers = Null()
image side anon hospital determined = Null()
image side anon hospital pensive = Null()
image side anon hospital gentle = Null()
image side anon hospital serious = Null()
image side anon hospital angry = Null()
image side anon hospital confused = Null()

## 角色头像（Side Image / 6_Spirit）定义 ########################################
image side anon casual blush = Null()
image side anon casual confident = Null()
image side anon casual excited = Null()
image side anon casual grin = Null()
image side anon casual smirk = Null()
image side anon coat confident = Null()
image side anon coat grin = Null()
image side anon coat smirk = Null()
image side anon hospital blush = Null()
image side anon hospital confident = Null()
image side anon hospital embarrassed = Null()
image side anon hospital excited = Null()
image side anon hospital flustered = Null()
image side anon hospital gun = Null()
image side anon hospital happy = Null()
image side anon hospital sad = Null()
image side anon hospital shy = Null()
image side anon hospital sign = Null()
image side anon hospital smile = Null()
image side anon hospital smirk = Null()
image side anon hospital smug = Null()
image side anon hospital surprised = Null()
image side anon hospital tears = Null()
image side anon hospital up = Null()
image side anon hospital v = Null()
image side anon hospital viewer = Null()
image side anon hospital waving = Null()
image side sakiko annoyed annoyed = Null()
image side sakiko annoyed frustrated = Null()
image side sakiko annoyed sulking = Null()
image side soyo annoyed annoyed = Null()
image side tomori casual expressionless = Null()
image side tomori casual happy = Null()
image side tomori casual pensive = Null()
image side tomori casual shy = Null()
image side tomori casual smile = Null()
image side tomori coat pensive = Null()
image side tomori coat serious = Null()
image side tomori coat smile = Null()
image side tomori hospital chin = Null()
image side tomori hospital confused = Null()
image side tomori hospital determined = Null()
image side tomori hospital expressionless = Null()
image side tomori hospital fidgeting = Null()
image side tomori hospital fingers = Null()
image side tomori hospital hands = Null()
image side tomori hospital pensive = Null()
image side tomori hospital serious = Null()
image side tomori hospital shushing = Null()
image side tomori hospital smile = Null()
image side tomori hospital surprised = Null()
image side tomori hospital tears = Null()
image side tomori wedding shy = Null()
image side tomori wedding smile = Null()
image side tomori wedding tears = Null()

## 物品道具图像定义 ############################################################
image item bouquet = "images/items/item_bouquet.png"
image item glasses = "images/items/item_glasses.png"
image item guitar = "images/items/item_guitar.png"
image item guitar pick = "images/items/item_guitar_pick.png"
image item headphones = "images/items/item_headphones.png"
image item iv drip bag = "images/items/item_iv_drip_bag.png"
image item notebook = "images/items/item_notebook.png"
image item pills = "images/items/item_pills.png"
image item smartphone = "images/items/item_smartphone.png"
image item water glass = "images/items/item_water_glass.png"
image item penguin plush = Placeholder("item", text="企鹅玩偶")
image item konpeito jar = Placeholder("item", text="金平糖玻璃罐")
image item strawberry sandwich = Placeholder("item", text="草莓奶油三明治")
image item anon diary = Placeholder("item", text="爱音的粉色日记本")
image item wedding dress = Placeholder("item", text="二手白色婚纱")
image item wedding veil = Placeholder("item", text="蕾丝头纱")
image item bandaid = Placeholder("item", text="创口贴")

## 新增服装立绘别名（风衣、居家服、婚纱、便服）############################
# 千早爱音 - 便服/常服别名映射 (多套常服与风衣过渡支持)
image anon casual smile = Transform("images/characters/anon/anon_casual_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual happy = Transform("images/characters/anon/anon_casual_happy.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual grin = Transform("images/characters/anon/anon_casual_grin.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual smirk = Transform("images/characters/anon/anon_casual_smirk.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual blush = Transform("images/characters/anon/anon_casual_blush.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual excited = Transform("images/characters/anon/anon_casual_excited.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual pout = Transform("images/characters/anon/anon_casual_pout.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual pensive = Transform("images/characters/anon/anon_casual_blush.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual shy = Transform("images/characters/anon/anon_casual_blush.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon casual wink = Transform("images/characters/anon/anon_pose_gyaru_peace.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker smile = Transform("images/characters/anon/anon_casual_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker confident = Transform("images/characters/anon/anon_casual_grin.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker smirk = Transform("images/characters/anon/anon_casual_smirk.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker grin = Transform("images/characters/anon/anon_casual_grin.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker excited = Transform("images/characters/anon/anon_casual_excited.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker worried = Transform("images/characters/anon/anon_hospital_tears.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker tears = Transform("images/characters/anon/anon_hospital_tears.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker blush = Transform("images/characters/anon/anon_casual_blush.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker gentle = Transform("images/characters/anon/anon_casual_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker serious = Transform("images/characters/anon/anon_casual_smirk.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker surprised = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker confused = Transform("images/characters/anon/anon_hospital_flustered.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker pensive = Transform("images/characters/anon/anon_casual_blush.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker pout = Transform("images/characters/anon/anon_casual_pout.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon windbreaker normal = Transform("images/characters/anon/anon_casual_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
# 千早爱音 - 居家服 (loungewear)
image anon loungewear smile = Transform("images/characters/anon/anon_casual_grin.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon loungewear gentle = Transform("images/characters/anon/anon_casual_smirk.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon loungewear smirk = Transform("images/characters/anon/anon_casual_smirk.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon loungewear blush = Transform("images/characters/anon/anon_casual_blush.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon loungewear excited = Transform("images/characters/anon/anon_casual_excited.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon loungewear tears = Transform("images/characters/anon/anon_hospital_tears.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
# 千早爱音 - 婚纱 (NovelAI V5 超清)
image anon wedding smile = Transform("images/characters/anon/anon_wedding_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon wedding blush = Transform("images/characters/anon/anon_wedding_blush.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon wedding happy = Transform("images/characters/anon/anon_wedding_happy.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon wedding tears = Transform("images/characters/anon/anon_wedding_tears.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon wedding gentle = Transform("images/characters/anon/anon_wedding_smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
# 高松灯 - 大号风衣 (windbreaker)
image tomori windbreaker expressionless = "images/characters/tomori/tomori_coat_serious.png"
image tomori windbreaker smile = "images/characters/tomori/tomori_coat_smile.png"
image tomori windbreaker confused = "images/characters/tomori/tomori_hospital_confused.png"
image tomori windbreaker sad = "images/characters/tomori/tomori_coat_pensive.png"
image tomori windbreaker pensive = "images/characters/tomori/tomori_coat_pensive.png"
image tomori windbreaker tears = "images/characters/tomori/tomori_hospital_tears.png"

# 椎名立希 - 便服/Livehouse员工服 (casual)
image taki casual serious = "images/characters/taki/taki_serious.png"
image taki casual concerned = "images/characters/taki/taki_concerned.png"
image taki casual angry = "images/characters/taki/taki_angry.png"
image taki casual frown = "images/characters/taki/taki_frown.png"
image taki casual sad = "images/characters/taki/taki_sad.png"
image taki casual surprised = "images/characters/taki/taki_surprised.png"
image taki casual soft_smile = "images/characters/taki/taki_soft_smile.png"
image taki casual flustered = "images/characters/taki/taki_flustered.png"
image taki casual tears = "images/characters/taki/taki_sad.png"

image side taki casual serious = Null()
image side taki casual concerned = Null()
image side taki casual angry = Null()
image side taki casual frown = Null()
image side taki casual sad = Null()
image side taki casual surprised = Null()
image side taki casual soft_smile = Null()
image side taki casual flustered = Null()
image side taki casual tears = Null()

## 事件 CG 定义 (2432x1664 高清重置) ############################################
image cg 01 = "images/cg/cg_01.png"
image cg 02 = "images/cg/cg_02.png"
image cg 03 = "images/cg/cg_03.png"
image cg 04 = "images/cg/cg_04.png"
image cg 05 = "images/cg/cg_05.png"
image cg 06 = "images/cg/cg_06.png"
image cg 07 = "images/cg/cg_07.png"
image cg 08 = "images/cg/cg_08.png"
image cg 09 = "images/cg/cg_09.png"
image cg 10 = "images/cg/cg_10.png"
image cg 11 = "images/cg/cg_11.png"
image cg 12 = "images/cg/cg_12.png"
image cg 13 = "images/cg/cg_13.png"
image cg 14 = "images/cg/cg_14.png"
image cg 15 = "images/cg/cg_15.png"
image cg 16 = "images/cg/cg_16.png"
image cg 17 = "images/cg/cg_17.png"
image cg 18 = "images/cg/cg_18.png"
image cg 20 = "images/cg/cg_20.png"
image cg 21 = "images/cg/cg_21.png"
image cg 24 = "images/cg/cg_24.png"
image cg 25 = "images/cg/cg_25.png"
image cg 26 = "images/cg/cg_26.png"
image cg 27 = "images/cg/cg_27.png"

# 常用事件 CG 别名
image cg awakening = "images/cg/cg_02.png"
image cg guitar = "images/cg/cg_03.png"
image cg escape = "images/cg/cg_05.png"
image cg stars = "images/cg/cg_04.png"
image cg wedding = "images/cg/cg_10.png"

# 新增高潮特写 CG (POV Cut-ins 2432x1664 超清)
image cg closeup rooftop = "images/cg/cg_closeup_rooftop.png"
image cg closeup bus = "images/cg/cg_closeup_bus.png"
image cg closeup arcade = "images/cg/cg_closeup_arcade.png"
image cg closeup bedroom = "images/cg/cg_closeup_bedroom.png"
image cg closeup bridge = "images/cg/cg_closeup_bridge.png"
image cg closeup reverse_rain = "images/cg/cg_closeup_reverse_rain.png"
image cg holding_hands = "images/cg/cg_creative_holding_hands.png"
image cg starry_sky = "images/cg/cg_creative_starry_sky.png"

# 演出特殊眼睛与动态姿态立绘 (NovelAI V5 专享)
image anon meme sparkle = Transform("images/characters/anon/anon_meme_sparkle.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon meme spiral = Transform("images/characters/anon/anon_meme_spiral.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon meme heart = Transform("images/characters/anon/anon_meme_heart.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon meme puppy = Transform("images/characters/anon/anon_meme_cat.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon meme dot = Transform("images/characters/anon/anon_meme_dot.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon meme cat = Transform("images/characters/anon/anon_meme_cat.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon meme pout = Transform("images/characters/anon/anon_meme_pout.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon pose gyaru_peace = Transform("images/characters/anon/anon_pose_gyaru_peace.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon pose hands_hips = Transform("images/characters/anon/anon_pose_hands_hips.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon pose peek = Transform("images/characters/anon/anon_pose_peek.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon pose pray = Transform("images/characters/anon/anon_pose_pray.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori meme sparkle = "images/characters/tomori/tomori_meme_sparkle.png"
image tomori pose notebook = "images/characters/tomori/tomori_hospital_hands.png"
image tomori pose reach = "images/characters/tomori/tomori_hospital_determined.png"
image tomori meme hide = "images/characters/tomori/tomori_meme_hide.png"

image taki pose drumstick = "images/characters/taki/taki_serious.png"
image taki pose coffee_tray = "images/characters/taki/taki_waitress_serious.png"
image taki meme irked = "images/characters/taki/taki_meme_irked.png"

# 对应头像 (Side Image) 定义
image side anon meme sparkle = Null()
image side anon meme spiral = Null()
image side anon meme heart = Null()
image side anon meme puppy = Null()
image side anon meme dot = Null()
image side anon meme cat = Null()
image side anon meme pout = Null()
image side anon pose gyaru_peace = Null()
image side anon pose hands_hips = Null()
image side anon pose peek = Null()
image side anon pose pray = Null()

image side tomori meme sparkle = Null()
image side tomori pose notebook = Null()
image side tomori pose reach = Null()
image side tomori meme hide = Null()

image side taki pose drumstick = Null()
image side taki pose coffee_tray = Null()
image side taki meme irked = Null()

# 高松灯丰富侧边头像与默认服饰 (Side Image & Default Attire)
image side tomori hospital sad = Null()
image side tomori hospital nervous = Null()
image side tomori hospital shy = Null()
image side tomori hospital relieved = Null()

image tomori default expressionless = "images/characters/tomori/tomori_default_expressionless.png"
image tomori default smile = "images/characters/tomori/tomori_default_smile.png"
image tomori default pensive = "images/characters/tomori/tomori_default_pensive.png"
image tomori default tears = "images/characters/tomori/tomori_default_tears.png"
image tomori default determined = "images/characters/tomori/tomori_default_determined.png"
image tomori default shy = "images/characters/tomori/tomori_default_shy.png"
image tomori default surprised = "images/characters/tomori/tomori_default_surprised.png"

image side tomori default expressionless = Null()
image side tomori default smile = Null()
image side tomori default pensive = Null()
image side tomori default tears = Null()
image side tomori default determined = Null()
image side tomori default shy = Null()
image side tomori default surprised = Null()
image side tomori default relieved = Null()

# 10 个代表性特写镜头 (bang dream! it's mygo!!!!! 风格，透明背景，2K采样)
image cg shot01 = "images/cg/cg_shot01_anon_hospital_awakening.png"
image cg shot02 = "images/cg/cg_closeup_anon_hosp_smug.png"
image cg shot03 = "images/cg/cg_closeup_anon_hosp_smile.png"
image cg shot04 = "images/cg/cg_closeup_rooftop.png"
image cg shot05 = "images/cg/cg_shot05_anon_bus_dawn.png"
image cg shot06 = "images/cg/cg_shot06_anon_arcade_penguin.png"
image cg shot07 = "images/cg/cg_shot07_anon_bedroom_tears.png"
image cg shot08 = "images/cg/cg_shot08_anon_bridge_kiss.png"
image cg shot09 = "images/cg/cg_shot09_anon_wedding_beach.png"
image cg shot10 = "images/cg/cg_closeup_reverse_rain.png"

# 若叶睦与长崎素世 (NovelAI V5 超清更新)
image mutsumi sad = "images/characters/mutsumi/mutsumi_expressionless.png"
image side mutsumi sad = Null()

# 特写表情矩阵 (NovelAI V5 Emotion Tool 特写)
image cg closeup anon hosp neutral = "images/cg/cg_closeup_anon_hosp_neutral.png"
image cg closeup anon hosp smile = "images/cg/cg_closeup_anon_hosp_smile.png"
image cg closeup anon hosp smug = "images/cg/cg_closeup_anon_hosp_smug.png"
image cg closeup anon hosp shy = "images/cg/cg_closeup_anon_hosp_smile.png"
image cg closeup anon hosp tears = "images/cg/cg_closeup_anon_hosp_tears.png"
image cg closeup anon hosp determined = "images/cg/cg_closeup_anon_hosp_smug.png"

image cg closeup anon def neutral = "images/cg/cg_closeup_anon_def_neutral.png"
image cg closeup anon def happy = "images/cg/cg_closeup_anon_def_happy.png"
image cg closeup anon def tears = "images/cg/cg_closeup_anon_def_tears.png"
image cg closeup anon def love = "images/cg/cg_closeup_anon_def_love.png"
image cg closeup anon def surprised = "images/cg/cg_closeup_anon_def_surprised.png"
image cg closeup anon def pout = "images/cg/cg_closeup_anon_def_pout.png"

image cg closeup anon wedding neutral = "images/cg/cg_closeup_anon_wedding_neutral.png"
image cg closeup anon wedding smile = "images/cg/cg_closeup_anon_wedding_smile.png"
image cg closeup anon wedding happy = "images/cg/cg_closeup_anon_wedding_happy.png"
image cg closeup anon wedding shy = "images/cg/cg_closeup_anon_wedding_shy.png"
image cg closeup anon wedding tears = "images/cg/cg_closeup_anon_wedding_tears.png"
image cg closeup anon wedding love = "images/cg/cg_closeup_anon_wedding_love.png"
image cg closeup anon wedding surprised = "images/cg/cg_closeup_anon_wedding_surprised.png"
image cg closeup anon wedding determined = "images/cg/cg_closeup_anon_wedding_determined.png"
image cg closeup anon wedding pout = "images/cg/cg_closeup_anon_wedding_pout.png"

image cg closeup tomori def neutral = "images/cg/cg_closeup_tomori_def_neutral.png"
image cg closeup tomori def smile = "images/cg/cg_closeup_tomori_def_smile.png"
image cg closeup tomori def pensive = "images/cg/cg_closeup_tomori_def_pensive.png"
image cg closeup tomori def tears = "images/cg/cg_closeup_tomori_def_tears.png"
image cg closeup tomori def determined = "images/cg/cg_closeup_tomori_def_pensive.png"
image cg closeup tomori def shy = "images/cg/cg_closeup_tomori_def_smile.png"

image cg closeup tomori wedding neutral = "images/cg/cg_closeup_tomori_wedding_neutral.png"
image cg closeup tomori wedding smile = "images/cg/cg_closeup_tomori_wedding_smile.png"
image cg closeup tomori wedding shy = "images/cg/cg_closeup_tomori_wedding_smile.png"
image cg closeup tomori wedding tears = "images/cg/cg_closeup_reverse_rain.png"






## ==============================================================================
## 《二手时间》标准视觉规范声明（依据规范文件.md 与 图片.rtf）
## ==============================================================================

## 1. 千早爱音（Anon）病房立绘差分
image anon hosp 01 smug = Transform("images/cha/Anon Hospital/anon-H-01-smug.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 02 boast = Transform("images/cha/Anon Hospital/anon-H-02-boast.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 03 curious_1 = Transform("images/cha/Anon Hospital/anon-H-03-curious-1.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 03 curious_2 = Transform("images/cha/Anon Hospital/anon-H-03-curious-2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 03 curious_3 = Transform("images/cha/Anon Hospital/anon-H-03-curious-3.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 04 shy_1 = Transform("images/cha/Anon Hospital/anon-H-04-shy-1.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 04 shy_2 = Transform("images/cha/Anon Hospital/anon-H-04-shy-2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 05 annoyed_1 = Transform("images/cha/Anon Hospital/anon-H-05-annoyed-1.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 05 annoyed_2 = Transform("images/cha/Anon Hospital/anon-H-05-annoyed-2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 06 pain = Transform("images/cha/Anon Hospital/anon-H-06-pain.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 07 normal_1 = Transform("images/cha/Anon Hospital/anon-H-07-norma-1.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 07 normal_2 = Transform("images/cha/Anon Hospital/anon-H-07-normal-2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 07 normal_3 = Transform("images/cha/Anon Hospital/anon-H-07-normal-3.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 08 gentle = Transform("images/cha/Anon Hospital/anon-H-08-gentle.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 09 confess = Transform("images/cha/Anon Hospital/anon-H-09-confess.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image anon hosp 10 tears = Transform("images/cha/Anon Hospital/anon-H-10-tears.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")

## 2. 高松灯（Tomori）病房全身立绘差分
## 文件名编号保留作注释，情绪属性与台词中 tomori_thought 的差分名对应。
image tomori ah = Transform("images/cha/Tomo Hospital/tomori-H-01-ah1.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori ah2 = Transform("images/cha/Tomo Hospital/tomori-H-01-ah2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori annoyed = Transform("images/cha/Tomo Hospital/tomori-H-02-annoyed.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori awkward = Transform("images/cha/Tomo Hospital/tomori-H-03-awkward.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori babble = Transform("images/cha/Tomo Hospital/tomori-H-04-babble.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori babble2 = Transform("images/cha/Tomo Hospital/tomori-H-04-babble2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori bitter = Transform("images/cha/Tomo Hospital/tomori-H-05-bitter.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori calm = Transform("images/cha/Tomo Hospital/tomori-H-06-calm.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori concern = Transform("images/cha/Tomo Hospital/tomori-H-07-concern.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori shy = Transform("images/cha/Tomo Hospital/tomori-H-08-shy.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori shy2 = Transform("images/cha/Tomo Hospital/tomori-H-08-shy2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori ehh = Transform("images/cha/Tomo Hospital/tomori-H-09-ehh.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori hmm = Transform("images/cha/Tomo Hospital/tomori-H-10-hmm.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori pout = Transform("images/cha/Tomo Hospital/tomori-H-11-pout.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori smile = Transform("images/cha/Tomo Hospital/tomori-H-12-smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori smile2 = Transform("images/cha/Tomo Hospital/tomori-H-12-smile2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori pain = Transform("images/cha/Tomo Hospital/tomori-H-13-pain.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori pain2 = Transform("images/cha/Tomo Hospital/tomori-H-13-pain2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori tears = Transform("images/cha/Tomo Hospital/tomori-H-14-tears.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori tears2 = Transform("images/cha/Tomo Hospital/tomori-H-14-tears2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori surprised = Transform("images/cha/Tomo Hospital/tomori-H-15-surprised.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori ramble = Transform("images/cha/Tomo Hospital/tomori-H-16-ramble.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori sadaway = Transform("images/cha/Tomo Hospital/tomori-H-17-sadaway.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori sullen = Transform("images/cha/Tomo Hospital/tomori-H-18-sullen.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori sullen2 = Transform("images/cha/Tomo Hospital/tomori-H-18-sullen2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori soft = Transform("images/cha/Tomo Hospital/tomori-H-19-soft.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori wtf = Transform("images/cha/Tomo Hospital/tomori-H-20-wtf.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori hm = Transform("images/cha/Tomo Hospital/tomori-H-21-hm.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori lol = Transform("images/cha/Tomo Hospital/tomori-H-22-lol.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image tomori lol2 = Transform("images/cha/Tomo Hospital/tomori-H-22-lol2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")

## 3. 椎名立希（Taki）立绘差分
image taki 01 glare = Transform("images/cha/Taki/Taki-glare-1.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image taki 01 glare_1 = Transform("images/cha/Taki/Taki-glare-1.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image taki 01 glare_2 = Transform("images/cha/Taki/Taki-glare-2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image taki 02 normal_1 = Transform("images/cha/Taki/Taki-normal-1.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image taki 02 normal_2 = Transform("images/cha/Taki/Taki-normal-2.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image taki 03 sad = Transform("images/cha/Taki/Taki-sad.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")

## 4. 长崎素世（Soyo）立绘差分
image soyo 01 smile = Transform("images/cha/Soyo/Soyo-smile.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")
image soyo 01 normal = Transform("images/cha/Soyo/Soyo-normal.png", zoom=STANDEE_ZOOM, xalign=STANDEE_X, yalign=STANDEE_AY, yoffset=STANDEE_Y, function=_char_sway, shader="standee.lit")

## 5. 高松灯（Tomori）主视角 Side Image 头像差分
image side tomori = Null()
image side tomori ah = "images/cha/Side/Side ah.png"
image side tomori ah2 = "images/cha/Side/Side ah2.png"
image side tomori annoyed = "images/cha/Side/Side annoyed.png"
image side tomori awkward = "images/cha/Side/Side awkward.png"
image side tomori babble = "images/cha/Side/Side babble.png"
image side tomori babble2 = "images/cha/Side/Side babble2.png"
image side tomori bitter = "images/cha/Side/Side bitter.png"
image side tomori calm = "images/cha/Side/Side calm.png"
image side tomori concern = "images/cha/Side/Side concern.png"
image side tomori shy = "images/cha/Side/Side shy.png"
image side tomori shy2 = "images/cha/Side/Side shy2.png"
image side tomori ehh = "images/cha/Side/Side ehh.png"
image side tomori hmm = "images/cha/Side/Side hmm.png"
image side tomori pout = "images/cha/Side/Side pout.png"
image side tomori smile = "images/cha/Side/Side smile.png"
image side tomori smile2 = "images/cha/Side/Side smile2.png"
image side tomori pain = "images/cha/Side/Side pain.png"
image side tomori pain2 = "images/cha/Side/Side pain2.png"
image side tomori tears = "images/cha/Side/Side tears.png"
image side tomori tears2 = "images/cha/Side/Side tears2.png"
image side tomori surprised = "images/cha/Side/Side surprised.png"
image side tomori ramble = "images/cha/Side/Side ramble.png"
image side tomori sadaway = "images/cha/Side/Side sadaway.png"
image side tomori sullen = "images/cha/Side/Side sullen.png"
image side tomori sullen2 = "images/cha/Side/Side sullen2.png"
image side tomori soft = "images/cha/Side/Side soft.png"
image side tomori wtf = "images/cha/Side/Side wtf.png"
image side tomori hm = "images/cha/Side/Side hm.png"
image side tomori lol = "images/cha/Side/Side lol.png"
image side tomori lol2 = "images/cha/Side/Side lol2.png"
