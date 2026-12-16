## main_menu_fx.rpy — 主菜单分层景深视差、海浪波光、发丝/衣带风摆、落日炫光与海风微粒特效
##
## 依赖素材（由 tools/build_main_menu_assets.py 生成于 images/main_menu/）：
##   - main_menu_bg_sea.png       (2048x1152 RGB 无鬼影落日海面背景层)
##   - main_menu_chars.png        (2048x1152 RGBA 灯/爱音前景人物层)
##   - main_menu_motion_mask.png  (2048x1152 RGB 发丝/衣带局部风场权重与相位遮罩)
##   - main_menu_scrim.png        (1920x1080 RGBA 仅作用于左下/右下排版区的柔和压暗)
##   - main_menu_dust_dot.png     (64x64 RGBA 柔光散景光点贴图)

init -4 python:
    import math
    import time as _mm_time

    # ==========================================================================
    # 1. GLSL 着色器注册（Ren'Py 8.5 GL2 管线）
    # ==========================================================================

    # 1.1 远景落日海面：双相位连续流场（真实水流斜向推进）+ 涌浪微振 + 波峰暖金闪烁
    renpy.register_shader("mm.sunset_sea",
        variables="""
            uniform sampler2D tex0;
            uniform vec2 u_model_size;
            uniform float u_time;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="""
            v_tex_coord = a_tex_coord;
        """,
        fragment_300="""
            const vec3 LUMA_W = vec3(0.299, 0.587, 0.114);
            vec2 px = 1.0 / max(u_model_size, vec2(1.0));
            vec2 uv = v_tex_coord;

            // 原图浪脊切线 dir (~24° 右上斜浪) 与向岸水流法线 flow_n
            vec2 dir = normalize(vec2(0.91, -0.41));
            vec2 flow_n = normalize(vec2(0.41, 0.91));
            float coord_along = dot(uv, dir);
            float coord_perp = dot(uv, flow_n);

            // 2-octave 连续 fBm 湍流扰动水流局部流速
            float turb = 0.0;
            float t_amp = 0.62;
            vec2 tq = uv * vec2(7.0, 5.0) - flow_n * (u_time * 0.035);
            for (int i = 0; i < 2; i++) {
                vec2 ip = floor(tq);
                vec2 fp = fract(tq);
                vec2 su = fp * fp * (3.0 - 2.0 * fp);
                float a = fract(sin(dot(ip, vec2(127.1, 311.7))) * 43758.5453);
                float b = fract(sin(dot(ip + vec2(1.0, 0.0), vec2(127.1, 311.7))) * 43758.5453);
                float c = fract(sin(dot(ip + vec2(0.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
                float d = fract(sin(dot(ip + vec2(1.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
                turb += t_amp * mix(mix(a, b, su.x), mix(c, d, su.x), su.y);
                tq *= 2.03;
                t_amp *= 0.5;
            }

            // 四边保护与岸线浅滩自然减弱
            float edge_fade = smoothstep(0.0, 0.04, uv.x) * smoothstep(1.0, 0.96, uv.x)
                            * smoothstep(0.0, 0.04, uv.y) * smoothstep(1.0, 0.96, uv.y);
            float sea_zone = 1.0 - smoothstep(0.58, 0.94, uv.y);

            // 双相位 Flow-Map 连续斜向水流平流（避免原地来回摇晃）
            float phase0 = fract(u_time * 0.125);
            float phase1 = fract(u_time * 0.125 + 0.5);
            float flow_blend = abs(2.0 * phase0 - 1.0);

            vec2 flow_vec = (flow_n * 0.88 + dir * ((turb - 0.48) * 0.95)) * (10.5 * px) * edge_fade * sea_zone;

            // 叠加柔和涌浪微振
            float wave1 = sin(coord_perp * 42.0 - u_time * 1.45 + coord_along * 7.0);
            float wave2 = sin(coord_perp * 74.0 - u_time * 2.15 - coord_along * 12.0);
            vec2 rip_disp = (flow_n * (wave1 * 0.65 + wave2 * 0.35) * 2.2 + dir * wave2 * 0.9) * px * edge_fade * sea_zone;

            vec2 suv0 = clamp(uv - flow_vec * (phase0 - 0.5) + rip_disp, 0.001, 0.999);
            vec2 suv1 = clamp(uv - flow_vec * (phase1 - 0.5) + rip_disp, 0.001, 0.999);
            vec4 base = mix(texture2D(tex0, suv0), texture2D(tex0, suv1), flow_blend);
            float luma = dot(base.rgb, LUMA_W);

            // 沿浪脊斜向流动的双层暖金波光闪烁
            float crest = smoothstep(0.75, 0.95, luma) * (1.0 - smoothstep(0.45, 0.82, uv.y));
            float sparkle_a = sin(coord_along * 78.0 + coord_perp * 52.0 - u_time * 2.6);
            float sparkle_b = cos(coord_along * 48.0 - coord_perp * 66.0 + u_time * 1.9);
            float shimmer = max(0.0, sparkle_a * sparkle_b);
            vec3 sun_gold = vec3(1.0, 0.88, 0.62);

            // 落日高光点 (0.40, 0.14) 的缓慢呼吸暖光
            float d_sun = length((uv - vec2(0.40, 0.14)) * vec2(1.4, 1.0));
            float breath = 0.5 + 0.5 * sin(u_time * 0.65);
            float sun_glow = exp(-3.4 * d_sun * d_sun) * (0.04 + 0.045 * breath);

            vec3 out_rgb = base.rgb + sun_gold * (crest * shimmer * 0.20 + sun_glow);
            gl_FragColor = vec4(clamp(out_rgb, 0.0, 1.0), base.a);
        """
    )

    # 1.2 前景人物：7K 原生遮罩驱动的阵风发丝微颤（R）与衣领/领带/裙摆拍风轻摆（G）
    renpy.register_shader("mm.hair_cloth_wind",
        variables="""
            uniform sampler2D tex0;
            uniform sampler2D tex1;
            uniform vec2 u_model_size;
            uniform float u_time;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="""
            v_tex_coord = a_tex_coord;
        """,
        fragment_300="""
            vec2 px = 1.0 / max(u_model_size, vec2(1.0));
            vec2 uv = v_tex_coord;
            vec4 mask = texture2D(tex1, uv);

            float hair_w = mask.r;
            float cloth_w = mask.g;
            float phase = mask.b;

            if (hair_w + cloth_w < 0.002) {
                gl_FragColor = texture2D(tex0, uv);
            } else {
                // 有机海风阵风包络，自然起伏
                float gust = 0.58 + 0.42 * (0.62 * sin(u_time * 0.58) + 0.38 * sin(u_time * 1.31 + 1.3));

                // 发丝（爱音长发 + 灯短发发尾）：主行波 + 轻浮升 + 独立发丝高频微颤
                float h_wave = 0.66 * sin(u_time * 2.05 - phase * 5.6)
                             + 0.34 * sin(u_time * 3.65 - phase * 9.2 + uv.y * 4.5);
                float h_lift = 0.5 + 0.5 * sin(u_time * 1.25 - phase * 3.2);
                float h_strand = sin(uv.y * 44.0 - u_time * 3.9 + uv.x * 16.0) * (hair_w * hair_w) * 1.4;
                vec2 h_disp = (vec2(0.92, -0.36) * (h_wave * 6.4 * gust + h_strand) + vec2(0.35, -0.94) * (h_lift * 1.8 * gust)) * hair_w * px;

                // 衣领 / 领带丝带 / 卫衣帽领 / 裙摆：双频织物轻颤 + 阵风斜抬
                float c_env = (0.55 + 0.45 * sin(u_time * 0.92 + phase * 2.4)) * gust;
                float c_flutter = sin(u_time * 3.1 - phase * 6.8) * 0.68
                                + sin(u_time * 5.6 - phase * 10.4 + uv.y * 6.0) * 0.32;
                float c_lift = 0.4 + 0.6 * sin(u_time * 1.45 - phase * 3.5);
                vec2 c_disp = (vec2(0.76, -0.65) * (c_env * c_flutter * 3.8) + vec2(0.25, -0.97) * (c_lift * 1.0 * gust)) * cloth_w * px;

                vec2 src_uv = clamp(uv - (h_disp + c_disp) * smoothstep(1.0, 0.93, uv.y), 0.0, 1.0);
                // 防止位移跨越进严格锁定的五官/双手零区边缘产生拉扯
                vec4 src_mask = texture2D(tex1, src_uv);
                float guard = smoothstep(0.0, 0.08, src_mask.r + src_mask.g + 0.04);
                vec2 safe_uv = mix(uv, src_uv, guard);

                gl_FragColor = texture2D(tex0, safe_uv);
            }
        """
    )

    # 1.3 去 AI 化有机落日暖金溢光 + 极轻 24fps 胶片细颗粒（配合 blend "add" 叠加）
    renpy.register_shader("mm.sunset_flare",
        variables="""
            uniform sampler2D tex0;
            uniform vec2 u_model_size;
            uniform float u_time;
            uniform vec2 u_mouse;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="""
            v_tex_coord = a_tex_coord;
        """,
        fragment_300="""
            vec2 uv = v_tex_coord;
            vec2 aspect = vec2(u_model_size.x / max(u_model_size.y, 1.0), 1.0);

            // 光源随鼠标微幅偏移，保留大气扩散感、去除人造圆形鬼影光斑
            vec2 sun = vec2(0.40, 0.14) + u_mouse * vec2(0.015, 0.008);
            vec2 delta = (uv - sun) * aspect;
            float dist = length(delta);

            float breath = 0.88 + 0.12 * sin(u_time * 0.65);

            // 柔和低频太阳暖金核心与宽幅空气漫射光晕
            float core = exp(-5.2 * dist * dist) * 0.20 * breath;
            float wide_halo = exp(-1.15 * dist * dist) * 0.095 * breath;

            // 极柔和的斜向余晖光幕（非硬直激光线）
            float diag = dot(delta, normalize(vec2(0.92, -0.39)));
            float perp = dot(delta, normalize(vec2(0.39, 0.92)));
            float veil = exp(-perp * perp * 8.5) * exp(-abs(diag) * 1.45) * 0.065 * breath;

            // 边缘自然衰减
            float edge = smoothstep(0.0, 0.06, uv.x) * smoothstep(1.0, 0.94, uv.x)
                       * smoothstep(0.0, 0.06, uv.y) * smoothstep(1.0, 0.94, uv.y);

            // 24fps 轻度模拟 35mm 有机胶片细颗粒（随光强略增，暗部克制）
            float q_t = floor(u_time * 24.0);
            float grain = fract(sin(dot(uv * u_model_size + q_t * vec2(17.3, 43.1), vec2(12.9898, 78.233))) * 43758.5453);
            float micro_grain = (grain - 0.5) * 0.022;

            vec3 c_core = vec3(1.0, 0.88, 0.68);
            vec3 c_veil = vec3(1.0, 0.72, 0.46);
            vec3 flare = c_core * (core + wide_halo) + c_veil * veil + vec3(0.95, 0.78, 0.60) * max(0.0, micro_grain);

            gl_FragColor = vec4(clamp(flare * edge, 0.0, 1.0), 0.0);
        """
    )

    # 1.4 “开始游戏” 35mm 胶片橙色过曝漏光着色器（u_burn: 0.0 -> 1.0 驱动）
    renpy.register_shader("mm.film_burn_orange",
        variables="""
            uniform sampler2D tex0;
            uniform vec2 u_model_size;
            uniform float u_burn;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="""
            v_tex_coord = a_tex_coord;
        """,
        fragment_300="""
            vec2 uv = v_tex_coord;
            float p = clamp(u_burn, 0.0, 1.0);

            // 3 倍频有机漏光云团（随 p 自右侧/右上角向全画幅扑面漫延）
            float f = 0.0;
            float amp = 0.52;
            vec2 q = uv * vec2(2.6, 1.7) + vec2(-p * 0.45, p * 0.22);
            for (int i = 0; i < 3; i++) {
                vec2 ip = floor(q);
                vec2 fp = fract(q);
                vec2 u = fp * fp * (3.0 - 2.0 * fp);
                float a = fract(sin(dot(ip, vec2(127.1, 311.7))) * 43758.5453);
                float b = fract(sin(dot(ip + vec2(1.0, 0.0), vec2(127.1, 311.7))) * 43758.5453);
                float c = fract(sin(dot(ip + vec2(0.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
                float d = fract(sin(dot(ip + vec2(1.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
                f += amp * mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
                q = q * 2.07 + vec2(13.4, 7.1);
                amp *= 0.5;
            }

            // 胶片乳剂粗颗粒
            float emul = fract(sin(dot(uv * u_model_size * 0.55 + p * 71.0, vec2(91.7, 29.3))) * 24634.6345);
            float sweep = mix(1.0 - uv.x * 0.55 - uv.y * 0.35, 1.0, smoothstep(0.15, 0.85, p));
            float env = sin(3.14159265 * pow(p, 0.65));
            float energy = clamp((sweep * 0.72 + f * 0.58 + (emul - 0.5) * 0.14) * env * 1.48, 0.0, 1.4);

            // 深焦橙红 -> 柯达饱和橙 -> 过曝暖白芯
            vec3 deep_orange = vec3(0.78, 0.19, 0.04);
            vec3 kodak_orange = vec3(1.00, 0.44, 0.09);
            vec3 hot_cream = vec3(1.00, 0.91, 0.72);

            vec3 col = mix(deep_orange, kodak_orange, smoothstep(0.10, 0.58, energy));
            col = mix(col, hot_cream, smoothstep(0.62, 1.25, energy));

            gl_FragColor = vec4(clamp(col * energy, 0.0, 1.0), 0.0);
        """
    )

    # ==========================================================================
    # 2. 分层鼠标景深视差系统（独立二阶弹簧物理 + 人物前后景深微缩放）
    # ==========================================================================

    _mm_parallax_paused = [False]

    def mm_parallax_set_paused(paused):
        _mm_parallax_paused[0] = bool(paused)

    class MainMenuParallax(object):
        """主菜单独立分层视差：复用二阶弹簧阻尼与鼠标归一化逻辑，支持 Z 轴轻微前后景深缩放。"""

        def __init__(self, amp_x, amp_y, stiff=60.0, damp=0.76,
                     zoom_base=1.0, zoom_mouse=0.0, zoom_breath=0.0, y_align=0.5):
            self.amp_x = amp_x
            self.amp_y = amp_y
            self.stiff = stiff
            self.damp = damp
            self.zoom_base = zoom_base
            self.zoom_mouse = zoom_mouse
            self.zoom_breath = zoom_breath
            self.y_align = y_align
            self.x = 0.0
            self.y = 0.0
            self.vx = 0.0
            self.vy = 0.0
            self.z = zoom_base
            self.t = None

        def __call__(self, trans, st, at):
            trans.xalign = 0.5
            trans.yalign = self.y_align

            if not persistent.mouse_sway:
                self.x = self.y = 0.0
                self.vx = self.vy = 0.0
                self.z = self.zoom_base
                trans.xoffset = 0
                trans.yoffset = 0
                trans.zoom = self.zoom_base
                return 0.1

            if _mm_parallax_paused[0]:
                tx, ty = 0.0, 0.0
                tz = self.zoom_base
            else:
                nx, ny = _mouse_norm()
                tx = nx * self.amp_x
                ty = ny * self.amp_y
                center_prox = 1.0 - min(1.0, math.hypot(nx, ny) / 1.414)
                breath = math.sin(st * 0.9) * self.zoom_breath if self.zoom_breath else 0.0
                tz = self.zoom_base + self.zoom_mouse * center_prox + breath

            now = _mm_time.monotonic()
            dt = 0.016 if self.t is None else max(0.001, min(0.08, now - self.t))
            self.t = now

            kk = self.stiff
            cc = 2.0 * self.damp * math.sqrt(kk)
            steps = max(1, min(6, int(dt / 0.016 + 0.999)))
            h = dt / steps

            for _ in range(steps):
                ax = (tx - self.x) * kk - self.vx * cc
                self.vx += ax * h
                self.x += self.vx * h

                ay = (ty - self.y) * kk - self.vy * cc
                self.vy += ay * h
                self.y += self.vy * h

            self.z += (tz - self.z) * min(1.0, dt * 5.0)

            if abs(tx - self.x) < 0.35 and abs(self.vx) < 1.5:
                self.x = tx
                self.vx = 0.0
            if abs(ty - self.y) < 0.35 and abs(self.vy) < 1.5:
                self.y = ty
                self.vy = 0.0

            trans.xoffset = int(round(self.x))
            trans.yoffset = int(round(self.y))
            trans.zoom = self.z

            if self.zoom_breath > 0.0:
                return 0.0
            if abs(tx - self.x) + abs(ty - self.y) > 0.35 or abs(self.vx) + abs(self.vy) > 1.5:
                return 0.0
            return 0.04

    # 远景海面 (+14/+7, 1.015x 过扫描安全边) 与中景人物 (-14/-6, 1.03x+底边 yalign=0.58 锁底)
    _mm_sway_bg = MainMenuParallax(14.0, 7.0, stiff=40.0, damp=0.72, zoom_base=1.015, y_align=0.5)
    _mm_sway_chars = MainMenuParallax(-14.0, -6.0, stiff=74.0, damp=0.78,
                                      zoom_base=1.03, zoom_mouse=0.010, zoom_breath=0.0025, y_align=0.58)
    _mm_sway_fg = MainMenuParallax(-28.0, -14.0, stiff=110.0, damp=0.80, zoom_base=1.0, y_align=0.5)

    def _mm_film_burn_updater(trans, st, at):
        # 在转场窗口 0.07s ~ 0.62s 内输出 0.0 -> 1.0 橙色曝光推进
        p = max(0.0, min(1.0, (st - 0.07) / 0.55))
        trans.u_burn = p
        return 0.016 if st < 0.72 else None

    class _MMFlareMouseUpdater(object):
        def __init__(self):
            self.mx = 0.0
            self.my = 0.0

        def __call__(self, trans, st, at):
            if _mm_parallax_paused[0] or not persistent.mouse_sway:
                nx, ny = 0.0, 0.0
            else:
                nx, ny = _mouse_norm()
            self.mx += (nx - self.mx) * 0.12
            self.my += (ny - self.my) * 0.12
            trans.u_mouse = (self.mx, self.my)
            return 0.016

    _mm_flare_mouse = _MMFlareMouseUpdater()

    # ==========================================================================
    # 3. 海岸暖金光尘粒子 Displayable（22 颗近景飘浮光点）
    # ==========================================================================

    class MainMenuLightDust(renpy.Displayable):
        """主菜单前景海风微尘：克制 12 颗小微粒顺海风慢速飘浮。"""

        def __init__(self, count=12, **kwargs):
            super(MainMenuLightDust, self).__init__(**kwargs)
            self.count = count
            self.sprite = Image("images/main_menu/main_menu_dust_dot.png")
            self.particles = []
            for i in range(count):
                gx = ((i * 0.6180339887498949 + 0.09) % 1.0)
                gy = ((i * 0.3819660112501051 + 0.17) % 1.0)
                depth = 0.35 + ((i * 0.7548776662466927) % 0.65)
                size = int(6 + depth * 9)
                speed_x = 10.0 + depth * 18.0
                speed_y = -(6.0 + depth * 13.0)
                phase = i * 1.13
                base_alpha = 0.12 + (1.0 - depth) * 0.12
                tint = "#FFF0C8" if (i % 3 != 0) else "#FFD6CC"
                self.particles.append({
                    "x0": gx * 2048.0,
                    "y0": gy * 1152.0,
                    "size": size,
                    "vx": speed_x,
                    "vy": speed_y,
                    "phase": phase,
                    "alpha": base_alpha,
                    "tint": tint,
                })

        def render(self, width, height, st, at):
            rv = renpy.Render(width, height)
            w, h = 2048.0, 1152.0

            for p in self.particles:
                sz = p["size"]
                sway_x = math.sin(st * 0.75 + p["phase"]) * 18.0
                sway_y = math.cos(st * 0.62 + p["phase"] * 1.3) * 12.0
                px = (p["x0"] + p["vx"] * st + sway_x) % (w + sz) - sz * 0.5
                py = (p["y0"] + p["vy"] * st + sway_y) % (h + sz) - sz * 0.5

                pulse = 0.55 + 0.45 * math.sin(st * 1.35 + p["phase"])
                a = p["alpha"] * pulse

                child = Transform(
                    self.sprite,
                    xysize=(sz, sz),
                    alpha=a,
                    matrixcolor=TintMatrix(p["tint"]),
                )
                cr = renpy.render(child, sz, sz, st, at)
                rv.blit(cr, (int(px), int(py)))

            renpy.redraw(self, 0.016)
            return rv

    # ==========================================================================
    # 4. Model 着色器载体构建函数
    # ==========================================================================

    def mm_sea_displayable():
        m = Model(size=(2048, 1152))
        m.texture("images/main_menu/main_menu_bg_sea.png")
        m.shader("mm.sunset_sea")
        return m

    def mm_chars_displayable():
        m = Model(size=(2048, 1152))
        m.texture("images/main_menu/main_menu_chars.png")
        m.texture("images/main_menu/main_menu_motion_mask.png")
        m.shader("mm.hair_cloth_wind")
        return m

    def mm_flare_displayable():
        m = Model(size=(1920, 1080))
        m.texture(Solid("#00000000", xysize=(1920, 1080)))
        m.shader("mm.sunset_flare")
        m.property("u_mouse", (0.0, 0.0))
        return m

    def mm_film_burn_displayable():
        m = Model(size=(1920, 1080))
        m.texture(Solid("#00000000", xysize=(1920, 1080)))
        m.shader("mm.film_burn_orange")
        m.property("u_burn", 0.0)
        return m


# ==============================================================================
# 5. ATL Transform 定义
# ==============================================================================

transform mm_parallax_bg(blurred=False):
    xalign 0.5
    yalign 0.5
    subpixel True
    function _mm_sway_bg
    blur (16.0 if blurred else 1.1)

transform mm_parallax_chars(blurred=False):
    xalign 0.5
    yalign 0.58
    subpixel True
    function _mm_sway_chars
    blur (10.0 if blurred else 0.0)

transform mm_parallax_fg:
    xalign 0.5
    yalign 0.5
    subpixel True
    function _mm_sway_fg

transform mm_flare_layer:
    blend "add"
    subpixel True
    function _mm_flare_mouse

transform mm_key_hover_fx:
    on idle:
        easeout_cubic 0.20 xoffset 0
    on hover:
        easeout_cubic 0.16 xoffset 10
    on selected_idle:
        easeout_cubic 0.18 xoffset 10
    on selected_hover:
        easeout_cubic 0.16 xoffset 12

transform mm_item_fade_in(delay=0.0):
    alpha 0.0
    xoffset -18
    pause delay
    easeout_cubic 0.55 alpha 1.0 xoffset 0

# 开始游戏：单反快门暗闪 + 橙色过曝 + 35mm 胶卷翻动转场编排（总长 1.42s）
transform mm_shutter_blink:
    alpha 0.0
    pause 0.02
    linear 0.025 alpha 0.90
    pause 0.025
    linear 0.04 alpha 0.0

transform mm_orange_wash:
    blend "add"
    alpha 0.0
    pause 0.07
    easeout_cubic 0.20 alpha 0.58
    pause 0.10
    easeout_cubic 0.26 alpha 0.0

transform mm_film_burn_fx:
    blend "add"
    alpha 1.0
    function _mm_film_burn_updater

transform mm_film_gate_zoom:
    xalign 0.5
    yalign 0.5
    subpixel True
    alpha 0.0
    zoom 1.04
    pause 0.34
    parallel:
        linear 0.07 alpha 1.0
        easeout_cubic 0.85 zoom 0.94
    parallel:
        block:
            linear 0.045 xoffset 2
            linear 0.045 xoffset -2
            linear 0.045 xoffset 1
            linear 0.045 xoffset -1
            repeat 5
        linear 0.05 xoffset 0

transform mm_film_strip_scroll:
    ytile 2
    xalign 0.5
    yalign 0.0
    subpixel True
    yoffset 0
    pause 0.34
    easein_quad 0.28 yoffset -1080
    linear 0.24 yoffset -2160
    yoffset 0
    easeout_cubic 0.38 yoffset -1280

transform mm_film_damage_over:
    blend "add"
    alpha 0.0
    pause 0.36
    linear 0.08 alpha 0.55
    pause 0.56
    linear 0.22 alpha 0.0

transform mm_start_blackout:
    alpha 0.0
    pause 0.98
    easein_cubic 0.30 alpha 1.0


# ==============================================================================
# 6. 主菜单活体背景舞台 & 开始游戏胶片转场 Screen
# ==============================================================================

screen main_menu_live_stage(blurred=False, freeze=False):

    $ mm_parallax_set_paused(blurred or freeze)

    ## 1. 远景落日海面层（2048x1152，波光闪烁 + 微浪 + 轻微景深虚化）
    add mm_sea_displayable() at mm_parallax_bg(blurred=blurred)

    ## 2. 中景高松灯与千早爱音前景层（发丝飘动 + 衣带抽动 + 反向视差 + 底边锁死）
    add mm_chars_displayable() at mm_parallax_chars(blurred=blurred)

    ## 3. 全屏程序化落日暖金溢光 & 克制海风微尘
    if not blurred:
        add mm_flare_displayable() at mm_flare_layer

        ## 4. 近景海风金色微尘（12 颗克制微粒）
        add MainMenuLightDust(12) at mm_parallax_fg

    ## 5. 左下 & 右下极柔和中性暗角保护层（衬托纯净文字排版）
    add "images/main_menu/main_menu_scrim.png"


screen mm_start_film_transition():

    modal True

    key "game_menu" action NullAction()
    key "mouseup_3" action NullAction()
    key "K_SPACE" action NullAction()
    key "K_RETURN" action NullAction()

    ## 0.02s - 0.09s：单反反光板快门暗闪
    add Solid("#080605") at mm_shutter_blink

    ## 0.07s - 0.62s：35mm 橙色过曝洗色 + GLSL 有机漏光烧片
    add Solid("#FF6A18") at mm_orange_wash
    add mm_film_burn_displayable() at mm_film_burn_fx

    ## 0.34s - 1.28s：35mm 齿孔胶卷纵翻滚 + 划痕尘点（叠加在固定的 1920x1080 视窗框内居中缩放）
    fixed:
        xysize (1920, 1080)
        xalign 0.5
        yalign 0.5
        at mm_film_gate_zoom
        add "images/main_menu/main_menu_film_strip.png" at mm_film_strip_scroll

    add Movie(play="video/editorial/ob_film_damage.webm", size=(1920, 1080), loop=True) at mm_film_damage_over

    ## 0.98s - 1.42s：平滑压入纯黑，无缝转交正篇 ch01_awakening
    add Solid("#000000") at mm_start_blackout

    timer 1.42 action Start()
