## lyric_light.rpy — 第九章唱歌段的歌词光效
## 背景铺一层黑幕，歌词块出现时以歌词块中心为焦点做径向渐变透光：
##   从中心向外连续衰减到完全遮住（聚光灯焦点感），歌词文字逐字快速淡入（文本着色器 lyric.in）。
## 用到：
##   screen singing_stage  ->  add "ed_lyric_dim" at lyric_dim_fx
##   screen lyric_say      ->  text what at lyric_pop_in（_lyric_pop_sway 做透明度+鼠标视差）
##   style lyric_base      ->  textshader "lyric.in"
## 光斑中心直接从“当前真正显示的” lyric_say 屏幕 scope 读 lx/ly，并叠加与文字相同的
## _lyric_sway 弹簧偏移：屏幕预测（prediction，会以未来歌词参数重入屏幕）不会再把光斑
## 挪到别的歌词位置去。

init -4 python:
    import renpy.display.core as _ly_core

    ## 文本着色器：每个字到达自己的显示时间后，用 u__fade 秒从透明平滑淡入
    def _lyric_fade_adjust(ts, u__fade, **kwargs):
        ts.extra_slow_time = u__fade

    renpy.register_textshader(
        "lyric.in",
        glsl=300,
        include_default=False,
        adjust_function=_lyric_fade_adjust,
        variables="""
        uniform float u_text_slow_time;
        uniform float u__fade;
        in float a_text_time;
        out float v_text_time;
        """,
        vertex_200="""
        v_text_time = a_text_time;
        """,
        fragment_350="""
        float l__k = clamp((u_text_slow_time - v_text_time) / max(u__fade, 0.001), 0.0, 1.0);
        l__k = l__k * l__k * (3.0 - 2.0 * l__k);
        fragment_color *= l__k;
        """,
        u__fade=0.32,
        doc="Lyric per-character quick fade-in.",
    )

    ## 聚光灯池：以当前歌词块中心为圆心、按椭圆半径平滑衰减的黑幕，
    ##   中心附近几乎完全透出背景（= 聚光灯焦点），向外连续渐变到完全遮住。
    ##   真正的径向渐变，不再对文字 alpha 做阈值采样，因此没有硬边或水渍轮廓。
    renpy.register_shader(
        "lyric.dim",
        variables="""
            uniform float u_dim;
            uniform float u_hole;
            uniform vec2 u_center;
            uniform vec2 u_radii;
            uniform vec2 u_screen;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="""
            v_tex_coord = a_tex_coord;
        """,
        fragment_300="""
            vec2 l_px = v_tex_coord * u_screen;
            float l_d = length((l_px - u_center) / u_radii);
            float l_h = 1.0 - smoothstep(0.50, 1.0, l_d);
            gl_FragColor = vec4(0.0, 0.0, 0.0, u_dim * (1.0 - l_h * u_hole));
        """
    )

    ## 当前歌词块中心/时间：由真正显示的 lyric_say 屏幕 scope 决定
    _LYRIC_FOCUS = {"center": (-9999.0, -9999.0), "key": None, "t0": 0.0}

    def _lyric_pop_sway(trans, st, at):
        ## 歌词出现：0.25s 线性淡入 + 与光斑共用的鼠标视差弹簧
        trans.alpha = min(1.0, max(0.0, st / 0.25))
        return _lyric_sway(trans, st, at)

    def _lyric_dim_dyn(st, at):
        scr = renpy.get_screen("lyric_say")
        if scr is not None:
            sc = scr.scope
            lx = sc.get("lx")
            ly = sc.get("ly")
            key = (sc.get("what"), lx, ly)
            if _LYRIC_FOCUS["key"] != key:
                _LYRIC_FOCUS["key"] = key
                _LYRIC_FOCUS["center"] = (float(lx), float(ly))
                _LYRIC_FOCUS["t0"] = _ly_core.get_time()
            cx, cy = _LYRIC_FOCUS["center"]
            ## 与歌词文本相同的偏移（文字 transform 用 int(round(self.x/y))）
            try:
                ox = int(round(_lyric_sway.x))
                oy = int(round(_lyric_sway.y))
            except NameError:
                ox = oy = 0
            cx += ox
            cy += oy
            fade = max(0.0, min(1.0, (_ly_core.get_time() - _LYRIC_FOCUS["t0"]) / 0.40))
            fade = fade * fade * (3.0 - 2.0 * fade)
            hole = 0.92 * fade
        else:
            cx, cy = -9999.0, -9999.0
            hole = 0.0
        d = Transform(Solid("#000000"), mesh=True, shader="lyric.dim",
                      u_dim=0.88, u_hole=hole,
                      u_center=(cx, cy), u_radii=(680.0, 440.0),
                      u_screen=(1920.0, 1080.0))
        return d, 0.0

    renpy.image("ed_lyric_dim", DynamicDisplayable(_lyric_dim_dyn))
