## verdict_flare.rpy — 第六章「七天宣判」NVL 黑场上的镜头炫光叠层
## 冷青色调：从画面右边缘游移进来的光源 + 向外扩散的呼吸光圈 + 缓慢旋转的星芒
## + 横向拉丝炫光 + 偶尔从边缘扫过的柔光带，让纯黑文字画面不再死板。
## 用法：
##   show ed_ob_verdict_flare at ed_ob_verdict_flare_fx
##   hide ed_ob_verdict_flare with Dissolve(1.0)   （或随 scene 一起替换掉）

init -4 python:
    renpy.register_shader("ob.verdict_flare",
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
            vec2 uv = v_tex_coord;
            float t = u_time;
            float asp = u_model_size.x / max(u_model_size.y, 1.0);

            // 1) 光源贴着画面右边缘缓慢游移（光从屏幕边缘打进来）
            float sy = 0.30 + 0.055 * sin(t * 0.31) + 0.022 * sin(t * 0.83 + 1.7);
            float sx = 0.985 + 0.035 * sin(t * 0.19 + 0.4);
            vec2 src = vec2(sx, sy);

            // 到光源的宽高比修正距离与角度
            vec2 d = vec2((uv.x - src.x) * asp, uv.y - src.y);
            float r = length(d);
            float ang = atan(d.y, d.x);

            // 2) 核心高光与宽幅柔光
            float core = exp(-r * r * 260.0) * 0.85;
            float glow = exp(-r * 7.5) * 0.26;

            // 3) 跃动的扩散光圈：三圈相位错开，自光源向外扩、边扩边淡
            float rings = 0.0;
            for (int i = 0; i < 3; i++) {
                float ph = fract(t * 0.23 + float(i) * 0.3333);
                float rad = 0.04 + ph * 0.62;
                float w = 0.006 + ph * 0.006;
                float ring = exp(-pow((r - rad) / w, 2.0));
                rings += ring * (1.0 - ph) * (1.0 - ph) * 0.30;
            }
            // 固定的一圈呼吸光晕（镜头里的光圈环）
            float halo_r = 0.135 + 0.018 * sin(t * 1.15);
            float halo = exp(-pow((r - halo_r) / 0.030, 2.0)) * (0.16 + 0.05 * sin(t * 1.15 + 0.8));

            // 4) 镜头星芒：缓慢旋转的细长射线
            float rays = 0.0;
            rays += pow(max(0.0, cos(ang * 5.0 + t * 0.17)), 26.0);
            rays += pow(max(0.0, cos(ang * 8.0 - t * 0.11 + 1.2)), 40.0);
            rays += pow(max(0.0, cos(ang * 13.0 + t * 0.07 + 2.4)), 64.0);
            rays *= exp(-r * 4.4) * (0.30 + 0.08 * sin(t * 1.7));

            // 5) 横向拉丝（变形宽银幕镜头式的水平炫光）
            float streak = exp(-abs(d.y) * 150.0) * exp(-abs(d.x) * 5.2);
            streak *= 0.38 + 0.10 * sin(t * 1.35 + 0.6);

            // 6) 偶尔从画面边缘横扫过去的柔光带（约 8.7 秒一次）
            float ph = fract(t * 0.115);
            float band_x = ph * 2.6 - 0.8;
            float band = exp(-pow((uv.x * 0.92 + uv.y * 0.38 - band_x) / 0.085, 2.0));
            float sweep = band * 0.10 * sin(3.14159265 * ph);

            // 冷青 → 暖白的镜头炫光配色
            vec3 c_core   = vec3(1.00, 0.96, 0.88);
            vec3 c_ring   = vec3(0.55, 0.86, 1.00);
            vec3 c_ray    = vec3(0.72, 0.90, 1.00);
            vec3 c_streak = vec3(0.62, 0.86, 1.00);
            vec3 c_sweep  = vec3(0.70, 0.88, 1.00);

            vec3 col = c_core * (core + glow)
                     + c_ring * (rings + halo)
                     + c_ray * rays
                     + c_streak * streak
                     + c_sweep * sweep;

            // 四边轻微收边，避免最外框出现硬边
            float edge = smoothstep(0.0, 0.015, uv.x) * smoothstep(1.0, 0.985, uv.x)
                       * smoothstep(0.0, 0.015, uv.y) * smoothstep(1.0, 0.985, uv.y);

            gl_FragColor = vec4(clamp(col * edge, 0.0, 1.5), 0.0);
        """
    )

    def ob_verdict_flare_model():
        m = Model(size=(1920, 1080))
        m.texture(Solid("#00000000", xysize=(1920, 1080)))
        m.shader("ob.verdict_flare")
        return m

    def _ob_verdict_flare_tick(trans, st, at):
        # 让 u_time 动画每帧更新（约 60fps）
        return 0.016

image ed_ob_verdict_flare = ob_verdict_flare_model()

transform ed_ob_verdict_flare_fx:
    blend "add"
    subpixel True
    alpha 0.0
    linear 1.4 alpha 1.0
    function _ob_verdict_flare_tick
