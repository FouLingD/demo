## 鼠标视差（parallax / mouselook）
##
## 所有层共用一份"鼠标归一化位置"，各自乘自己的幅度：
##   背景   : 放大 BG_ZOOM 倍后反向平移，上限 = 放大出来的余量，永远不会露边
##   立绘   : 小幅反向平移（比背景小，避免人物像浮在地上）
##   UI 第一层（姓名栏 / 头像栏）: 跟着鼠标走（鼠标在左就往左）
##   UI 第三层（背后的装饰方块）  : 与第一层反向，幅度更小
##   UI 第二层（文本框）          : 不动，保证文字稳定、可读
##
## 调参：
##   BG_ZOOM / BG_SHIFT   背景放大倍数与用掉的余量比例
##   CHAR_SWAY_X/Y        立绘最大位移（像素）
##   UI_SWAY_X/Y          第一层左右/上下最大位移（像素）；上下幅度更小
##   UI_FRONT_SIGN        第一层方向：-1 跟着鼠标走，+1 反过来
##   UI_BACK_RATIO        第三层幅度 = 第一层 × 该比例，方向恒定相反
##   UI_CURVE             对话框的映射曲线指数：越大 = 中心越"陡"（稍微一动就错开）、
##                        两侧越"平"（贴边时位移封顶且稳定）。1.0 = 线性
##   UI_CURVE_EDGE        曲线里保留多少线性成分：0 = 贴边完全不动；
##                        越大贴边越"还跟得上"，代价是中心陡度被稀释
##   *_STIFF / *_DAMP     每层独立的弹簧：刚度越大越跟手，阻尼比 <1 会有回弹。
##                        三层分开调，才有"背景慢、立绘中、UI 几乎跟手"的层次感

define BG_ZOOM = 1.06
define BG_SHIFT = 0.85

define CHAR_SWAY_X = 16.0
define CHAR_SWAY_Y = 9.0

define UI_SWAY_X = 21.0
define UI_SWAY_Y = 8.0
define UI_FRONT_SIGN = -1.0
define UI_BACK_RATIO = 0.66
define UI_CURVE = 7.0
define UI_CURVE_EDGE = 0.35

## 背景：最重，慢慢荡过去
define BG_STIFF = 45.0
define BG_DAMP = 0.70

## 立绘：比背景跟手，但还留一点滞后
define CHAR_STIFF = 85.0
define CHAR_DAMP = 0.78

## 对话框：几乎实时跟手，只留一丝缓冲
define UI_STIFF = 450.0
define UI_DAMP = 0.92

## 唱歌段歌词与其聚光：跟着鼠标走一点点（比 UI 柔和，不干扰阅读）
define LYRIC_SWAY_X = 14.0
define LYRIC_SWAY_Y = 7.0
define LYRIC_STIFF = 200.0
define LYRIC_DAMP = 0.86

## 编辑排版场景（全屏书籍排版）：背景沿用背景层缓惯性；文字不做视差

## 兜底默认值（没单独指定的层用这个）
define MOUSE_STIFF = 60.0
define MOUSE_DAMP_RATIO = 0.72

default persistent.mouse_sway = True

