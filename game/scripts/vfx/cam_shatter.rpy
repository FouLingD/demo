## cam_shatter.rpy —— 全屏玻璃碎裂 + 碎片拖尾 + 碎片立体翻转
## 用法（任意剧情文件里一行就够）：
##     call shatter_screen
## 想连 UI 一起碎：call shatter_screen(0.85, True)
## 想自己控制节奏：show layer master at cam_shatter(0.85)
##
## cam_shatter(时长, 横向块数, 纵向块数, 拖尾亮度衰减, 飞散速度, 中心静止半径, 平面自转, 立体翻转, 摄影机距离, 前后推拉)
##     dur=1.40  gx=4  gy=3  trail_gain=0.25  speed=0.15  dead=0.42  spin=0.0  tilt=1.20  cam=2.20  lift=0.0
##
## tilt = 每块碎片绕画面内 X / Y 轴翻转的最大角度（弧度），按“离中心多远”缩放：中心几乎不翻，越靠外越翻。这是真透视：碎片是一块绕轴转动的平面，
##        片元着色器里做的是单应性（homography）反变换，所以会真的出现"近边大、远边小"的梯形。
## cam  = 摄影机距离，单位是"画面高度"。越小透视越夸张（1.2 很猛，3.0 接近正交）。
## lift = 碎片沿视线方向前后移动的幅度：正负都随机，飞向观众的块会变大，飞远的会变小。
## 位移只跟"离画面中心的距离"有关 -> 中心几乎不动，越靠外越快，相邻块永远互相远离，不会互撞。
##
## 空隙填充（拖尾）：空隙像素沿运动反方向往回走，找到碎片的后缘，取那里像素的颜色拉成一根线。
## 8 步粗扫 + 3 次二分；搜索范围要覆盖整块碎片（碎片被透视压缩后，空隙可能比位移更深）。

