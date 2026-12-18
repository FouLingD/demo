## defocus.rpy — 自定义散焦模糊（替代内置 blur，用于“刚睁眼 / 视线重新聚焦”等镜头）
##
## 内置 blur 在画面被旋转/放大时，低模糊阶段会把背景的半色调网点采成摩尔纹和锯齿。
## 这里先用 mip 层级预滤波把背景的半色调网点平均掉（避免稀疏采样把网点采成颗粒），
## 再用黄金角螺旋高斯采样：每个像素在约 2.4σ 的圆盘内取 32 个样本，权重
## exp(-r² / 2σ²)，在未旋转的纹理上做散焦，再交给 rotate/zoom，避免网点被二次重采样。
##
## 用法：
##   camera at defocus_focus_in(14.0, 2.0)      # 从散焦 14 在 2 秒内回到清晰
##   camera: mesh True; shader "ob.defocus"; u_defocus 8.0

init -5 python:
    renpy.register_shader(
        "ob.defocus",
        variables="""
            uniform sampler2D tex0;
            uniform vec2 u_model_size;
            uniform float u_defocus;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="""
            v_tex_coord = a_tex_coord;
        """,
        fragment_300="""
            vec2 uv = v_tex_coord;
            float sig = u_defocus;
            if (sig < 0.05) {
                gl_FragColor = textureLod(tex0, uv, 0.0);
            } else {
                const float GOLDEN = 2.399963229728653;
                const int TAPS = 32;
                vec2 px = 1.0 / u_model_size;
                // 预滤波层级：散焦越大，取越低分辨率的 mip（网点先被平均掉）
                float lod = clamp(log2(max(sig, 1.0) * 0.6), 0.0, 5.0);
                vec4 acc = vec4(0.0);
                float wsum = 0.0;
                for (int i = 0; i < TAPS; i++) {
                    float fi = float(i);
                    float rr = sqrt((fi + 0.5) / float(TAPS));
                    float th = fi * GOLDEN;
                    float rad = rr * 2.4 * sig;
                    vec2 offs = vec2(cos(th), sin(th)) * rad * px;
                    vec4 s = textureLod(tex0, clamp(uv + offs, 0.0, 1.0), lod);
                    float w = exp(-(rad * rad) / (2.0 * sig * sig));
                    acc += s * w;
                    wsum += w;
                }
                gl_FragColor = acc / wsum;
            }
        """
    )

transform defocus_focus_in(radius=14.0, d=2.0):
    mesh True
    gl_mipmap True
    gl_texture_scaling "linear_mipmap_linear"
    shader "ob.defocus"
    u_defocus radius
    warp ease_out_cubic d u_defocus 0.0