init python:
    import math
    import time

    ## 调试用：设成 (nx, ny)（各 -1..1）可以强制鼠标位置，方便截图比对。
    _SWAY_OVERRIDE = None
    _SWAY_PAUSED = [False]

    def _mouse_norm():
        """返回鼠标相对屏幕中心的归一化位置，-1 最左/最上，+1 最右/最下。"""
        if _SWAY_OVERRIDE is not None:
            nx, ny = _SWAY_OVERRIDE
            return max(-1.0, min(1.0, nx)), max(-1.0, min(1.0, ny))

        mx, my = renpy.get_mouse_pos()
        w = float(config.screen_width)
        h = float(config.screen_height)
        nx = max(-1.0, min(1.0, (mx / w - 0.5) * 2.0))
        ny = max(-1.0, min(1.0, (my / h - 0.5) * 2.0))
        return nx, ny

    class MouseSway(object):
        """按鼠标位置给 transform 打 xoffset / yoffset，带指数平滑。"""

        def __init__(self, amp_x, amp_y, base_y=0, curve=1.0, edge=0.0,
                     stiff=None, damp=None):
            self.amp_x = amp_x
            self.amp_y = amp_y
            self.base_y = base_y   # 立绘要把原本的 yoffset 叠回来
            self.curve = curve
            self.edge = edge
            self.stiff = MOUSE_STIFF if stiff is None else stiff
            self.damp = MOUSE_DAMP_RATIO if damp is None else damp
            self.x = 0.0
            self.y = 0.0
            self.vx = 0.0
            self.vy = 0.0
            self.t = None

        def _curve(self, t):
            """0..1 的映射：中心陡、两侧缓，但两侧保留 edge 比例的线性成分，
            所以贴到屏幕最边缘时仍然有肉眼可见的微动，而不是彻底停住。"""
            shaped = 1.0 - (1.0 - t) ** self.curve
            return (1.0 - self.edge) * shaped + self.edge * t

        def __call__(self, trans, st, at):
            if _SWAY_PAUSED[0]:
                ## 保留当前偏移并继续低频回调；菜单期间不追随鼠标，关闭后可立即恢复。
                self.t = time.time()
                trans.xoffset = int(round(self.x))
                trans.yoffset = self.base_y + int(round(self.y))
                return 0.05

            if not persistent.mouse_sway:
                self.x = self.y = 0.0
                trans.xoffset = 0
                trans.yoffset = self.base_y
                return 0.1

            nx, ny = _mouse_norm()

            ## 映射曲线：中心陡、两侧缓。g(t) = (1-e)*(1-(1-t)^n) + e*t
            ## t=0 处斜率 ≈ (1-e)*n，稍微离开中心位移就迅速长出来，很难"精确停在正着错开"；
            ## t=1 处斜率 = e，所以贴边时只剩 e 倍的线性速度——还有微动，但很缓。
            if self.curve != 1.0:
                nx = math.copysign(self._curve(abs(nx)), nx) if nx else 0.0
                ny = math.copysign(self._curve(abs(ny)), ny) if ny else 0.0

            tx = -nx * self.amp_x
            ty = -ny * self.amp_y

            now = time.time()
            dt = 0.016 if self.t is None else max(0.001, min(0.1, now - self.t))
            self.t = now

            ## 二阶弹簧-阻尼：不是"直接插值到目标"，而是带质量地追过去。
            ##   x'' = (target - x) * k - x' * c,  c = 2 * zeta * sqrt(k)
            ## zeta < 1 时冲过目标一点点再回来，正好是"惯性"的观感。
            kk = self.stiff
            cc = 2.0 * self.damp * math.sqrt(kk)

            ## 掉帧时按固定小步长积分，保证不同帧率下手感一致、且不会发散
            steps = int(dt / 0.016 + 0.999)
            steps = max(1, min(6, steps))
            h = dt / steps

            for _ in range(steps):
                ax = (tx - self.x) * kk - self.vx * cc
                self.vx += ax * h
                self.x += self.vx * h

                ay = (ty - self.y) * kk - self.vy * cc
                self.vy += ay * h
                self.y += self.vy * h

            ## 贴到目标附近就吸附，免得亚像素永远在抖
            if abs(tx - self.x) < 0.4 and abs(self.vx) < 2.0:
                self.x = tx
                self.vx = 0.0
            if abs(ty - self.y) < 0.4 and abs(self.vy) < 2.0:
                self.y = ty
                self.vy = 0.0

            trans.xoffset = int(round(self.x))
            trans.yoffset = self.base_y + int(round(self.y))

            ## 停稳后降频省电，一动立刻回到每帧
            if abs(tx - self.x) + abs(ty - self.y) > 0.4 or abs(self.vx) + abs(self.vy) > 2.0:
                return 0.0
            return 0.05

    class BgSway(MouseSway):
        """背景专用：放大 BG_ZOOM 倍，位移上限就是放大出来的那圈余量。"""

        def __call__(self, trans, st, at):
            trans.xalign = 0.5
            trans.yalign = 0.5
            trans.zoom = BG_ZOOM

            w = config.screen_width
            h = config.screen_height
            self.amp_x = (BG_ZOOM - 1.0) * w * 0.5 * BG_SHIFT
            self.amp_y = (BG_ZOOM - 1.0) * h * 0.5 * BG_SHIFT
            rv = MouseSway.__call__(self, trans, st, at)

            ## 弹簧会过冲，过冲会吃进放大出来的余量之外 -> 露边。这里把背景钉在余量内。
            if abs(self.x) > abs(self.amp_x):
                self.x = math.copysign(abs(self.amp_x), self.x)
                self.vx = 0.0
            if abs(self.y) > abs(self.amp_y):
                self.y = math.copysign(abs(self.amp_y), self.y)
                self.vy = 0.0
            trans.xoffset = int(round(self.x))
            trans.yoffset = int(round(self.y))
            return rv

    _bg_sway = BgSway(0.0, 0.0, stiff=BG_STIFF, damp=BG_DAMP)
    _char_sway = MouseSway(CHAR_SWAY_X, CHAR_SWAY_Y, base_y=STANDEE_Y,
                           stiff=CHAR_STIFF, damp=CHAR_DAMP)
    ## tx = -nx * amp，所以 amp 取负 = 跟着鼠标走；第三层用相反符号，保证反向。
    _ui_front = MouseSway(UI_SWAY_X * UI_FRONT_SIGN, UI_SWAY_Y * UI_FRONT_SIGN,
                          curve=UI_CURVE, edge=UI_CURVE_EDGE,
                          stiff=UI_STIFF, damp=UI_DAMP)
    _ui_back = MouseSway(-UI_SWAY_X * UI_FRONT_SIGN * UI_BACK_RATIO,
                         -UI_SWAY_Y * UI_FRONT_SIGN * UI_BACK_RATIO,
                         curve=UI_CURVE, edge=UI_CURVE_EDGE,
                         stiff=UI_STIFF, damp=UI_DAMP)
    ## 编辑排版场景：只有背景跟随鼠标，文字保持不动
    _ed_bg_sway = BgSway(0.0, 0.0, stiff=BG_STIFF, damp=BG_DAMP)
    ## 唱歌段歌词/聚光：同一个弹簧偏移同时驱动文字和光斑，保证两者始终对齐
    _lyric_sway = MouseSway(-LYRIC_SWAY_X, -LYRIC_SWAY_Y,
                            stiff=LYRIC_STIFF, damp=LYRIC_DAMP)

    def mouse_sway_pause():
        """菜单显示期间冻结背景、立绘与对话 UI 的鼠标视差。"""

        if _SWAY_PAUSED[0]:
            return

        _SWAY_PAUSED[0] = True
        now = time.time()

        for sway in (_bg_sway, _char_sway, _ui_front, _ui_back, _ed_bg_sway, _lyric_sway):
            sway.vx = 0.0
            sway.vy = 0.0
            sway.t = now

    def mouse_sway_resume():
        """菜单关闭后恢复鼠标视差。"""

        if not _SWAY_PAUSED[0]:
            return

        _SWAY_PAUSED[0] = False
        now = time.time()

        for sway in (_bg_sway, _char_sway, _ui_front, _ui_back, _ed_bg_sway, _lyric_sway):
            sway.t = now


transform bg_parallax:
    function _bg_sway


transform ui_sway_front:
    function _ui_front


transform ui_sway_back:
    function _ui_back


transform ed_bg_sway:
    function _ed_bg_sway