init python:

    renpy.register_shader("cam.shatter",
        variables="""
            uniform sampler2D tex0;
            uniform vec2 u_model_size;
            uniform float u_prog;
            uniform float u_gx;
            uniform float u_gy;
            uniform float u_trail_gain;
            uniform float u_speed;
            uniform float u_dead;
            uniform float u_spin;
            uniform float u_tilt;
            uniform float u_cam;
            uniform float u_lift;
            uniform float u_tilt_floor;
            uniform float u_mot_floor;
            uniform float u_move_span;
            attribute vec2 a_tex_coord;
            varying vec2 v_tex_coord;
        """,
        fragment_functions="""
            float l_h1(vec2 c) {
                return fract(sin(dot(c, vec2(12.9898, 78.233))) * 43758.5453);
            }

            vec2 l_seed(vec2 cell, vec2 sp) {
                float jx = l_h1(cell + 1.7) - 0.5;
                float jy = l_h1(cell + 9.3) - 0.5;
                return (cell + vec2(0.5) + vec2(jx, jy) * 0.55) * sp;
            }

            vec2 l_nearest(vec2 p, vec2 sp, vec2 gmax) {
                vec2 base = floor(p / sp);
                vec2 best = base;
                float bd = 1e9;
                for (int j = -1; j <= 1; j++) {
                    for (int i = -1; i <= 1; i++) {
                        vec2 c = base + vec2(float(i), float(j));
                        if (c.x < 0.0 || c.y < 0.0 || c.x > gmax.x - 1.0 || c.y > gmax.y - 1.0) {
                            continue;
                        }
                        float d = length(p - l_seed(c, sp));
                        if (d < bd) { bd = d; best = c; }
                    }
                }
                return best;
            }

            // 2x2 线性方程组（列主序 mat2）
            vec2 l_solve(mat2 m, vec2 b) {
                float d = m[0][0] * m[1][1] - m[1][0] * m[0][1];
                if (abs(d) < 1e-6) { d = (d < 0.0) ? -1e-6 : 1e-6; }
                return vec2(m[1][1] * b.x - m[0][1] * b.y,
                            m[0][0] * b.y - m[1][0] * b.x) / d;
            }

            // 每块碎片：中心、径向位移、以及 3D 旋转 + 透视投影矩阵的两个行向量
            //   r1 = (m00, m01, m10, m11)  平面坐标 -> 旋转后的 x / y
            //   r2 = (m20, m21, Deff, _)   平面坐标 -> 旋转后的 z，Deff = 摄影机到该碎片的距离
            void l_shard(vec2 c, vec2 sp, float aspect, float prog,
                         out vec2 ctr, out vec2 off, out vec4 r1, out vec4 r2) {
                ctr = l_seed(c, sp);

                vec2 d = ctr - vec2(aspect * 0.5, 0.5);
                float r = length(d);
                vec2 dir = d / max(r, 0.0001);
                // 径向权重：0 = dead 以内，1 = 画面最外圈
                float l_rmax = length(vec2(aspect * 0.5, 0.5));
                float l_tg = clamp((r - u_dead) / max(l_rmax - u_dead, 0.01), 0.0, 1.0);

                // 位移在总时长的前 u_move_span 段内走完（匀减速，末速为 0），
                // 之后翻转还会继续匀速转一段时间
                float l_pm = clamp(prog / max(u_move_span, 0.01), 0.0, 1.0);
                float l_ease = 1.0 - pow(1.0 - l_pm, 1.6);

                // 末位移 u_speed 是"外圈最远的块"的行程；内圈保留 u_mot_floor 倍，不再和外围天差地别
                float speed = u_speed * (u_mot_floor + (1.0 - u_mot_floor) * sqrt(l_tg));
                off = dir * (speed * l_ease);

                // 翻转幅度用同一个径向权重：中心也翻，只是幅度小
                l_tg = u_tilt_floor + (1.0 - u_tilt_floor) * sqrt(l_tg);

                // 绕 Y 轴翻 lb、绕 X 轴翻 la、再在平面内转 lz
                // 翻转保持匀速（用 prog，不用 l_ease），只有位移是匀减速
                float la = u_tilt * l_tg * (l_h1(c + 3.1) - 0.5) * 2.0 * prog;
                float lb = u_tilt * l_tg * (l_h1(c + 5.7) - 0.5) * 2.0 * prog;
                float lz = u_spin * (l_h1(c + 8.2) - 0.5) * prog;
                float ca = cos(la), sa = sin(la);
                float cb = cos(lb), sb = sin(lb);
                float cz = cos(lz), sz = sin(lz);

                r1 = vec4(cz * cb - sz * sa * sb, -sz * ca,
                          sz * cb + cz * sa * sb,  cz * ca);
                float lift = u_lift * (l_h1(c + 11.3) - 0.5) * 2.0 * prog;
                r2 = vec4(-ca * sb, sa, max(0.35, u_cam - lift), 0.0);
            }

            // 在【指定进度 t】上，点 p 是否落在该碎片的形状里；命中时输出对应的原图坐标
            // （碎片形状 = 绕轴翻转 + 径向位移 + 透视，和主循环完全同一套）
            bool l_cover_t(vec2 p, vec2 c, vec2 sp, float aspect, vec2 gmax, float t, out vec2 x_out) {
                vec2 cc, oo;
                vec4 r1, r2;
                l_shard(c, sp, aspect, t, cc, oo, r1, r2);

                vec2 d = p - cc - oo;
                float deff = r2.z;
                float w = deff - (r2.x * d.x + r2.y * d.y);
                if (w <= 0.02) { return false; }

                float icam = 1.0 / u_cam;
                mat2 m = mat2(r1.x + d.x * r2.x * icam,
                              r1.z + d.y * r2.x * icam,
                              r1.y + d.x * r2.y * icam,
                              r1.w + d.y * r2.y * icam);
                vec2 u = l_solve(m, d * (deff * icam));
                vec2 x = cc + u;
                if (x.x < 0.0 || x.y < 0.0 || x.x > aspect || x.y > 1.0) { return false; }

                x_out = x;
                return (l_nearest(x, sp, gmax) == c);
            }
        """,
        fragment_300="""
            float l_aspect = u_model_size.x / max(u_model_size.y, 1.0);
            vec2 l_sp = vec2(l_aspect / max(u_gx, 1.0), 1.0 / max(u_gy, 1.0));
            vec2 l_gmax = vec2(u_gx, u_gy);

            vec2 l_uv = v_tex_coord;
            vec2 l_p = l_uv * vec2(l_aspect, 1.0);

            vec4 l_col = texture2D(tex0, l_uv);
            bool l_found = false;

            vec2 l_cell = l_nearest(l_p, l_sp, l_gmax);

            for (int j = -1; j <= 1; j++) {
                for (int i = -1; i <= 1; i++) {
                    vec2 l_c = l_cell + vec2(float(i), float(j));
                    if (l_c.x < 0.0 || l_c.y < 0.0 || l_c.x > l_gmax.x - 1.0 || l_c.y > l_gmax.y - 1.0) {
                        continue;
                    }

                    vec2 l_cc, l_oo;
                    vec4 l_r1, l_r2;
                    l_shard(l_c, l_sp, l_aspect, u_prog, l_cc, l_oo, l_r1, l_r2);

                    // 片元相对该碎片中心的屏幕坐标
                    vec2 l_d = l_p - l_cc - l_oo;

                    // 透视反解：X = cam*(r1.xy·u)/W, Y = cam*(r1.zw·u)/W, W = Deff - (r2.xy·u)
                    float l_deff = l_r2.z;
                    float l_w = l_deff - (l_r2.x * l_d.x + l_r2.y * l_d.y);
                    if (l_w <= 0.02) { continue; }

                    float l_icam = 1.0 / u_cam;
                    mat2 l_m = mat2(l_r1.x + l_d.x * l_r2.x * l_icam,
                                    l_r1.z + l_d.y * l_r2.x * l_icam,
                                    l_r1.y + l_d.x * l_r2.y * l_icam,
                                    l_r1.w + l_d.y * l_r2.y * l_icam);
                    vec2 l_u = l_solve(l_m, l_d * (l_deff * l_icam));
                    vec2 l_x = l_cc + l_u;

                    if (l_nearest(l_x, l_sp, l_gmax) == l_c) {
                        l_col = texture2D(tex0, l_x / vec2(l_aspect, 1.0));
                        l_found = true;
                        break;
                    }
                }
                if (l_found) {
                    break;
                }
            }

            if (!l_found) {
                // 空隙 = 这块碎片“扫过”这里留下的印子。
                // 二分找出它把 p 让出来的那一刻 t*（形状含翻转+位移+透视），
                // 再取那一刻压在 p 上的那个边缘像素的颜色 —— 就是累积结果里该有的颜色。
                // t* 只跟 p 有关，所以一旦让出来，颜色就固定不变。
                float l_tlo = 0.0;
                float l_thi = 1.0;
                vec2 l_xs;
                vec2 l_dmy;
                for (int k = 0; k < 6; k++) {
                    float l_tm = (l_tlo + l_thi) * 0.5;
                    if (l_cover_t(l_p, l_cell, l_sp, l_aspect, l_gmax, l_tm, l_dmy)) {
                        l_tlo = l_tm;
                    } else {
                        l_thi = l_tm;
                    }
                }
                // 取“最后仍被盖住”的那一刻：这一点一定在碎片内部，不会踩在边界上而失手
                if (!l_cover_t(l_p, l_cell, l_sp, l_aspect, l_gmax, l_tlo, l_xs)) {
                    l_xs = l_p;
                }
                // 采样点往碎片内部挪一点点，避开“正好落在两块分界线”上的病态判定
                vec2 l_cc2, l_oo2;
                vec4 l_q1, l_q2;
                l_shard(l_cell, l_sp, l_aspect, l_tlo, l_cc2, l_oo2, l_q1, l_q2);
                l_xs = mix(l_xs, l_cc2 + l_oo2, 0.03);
                float l_dep = length(l_p - l_xs);
                float l_rh = clamp(l_dep / max(0.62 * min(l_sp.x, l_sp.y), 0.01), 0.0, 1.0);
                float l_fade = mix(1.0, 1.0 - u_trail_gain, l_rh);
                vec4 l_t = texture2D(tex0, clamp(l_xs / vec2(l_aspect, 1.0), vec2(0.0), vec2(1.0)));
                l_col = vec4(l_t.rgb * l_fade, l_t.a);
            }

            gl_FragColor = l_col;
        """
    )

    class CamShatterDrive(object):
        def __init__(self, dur):
            self.dur = float(dur)

        def __call__(self, trans, st, at):
            p = min(1.0, float(st) / self.dur)
            trans.u_prog = p
            if p >= 1.0:
                return None
            return 0.0


transform cam_shatter(dur=1.40, gx=4.0, gy=3.0, trail_gain=0.25, speed=0.15, dead=0.42, spin=0.0, tilt=1.15, cam=2.20, lift=0.0, tilt_floor=0.40, mot_floor=0.15, move_span=0.65):
    mesh True
    shader "cam.shatter"
    u_gx gx
    u_gy gy
    u_trail_gain trail_gain
    u_speed speed
    u_dead dead
    u_spin spin
    u_tilt tilt
    u_cam cam
    u_lift lift
    u_tilt_floor tilt_floor
    u_mot_floor mot_floor
    u_move_span move_span
    u_prog 0.0
    function CamShatterDrive(dur)


## 播放一次碎裂动画，播完保持碎屏状态（想恢复见 shatter_restore）
label shatter_screen(dur=1.40, ui=False):
    show layer master at cam_shatter(dur)
    if ui:
        show layer screens at cam_shatter(dur)
    $ renpy.pause(dur, hard=True)
    return


## 把屏幕恢复原状（切场景前后调用都行）
label shatter_restore:
    show layer master
    show layer screens
    return
