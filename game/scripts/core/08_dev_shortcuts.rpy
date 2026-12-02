## 08_dev_shortcuts.rpy - 开发者测试专用快捷键与调试工具
## （正式发布上线前可直接删除此文件，或将 DEV_MODE 设为 False）

init -1 python:
    # 开发者调试总开关
    DEV_MODE = True

    # =========================================================================
    # 快进速率调节（每句对白文本停留时间，单位：毫秒 ms）
    # 数值越大越慢，数值越小越快：
    # - 50ms:  极快（每秒约 20 句）
    # - 100ms: 适中推荐（每秒约 10 句，能清晰看清说话人和对白内容，便于定位）
    # - 150ms: 平缓（每秒约 6~7 句）
    # =========================================================================
    DEV_SKIP_DELAY_MS = 100

    if DEV_MODE:
        # 1. 允许快进未读内容（方便开发测试随时快进跳转）
        config.allow_skipping = True
        config.fast_skipping = False # 不使用秒跳穿梭，保证对白正常渲染推进
        config.skip_delay = DEV_SKIP_DELAY_MS

        default_preferences = getattr(renpy.game, "preferences", None)
        if default_preferences:
            default_preferences.skip_unseen = True
