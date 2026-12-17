## 第十、十一章：门缝、车窗、海平线。所有影像留在 master，随场景撤走。
## 以 1920 x 1080 的画幅取景，不把立绘的鼠标视差烘进裁切。

image vow_corridor = "images/bg/corridor_04_blue.png"
image vow_sea = "images/bg/sea_04_orange.png"
image vow_fault = "images/bg/rehearsal_room_01_orange.png"

# 同一扇门：偷听、合拢、再开。画面只裁不压缩，门框里始终是走廊的消失点。
transform vow_gap(x, start_width, end_width, seconds):
    subpixel True
    pos (x, 540) anchor (0.5, 0.5)
    crop (960 - start_width // 2, 0, start_width, 1080)
    ease seconds crop (960 - end_width // 2, 0, end_width, 1080)

transform vow_horizon(y, height, seconds=1.8):
    subpixel True
    pos (960, y) anchor (0.5, 0.5)
    crop (0, 564, 1920, 2)
    easeout seconds crop (0, 565 - height // 2, 1920, height)

transform vow_dawn:
    subpixel True
    align (0.5, 0.5)
    crop (0, 564, 1920, 2)
    ease 3.6 crop (0, 0, 1920, 1080)

image vow_sunrise:
    Solid("#fff", xysize=(1920, 1080))
    mesh True
    shader "vow.sunrise"
    u_vow_glow 0.0
    easein 1.9 u_vow_glow 1.0

# 复查报告从爱音一边侵入排练室，橙色在承认谎言的一刻越过中线。
transform vow_divide:
    subpixel True
    pos (1920, 0) anchor (1.0, 0.0)
    crop (1918, 0, 2, 1080)
    easeout 0.5 crop (1010, 0, 910, 1080)
    ease 5.5 crop (910, 0, 1010, 1080)

transform vow_break:
    easein 0.28 crop (260, 0, 1660, 1080)
    easeout 0.14 crop (360, 0, 1560, 1080)

# 车窗阴影：近处的桥柱与远处的细杆以不同速度划过去，一组只经过一次。
transform vow_pillar(delay, duration):
    subpixel True
    xanchor 1.0 xpos 0 ypos 0
    pause delay
    linear duration xpos 2320

image vow_train = Fixed(
    At(Solid("#100f21a0", xysize=(192, 1080)), vow_pillar(0.00, 0.66)),
    At(Solid("#ffd3955c", xysize=(12, 1080)), vow_pillar(0.02, 0.66)),
    At(Solid("#0b132959", xysize=(32, 1080)), vow_pillar(0.12, 1.32)),
    At(Solid("#0b132959", xysize=(12, 1080)), vow_pillar(0.15, 1.32)),
    At(Solid("#100f2185", xysize=(296, 1080)), vow_pillar(0.53, 0.66)))

# 从指缝中滑落的旧景。最后一格不落地，提前褪成空白。
transform vow_slip(left, top, width, delay):
    subpixel True
    crop (left, top, width, 152)
    pos (left, top) alpha 0.0
    pause delay
    parallel:
        easeout 0.24 alpha 0.88
        linear 0.42 alpha 0.8
        easein 0.6 alpha 0.0
    parallel:
        easein 1.3 yoffset 620

image vow_memories = Fixed(
    At("images/bg/rehearsal_room_01_blue.png", vow_slip(0, 105, 1020, 0.0)),
    At("images/bg/station_02_orange.png", vow_slip(860, 300, 1060, 0.18)),
    At("images/bg/corridor_04_blue.png", vow_slip(230, 175, 1170, 0.44)))

init -4 python:
    renpy.register_shader("vow.sunrise",
        variables="""
            uniform float u_vow_glow;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="v_tex_coord = a_tex_coord;",
        fragment_300="""
            vec2 p = v_tex_coord - vec2(0.52, 0.524);
            float spread = 0.007 + u_vow_glow * 0.69;
            float rim = exp(-abs(p.y) / spread);
            float core = 1.0 - smoothstep(0.0, spread, length(p * vec2(1.78, 1.0)));
            vec3 color = mix(vec3(1.0, 0.60, 0.39), vec3(1.0, 0.99, 0.93), rim);
            gl_FragColor = vec4(color, 1.0) * min(1.0, rim * 0.66 + core * 0.57);
        """)

    # 光从床头一侧射进。光带的投影在左边渐虚，与原图印刷网点叠合。
    renpy.register_shader("vow.blinds",
        variables="""
            uniform float u_vow_open;
            uniform float u_vow_lift;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="v_tex_coord = a_tex_coord;",
        fragment_300="""
            vec2 uv = v_tex_coord;
            float slat = abs(fract((uv.y - 0.29 * uv.x + u_vow_lift) * 8.0) - 0.5);
            float penumbra = 0.028 + 0.09 * (1.0 - uv.x);
            float sun = 1.0 - smoothstep(u_vow_open - penumbra, u_vow_open + penumbra, slat);
            float edge = smoothstep(0.04, 0.68, uv.x) * (1.0 - smoothstep(0.74, 1.1, uv.y));
            vec4 shade = vec4(0.016, 0.014, 0.039, 0.34);
            vec4 light = vec4(0.24, 0.191, 0.134, 0.24);
            gl_FragColor = edge * mix(shade, light, sun);
        """)

    # 每列的速度选整数，使 ATL 在 12 秒的行程末尾无缝接回。
    # 雨丝到失重时缩为点；前后景用同一时间轴，随字幕一同倒转。
    renpy.register_shader("vow.rain",
        variables="""
            uniform float u_vow_travel;
            uniform float u_vow_streak;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="v_tex_coord = a_tex_coord;",
        fragment_functions="""
            float vow_drop(vec2 uv, float cells, float seed, float travel, float streak) {
                vec2 p = uv * vec2(cells, 4.0);
                float col = floor(p.x) + seed;
                vec3 h = fract(vec3(col) * vec3(0.1031, 0.1313, 0.0973));
                h += dot(h, h.yzx + 33.33);
                h = fract((h.xxy + h.yzz) * h.zyx);
                float speed = floor(39.0 + 42.0 * h.y);
                float x = abs(fract(p.x) - (0.18 + 0.64 * h.x)) * 1920.0 / cells;
                float y = abs(fract(p.y - travel * speed + h.z) - 0.5) * 270.0;
                float length_px = 1.7 + streak * (6.0 + 26.0 * h.y);
                float width_px = 0.7 + 0.72 * h.z + 0.65 * (1.0 - streak);
                float coverage = 1.0 - smoothstep(0.0, width_px, x);
                return coverage * (1.0 - smoothstep(0.0, length_px, y)) * (0.28 + 0.7 * h.z);
            }
        """,
        fragment_300="""
            float front = vow_drop(v_tex_coord, 96.0, 12.0, u_vow_travel, u_vow_streak);
            float distant = vow_drop(v_tex_coord, 225.0, 138.0, u_vow_travel, u_vow_streak);
            vec4 silver = vec4(0.88, 0.955, 1.0, 1.0);
            vec4 ink = vec4(0.055, 0.093, 0.20, 1.0);
            gl_FragColor = silver * front + ink * distant * 0.6 * (1.0 - front);
        """)

    # 六根弦从拨弦点向左右传振，衰减后在海平面重合。
    renpy.register_shader("vow.strings",
        variables="""
            uniform float u_vow_note;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="v_tex_coord = a_tex_coord;",
        fragment_300="""
            float d = abs(v_tex_coord.x - 0.52);
            float y = v_tex_coord.y * 1080.0 - 566.0;
            float stroke = 0.0;
            float shadow = 0.0;
            for (int i = 0; i < 6; ++i) {
                float key = float(i);
                float t = u_vow_note - d * 0.95 - key * 0.024;
                float line = ((key - 2.5) * 34.0 + sin(t * (20.0 + key * 2.0)) * 60.0)
                           * exp(-max(0.0, t) * 2.0);
                float hit = smoothstep(0.0, 0.06, t);
                shadow += hit * (1.0 - smoothstep(0.4, 4.2, abs(y - line - 2.0)));
                stroke += hit * (1.0 - smoothstep(0.6, 2.5, abs(y - line)));
            }
            vec4 copper = vec4(0.43, 0.12, 0.04, 0.8) * min(shadow, 1.0);
            gl_FragColor = mix(copper, vec4(1.0, 0.95, 0.72, 1.0), min(stroke, 1.0));
        """)

image vow_slats:
    Solid("#fff", xysize=(1920, 1080))
    mesh True
    shader "vow.blinds"
    u_vow_open 0.025 u_vow_lift 0.0
    alpha 0.0
    parallel:
        easeout 1.2 alpha 1.0
    parallel:
        ease 4.6 u_vow_open 0.17 u_vow_lift 0.038
        ease 9.0 u_vow_open 0.105 u_vow_lift 0.052

image vow_rain = Solid("#fff", xysize=(1920, 1080))

transform vow_fall:
    mesh True
    shader "vow.rain"
    u_vow_streak 1.0
    alpha 0.0
    parallel:
        easein 0.55 alpha 0.90
    parallel:
        u_vow_travel 0.0
        linear 12.0 u_vow_travel 1.0
        repeat

transform vow_reverse:
    mesh True
    shader "vow.rain"
    alpha 1.0
    u_vow_travel -0.035 u_vow_streak 1.0
    easeout 0.64 u_vow_travel 0.0 u_vow_streak 0.0
    pause 0.65
    easein 1.2 u_vow_travel -0.04 u_vow_streak 0.42
    vow_rise

transform vow_rise:
    mesh True
    shader "vow.rain"
    u_vow_streak 0.42
    u_vow_travel -0.04
    linear 16.0 u_vow_travel -1.04
    repeat

init python:
    class VowPebble(renpy.Displayable):
        def render(self, width, height, st, at):
            rock = renpy.Render(60, 44)
            face = rock.canvas()
            face.polygon("#171425", [(1, 21), (11, 6), (34, 1), (54, 10), (59, 30), (42, 42), (14, 38)])
            face.polygon("#8889a2", [(1, 21), (11, 6), (34, 1), (50, 9), (23, 14)])
            face.polygon("#fff3d6", [(11, 6), (34, 1), (25, 7), (9, 11)])
            return rock

transform vow_scatter(index):
    subpixel True
    anchor (0.5, 0.5) pos (940, 1140)
    xysize (22 + index % 4 * 8, 18 + index % 3 * 6)
    pause ((index * 5 % 13) * 0.026)
    parallel:
        easeout 1.35 xpos (100 + index * 137)
    parallel:
        easeout 1.1 ypos (70 + index * 237 % 409)
        linear 1.5 ypos -80
    parallel:
        linear 2.5 rotate (155 + index * 29) zoom 0.18

image vow_pebbles = Fixed(*[At(VowPebble(), vow_scatter(i)) for i in range(13)])

image vow_chord:
    Solid("#fff", xysize=(1920, 1080))
    mesh True
    shader "vow.strings"
    u_vow_note 0.0
    parallel:
        linear 2.35 u_vow_note 2.35
    parallel:
        pause 1.3
        ease 1.05 alpha 0.0

# 文字沿垂直方向浮出版面。以 Ren'Py 每个字的出字时间为准，不另设计时器。
init -4 python:
    renpy.register_textshader("vow_ink",
        include_default=False, extra_slow_time=0.19,
        variables="""
            uniform float u_text_slow_time;
            uniform float u_text_slow_duration;
            uniform float u_text_to_drawable;
            attribute float a_text_min_time;
            varying float v_vow_ink;
        """,
        vertex_25="""
            float elapsed = u_text_slow_time - a_text_min_time;
            v_vow_ink = u_text_slow_duration > 0.0 ? smoothstep(0.0, 0.18, elapsed) : 1.0;
            gl_Position.y += 16.0 * (1.0 - v_vow_ink) * u_text_to_drawable;
        """,
        fragment_350="gl_FragColor *= v_vow_ink;")

transform vow_rule(right=False):
    subpixel True
    xanchor (1.0 if right else 0.0)
    xzoom 0.002
    easeout 0.76 xzoom 1.0

transform vow_listen:
    subpixel True
    easeout 0.6 xalign 0.77 zoom 1.05

transform vow_leaf:
    xoffset -870
    easeout 0.36 xoffset 0

define vow_verse = dict(font="fonts/ChillHuoSong_F_Regular.otf", textshader="vow_ink", outlines=[])

# 只接管选中的 say 语句，历史、续句、标点停顿和自动播放仍走原角色。
screen vow_report(who, what, **kwargs):
    key "history" action OpenHistory()
    add "vow_corridor" at vow_gap(1470, 490, 276, 1.7)
    add Solid("#fbfbfc", xysize=(1920, 268)) ypos 406
    add Solid("#b13c36", xysize=(1120, 3)) xpos 238 ypos 658 at vow_rule
    text what id "what":
        properties vow_verse
        pos (232, 544) yanchor 0.5 xsize 1480 line_spacing 20
        size 42 color "#111522" slow_cps 46

screen vow_aside(who, what, **kwargs):
    key "history" action OpenHistory()
    add Solid("#080912ef", xysize=(870, 1080)) at vow_leaf
    add Solid("#ffb6ad", xysize=(608, 2)) xpos 140 ypos 618 at vow_rule
    text what id "what":
        properties vow_verse
        pos (124, 527) yanchor 0.5 xsize 735
        size 55 color "#fff6ed" slow_cps 19

screen vow_beat(who, what, **kwargs):
    key "history" action OpenHistory()
    text what id "what":
        properties vow_verse
        align (0.5, 0.60) xsize 1600 text_align 0.5
        size 62 color "#fffbf2" slow_cps 15

screen vow_name(who, what, ed_accent, answer=False, **kwargs):
    key "history" action OpenHistory()
    add Solid(ed_accent, xysize=(716, 2)) xpos (870 if answer else 154) ypos 510 at vow_rule(answer)
    text what id "what":
        properties vow_verse
        pos (148, 420) xsize 860
        size 39 color "#fffbf2" line_spacing 64 slow_cps 13

transform vow_attack:
    subpixel True
    zoom 1.55 alpha 0.3
    easeout 0.19 zoom 1.0 alpha 1.0

screen vow_downbeat(who, what, **kwargs):
    key "history" action OpenHistory()
    text what id "what":
        font "fonts/ChillHuoSong_F_ExBold.otf"
        pos (430, 478) anchor (0.5, 0.5) xsize 780 text_align 0.5
        size 134 color "#fff6e1"
        outlines [(2, "#311621", 0, 0), (0, "#aa4135", -9, 7)]
        at vow_attack

# 问号从三个变成零个，两边的声音也逐句靠拢。空名牌之后只剩纸上的字。
transform vow_close(distance):
    subpixel True
    xoffset (distance * 0.18)
    easeout 0.62 xoffset 0

screen vow_voice(who, what, offset=0, **kwargs):
    key "history" action OpenHistory()
    fixed:
        pos (960 + offset, 540)
        xysize (920, 300) anchor (0.5, 0.5)
        at vow_close(offset)
        if who:
            text who id "who":
                font "fonts/SourceHanSerifCN-ExtraLight.otf"
                size 32 color "#686775" xalign 0.5 ypos 12 xsize 300 text_align 0.5
        text what id "what":
            properties vow_verse
            align (0.5, 0.5) xsize 920 text_align 0.5
            size 49 color "#080810" slow_cps 26

screen vow_letter(who, what, **kwargs):
    key "history" action OpenHistory()
    text what id "what":
        textshader "vow_ink" outlines []
        font "fonts/Xiaolai-Regular.ttf"
        size 60 slow_cps 10 color "#10121d"
        align (0.5, 0.5) xsize 1560 text_align 0.5
