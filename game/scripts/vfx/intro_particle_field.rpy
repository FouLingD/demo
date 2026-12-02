# 第一章序幕：一整片共享速度与颜色状态的点状粒子。
# 每次 VN 对白开始时只推进一次全局速度曲线；所有已生成粒子共用同一速度。

default intro_snow_particles = []
default intro_snow_active = False
default intro_snow_phase = "off"
default intro_snow_speed = 0.0
default intro_snow_target_speed = 0.0
default intro_snow_color_blend = 0.0
default intro_snow_last_update = 0.0
default intro_snow_flip_started = 0.0
default intro_snow_fall_clicks = 0
default intro_snow_rise_clicks = 0
default intro_snow_spawn_cursor = 0
default intro_snow_spawn_distance = 0.0
default intro_snow_spawn_spacing = 24.0

init -10 python:
    import math
    import time

    INTRO_SNOW_PARTICLE_COUNT = 28
    INTRO_SNOW_FALL_LINES = 19
    INTRO_SNOW_RISE_LINES = 25
    INTRO_SNOW_MAX_SPEED = 72.0
    INTRO_SNOW_RISE_INITIAL_SPEED = 32.0
    INTRO_SNOW_DOT_SIZE = 16
    INTRO_SNOW_MAX_DOT_SIZE = INTRO_SNOW_DOT_SIZE * 3
    INTRO_SNOW_MICRO_SPEED_MIN = 6.0
    INTRO_SNOW_MICRO_SPEED_MAX = 18.0
    INTRO_SNOW_SIZE_CURVE_POWER = 4.0
    INTRO_SNOW_FLIP_DURATION = 0.85
    INTRO_SNOW_SPEED_RESPONSE = 0.55

    def _intro_snow_now():
        return time.monotonic()

    def _intro_snow_size_from_micro_speed(flow_aligned_speed):
        # 只使用粒子自身纵向微速度在当前整体运动方向上的有符号分量。
        # 四次曲线令同向或速度较小的点集中在原尺寸至 1.5 倍附近，
        # 只有少数强烈逆向的点会接近三倍大小。
        speed_ratio = (flow_aligned_speed + INTRO_SNOW_MICRO_SPEED_MAX) / (
            2.0 * INTRO_SNOW_MICRO_SPEED_MAX
        )
        speed_ratio = min(max(speed_ratio, 0.0), 1.0)
        size_ratio = (1.0 - speed_ratio) ** INTRO_SNOW_SIZE_CURVE_POWER
        return INTRO_SNOW_DOT_SIZE + size_ratio * (
            INTRO_SNOW_MAX_DOT_SIZE - INTRO_SNOW_DOT_SIZE
        )

    def intro_snow_start():
        now = _intro_snow_now()

        store.intro_snow_active = True
        store.intro_snow_phase = "fall"
        store.intro_snow_speed = INTRO_SNOW_MAX_SPEED
        store.intro_snow_target_speed = INTRO_SNOW_MAX_SPEED
        store.intro_snow_color_blend = 0.0
        store.intro_snow_last_update = now
        store.intro_snow_flip_started = 0.0
        store.intro_snow_fall_clicks = 0
        store.intro_snow_rise_clicks = 0
        store.intro_snow_spawn_cursor = 0
        store.intro_snow_spawn_distance = 0.0
        store.intro_snow_spawn_spacing = (
            config.screen_height + INTRO_SNOW_MAX_DOT_SIZE
        ) / float(INTRO_SNOW_PARTICLE_COUNT)
        store.intro_snow_particles = []

        # 第一粒从顶部进入，其余粒子按全局移动距离依次生成。
        _intro_snow_spawn_particle("fall")

    def _intro_snow_spawn_particle(edge):
        i = store.intro_snow_spawn_cursor
        if i >= INTRO_SNOW_PARTICLE_COUNT:
            return

        width = config.screen_width
        # 黄金比例排布，保证横向分布均匀且每次播放的位置稳定。
        x = int(((i * 0.6180339887498949 + 0.137) % 1.0) * width)

        angle = renpy.random.random() * math.tau
        magnitude = INTRO_SNOW_MICRO_SPEED_MIN + renpy.random.random() * (
            INTRO_SNOW_MICRO_SPEED_MAX - INTRO_SNOW_MICRO_SPEED_MIN
        )
        vx = math.cos(angle) * magnitude
        vy = math.sin(angle) * magnitude

        if edge == "fall":
            # 尺寸只依据粒子自己的向下微速度分量，不计入全局下落速度。
            initial_vertical_speed = vy
            spawn_y = -INTRO_SNOW_MAX_DOT_SIZE / 2.0
        else:
            # 上升时改用粒子自己的向上微速度分量。
            initial_vertical_speed = -vy
            spawn_y = config.screen_height + INTRO_SNOW_MAX_DOT_SIZE / 2.0

        size = _intro_snow_size_from_micro_speed(initial_vertical_speed)

        store.intro_snow_particles.append({
            "x": x,
            "y": spawn_y,
            "vx": vx,
            "vy": vy,
            "size": size,
            "size_from": size,
            "size_to": size,
        })
        store.intro_snow_spawn_cursor += 1

    def intro_snow_tick():
        if not store.intro_snow_active:
            return

        now = _intro_snow_now()
        if now < store.intro_snow_last_update:
            # 载入旧存档后，单调时钟可能重新起算；对齐时钟，避免粒子冻结。
            store.intro_snow_last_update = now
            return

        dt = min(now - store.intro_snow_last_update, 0.10)
        if dt <= 0.0:
            return

        store.intro_snow_last_update = now
        phase = store.intro_snow_phase

        if phase == "flip":
            store.intro_snow_color_blend = min(
                max((now - store.intro_snow_flip_started) / INTRO_SNOW_FLIP_DURATION, 0.0),
                1.0
            )
            for particle in store.intro_snow_particles:
                particle["size"] = particle["size_from"] + (
                    particle["size_to"] - particle["size_from"]
                ) * store.intro_snow_color_blend
        if phase in ("fall", "flip", "rise"):
            follow = 1.0 - math.exp(-dt / INTRO_SNOW_SPEED_RESPONSE)
            store.intro_snow_speed += (store.intro_snow_target_speed - store.intro_snow_speed) * follow
            direction = 1.0 if phase == "fall" else -1.0
            distance = store.intro_snow_speed * dt

            # 按全屏共享的移动距离生成新点：间距固定，因此生成频率与速度成正比。
            store.intro_snow_spawn_distance += distance
            while store.intro_snow_spawn_distance >= store.intro_snow_spawn_spacing:
                store.intro_snow_spawn_distance -= store.intro_snow_spawn_spacing
                _intro_snow_spawn_particle("fall" if direction > 0 else "rise")

            width = config.screen_width
            height = config.screen_height
            # 粒子的独立随机速度随全屏共同速度同比缩放：减速到交界时一起趋近停滞，
            # 反向后则随共同上升速度从初始值逐步增强。
            micro_speed_scale = min(
                max(store.intro_snow_speed / INTRO_SNOW_MAX_SPEED, 0.0),
                1.0
            )
            for particle in store.intro_snow_particles:
                size = particle["size"]
                particle["x"] += particle["vx"] * micro_speed_scale * dt
                particle["y"] += (
                    direction * store.intro_snow_speed
                    + particle["vy"] * micro_speed_scale
                ) * dt

                if particle["x"] > width + size / 2.0:
                    particle["x"] = -size / 2.0
                elif particle["x"] < -size / 2.0:
                    particle["x"] = width + size / 2.0

                if direction > 0 and particle["y"] - size / 2.0 > height:
                    particle["y"] = -size / 2.0
                elif direction < 0 and particle["y"] + size / 2.0 < 0:
                    particle["y"] = height + size / 2.0

    def intro_snow_dialogue_callback(event, interact=True, **kwargs):
        if (event != "begin" or not interact or not store.intro_snow_active):
            return

        intro_snow_tick()

        if store.intro_snow_phase == "fall":
            store.intro_snow_fall_clicks = min(
                store.intro_snow_fall_clicks + 1, INTRO_SNOW_FALL_LINES
            )
            progress = store.intro_snow_fall_clicks / float(INTRO_SNOW_FALL_LINES)
            # 整片粒子共享同一减速曲线，并在交界处趋近于零。
            store.intro_snow_target_speed = INTRO_SNOW_MAX_SPEED * ((1.0 - progress) ** 1.7)

        elif store.intro_snow_phase == "rise":
            store.intro_snow_rise_clicks = min(
                store.intro_snow_rise_clicks + 1, INTRO_SNOW_RISE_LINES
            )
            progress = store.intro_snow_rise_clicks / float(INTRO_SNOW_RISE_LINES)
            # 反向时先跃升到适中速度，再随对白继续共同加速。
            speed_range = INTRO_SNOW_MAX_SPEED - INTRO_SNOW_RISE_INITIAL_SPEED
            store.intro_snow_target_speed = INTRO_SNOW_RISE_INITIAL_SPEED + speed_range * (progress ** 1.7)

    def intro_snow_begin_flip():
        now = _intro_snow_now()
        store.intro_snow_phase = "flip"
        # 反色开始时整片粒子从停滞跃升为共同的向上初速。
        store.intro_snow_speed = INTRO_SNOW_RISE_INITIAL_SPEED
        store.intro_snow_target_speed = INTRO_SNOW_RISE_INITIAL_SPEED
        store.intro_snow_color_blend = 0.0
        store.intro_snow_flip_started = now
        store.intro_snow_spawn_distance = 0.0
        store.intro_snow_last_update = now
        for particle in store.intro_snow_particles:
            # 反色时按自己的向上微速度重新映射，不计入共同上升速度。
            upward_speed = -particle["vy"]
            particle["size_from"] = particle["size"]
            particle["size_to"] = _intro_snow_size_from_micro_speed(upward_speed)
        # 反向起步时若粒子池还未填满，先从下沿补入一个点。
        _intro_snow_spawn_particle("rise")

    def intro_snow_stop_at_boundary():
        intro_snow_tick()
        now = _intro_snow_now()
        store.intro_snow_phase = "hold"
        store.intro_snow_speed = 0.0
        store.intro_snow_target_speed = 0.0
        store.intro_snow_spawn_distance = 0.0
        store.intro_snow_last_update = now

    def intro_snow_begin_rise():
        now = _intro_snow_now()
        store.intro_snow_phase = "rise"
        store.intro_snow_color_blend = 1.0
        store.intro_snow_rise_clicks = 0
        store.intro_snow_last_update = now

    def intro_snow_end():
        store.intro_snow_active = False
        store.intro_snow_phase = "off"
        store.intro_snow_particles = []

screen intro_snow_field():
    tag intro_snow_field
    zorder -10

    timer 0.025 repeat True action Function(intro_snow_tick)

    for particle in intro_snow_particles:
        add Transform(
            "images/vfx/particle_snow_white.png",
            xysize=(int(particle["size"]), int(particle["size"])),
            xpos=int(particle["x"] - particle["size"] / 2.0),
            ypos=int(particle["y"] - particle["size"] / 2.0),
            matrixcolor=BrightnessMatrix(-intro_snow_color_blend),
        )
