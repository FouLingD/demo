## 立绘光影：整体暖冷渐变光 + 左上轮廓边缘光 + 眼部高光泛光
init python:
    renpy.register_shader("standee.lit",
        variables="""
            uniform sampler2D tex0;
            uniform float u_time;
            uniform float u_rim;
            uniform float u_grad;
            uniform float u_glint;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        vertex_300="""
            v_tex_coord = a_tex_coord;
        """,
        fragment_functions="""
            float wdot(vec2 p, sampler2D tx) {
                if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0) return 0.0;
                vec4 q = texture2D(tx, p);
                float wn = step(0.95, min(q.r, min(q.g, q.b))) * step(0.6, q.a);
                if (wn < 0.5) return 0.0;
                vec4 q1 = texture2D(tx, p + vec2(0.018, 0.0));
                vec4 q2 = texture2D(tx, p - vec2(0.018, 0.0));
                vec4 q3 = texture2D(tx, p + vec2(0.0, 0.014));
                vec4 q4 = texture2D(tx, p - vec2(0.0, 0.014));
                float r = 0.0;
                r += step(0.93, min(q1.r, min(q1.g, q1.b))) * step(0.6, q1.a);
                r += step(0.93, min(q2.r, min(q2.g, q2.b))) * step(0.6, q2.a);
                r += step(0.93, min(q3.r, min(q3.g, q3.b))) * step(0.6, q3.a);
                r += step(0.93, min(q4.r, min(q4.g, q4.b))) * step(0.6, q4.a);
                return 1.0 - smoothstep(0.4, 0.9, r * 0.25);
            }
        """,
        fragment_300="""
            vec4 base = texture2D(tex0, v_tex_coord);
            float a = base.a;
            vec2 uv = v_tex_coord;
            vec3 rgb = base.rgb;

            // 1) 整体光影：左上暖光，右下冷影
            float g = clamp(uv.y, 0.0, 1.0);
            vec3 tint = mix(vec3(1.05, 1.02, 0.96), vec3(0.93, 0.96, 1.05), g);
            float lum = 1.0 + (0.5 - g) * 0.16 * u_grad;
            rgb = rgb * tint * lum;

            // 2) 轮廓边缘光（面向左上光源的一侧更亮）
            vec2 t = vec2(0.004, 0.003);
            float rim = 0.0;
            rim += max(0.0, a - texture2D(tex0, uv + vec2(-t.x, 0.0)).a) * 0.85;
            rim += max(0.0, a - texture2D(tex0, uv + vec2(0.0, -t.y)).a) * 0.85;
            rim += max(0.0, a - texture2D(tex0, uv + vec2( t.x, 0.0)).a) * 0.15;
            rim += max(0.0, a - texture2D(tex0, uv + vec2(0.0,  t.y)).a) * 0.10;
            rim += max(0.0, a - texture2D(tex0, uv + vec2(-t.x, -t.y)).a) * 1.00;
            rim += max(0.0, a - texture2D(tex0, uv + vec2( t.x, -t.y)).a) * 0.45;
            rim += max(0.0, a - texture2D(tex0, uv + vec2(-t.x,  t.y)).a) * 0.45;
            rim += max(0.0, a - texture2D(tex0, uv + vec2( t.x,  t.y)).a) * 0.10;
            rim = clamp(rim * 0.5, 0.0, 1.0);
            rgb += vec3(1.0, 0.86, 0.68) * rim * u_rim * a;

            // 3) 眼部高光泛光（只针对眼眶带内、被深色虹膜包围的孤立近白高光点；皮肤/眼白不触发）
            float glint = 0.0;
            if (uv.x > 0.36 && uv.x < 0.61 && uv.y > 0.115 && uv.y < 0.29) {
                float d0 = 0.0;
                float s = 0.0;
                vec2 gt = vec2(0.010, 0.008);
                d0 = wdot(uv, tex0);
                s += wdot(uv + vec2(-gt.x, 0.0), tex0) * 0.5;
                s += wdot(uv + vec2( gt.x, 0.0), tex0) * 0.5;
                s += wdot(uv + vec2(0.0, -gt.y), tex0) * 0.5;
                s += wdot(uv + vec2(0.0,  gt.y), tex0) * 0.5;
                s += wdot(uv + vec2(-gt.x, -gt.y), tex0) * 0.25;
                s += wdot(uv + vec2( gt.x, -gt.y), tex0) * 0.25;
                s += wdot(uv + vec2(-gt.x,  gt.y), tex0) * 0.25;
                s += wdot(uv + vec2( gt.x,  gt.y), tex0) * 0.25;
                glint = clamp((d0 + s) / 5.5, 0.0, 1.0);
            }
            float tw = 0.82 + 0.18 * sin(u_time * 2.6);
            rgb += vec3(1.0, 0.97, 0.90) * glint * u_glint * tw * a;

            float alpha = a;
            gl_FragColor = vec4(clamp(rgb, 0.0, 1.0), alpha);
        """,
        default_u_rim=0.55, default_u_grad=0.7, default_u_glint=0.9)
