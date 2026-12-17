## ending_letter.rpy — 片尾 ED 后自动触发的手写信件演出
## 参考 DDLC 结局信件屏幕占比（1200x1080 居中横格信纸 + 纯黑衬底）
## 特性：展开信纸动效 + 纸张摩擦声 + 小赖手写体 + 鼠标按住拖拽/滚轮阅读 + 动态电脑本机日期

init -2 python:
    import datetime as _el_dt

    def el_today_date_str():
        now = _el_dt.datetime.now()
        return f"{now.year} 年 {now.month} 月 {now.day} 日"

    ENDING_LETTER_PARAGRAPHS = [
        "喂！{b}你{/b}，还在看吗？",
        "好啦，演出快结束啦，灯还没回来，我就偷偷占一点收尾的空档，跟一直陪我们看到这里的你说几句话。",
        "先声明一下啊！我知道你刚才在屏幕外面肯定一直在心里吐槽我——{size=*0.5}“千早爱音你这家伙也太胡来了吧！”“哪有人拿假诊断书骗人私奔的啊！”“还在人家病房里蹭草莓布丁吃！”……{/size}行啦行啦！可是没办法嘛！再说了，我也不觉得怎么不妥！这话听起来太高傲了，但是我想，灯也一定是这样想的。",
        "总之呢，接下来我们打算去一个{i}全新的地方{/i}。",
        "具体是哪儿，其实我们俩谁也不知道。大概不是伦敦——不对，是一定不是！我讨厌那个天天下雨的鬼地方。我们说不定会去某个地图上连名字都很小的海边小镇，有永远不会晚点的电车，有开到很晚的面包房，还有乐队——一只就足够啦。呃……当然！如果有别人能和我们一起玩，那该多好呀！其实我想，去哪儿都无所谓啦。听起来是不是还挺像那么回事的？",
        "啊，糟了，楼梯口好像有脚步声了……不能再写了！",
        "最后，有句话我一定要替她带到——",
        "她自己大概不好意思直说，所以就由本小姐全权代表啦：{b}谢谢你的存在，真的非常、非常感谢你。{/b}",
        "屏幕外面的你，以后也要好好吃饭，好好睡觉，遇到晴天的时候记得出门晒晒太阳。既然我们会像你们希望的那样幸福下去，那么，请你们也要一直幸福下去！可不准弄坏了身体什么的，千万别学我们……嗯，当然啦，如果哪天你实在觉得快被无聊的日常憋坏了，偶尔也想学我们干一两件没那么懂事的小事，好像也不是完全不行嘛！",
        "好啦，就先写到这儿吧。",
        "千早爱音和高松灯，现在正式出发去新世界咯。",
        "有机会的话，我们下次见！",
    ]


# ==============================================================================
# 1. 手写信件专属样式
# ==============================================================================

style el_letter_text is text:
    font "fonts/Xiaolai-Regular.ttf"
    size 31
    color "#2B2E38"
    kerning 1.5
    line_spacing 26
    xsize 936

style el_sign_name is text:
    font "fonts/Xiaolai-Regular.ttf"
    size 31
    color "#2B2E38"
    kerning 2.5
    xalign 1.0

style el_sign_date is text:
    font "fonts/Xiaolai-Regular.ttf"
    size 24
    color "#525663"
    kerning 2.0
    xalign 1.0

style el_close_button is button:
    xalign 0.5
    padding (28, 12, 28, 12)
    background None
    hover_background Solid("#E4652A1A")
    activate_sound "audio/sfx/sfx_page_turn.ogg"

style el_close_button_text is text:
    font "fonts/Xiaolai-Regular.ttf"
    size 26
    kerning 4.0
    idle_color "#686461"
    hover_color "#C84B1F"


# ==============================================================================
# 2. 展开信纸与折痕 ATL 动效
# ==============================================================================

transform el_letter_unfold:
    xalign 0.5
    yalign 0.5
    subpixel True
    alpha 0.0
    xzoom 0.94
    yzoom 0.12
    yoffset 40
    easeout_cubic 0.35 alpha 1.0 xzoom 0.98 yzoom 0.62 yoffset 14
    easeout_cubic 0.50 xzoom 1.0 yzoom 1.0 yoffset 0

transform el_crease_fade:
    alpha 0.34
    pause 0.18
    easeout_cubic 0.72 alpha 0.06

transform el_hint_pulse:
    alpha 0.0
    pause 0.95
    linear 0.45 alpha 0.72
    block:
        easein_cubic 1.1 alpha 0.40
        easeout_cubic 1.1 alpha 0.76
        repeat 2
    linear 0.80 alpha 0.0


# ==============================================================================
# 3. 信件展示屏幕（支持鼠标拖拽、滚轮及翻页键，底端点击“收起信件”结束）
# ==============================================================================

screen ending_letter_screen(date_str):

    modal True

    ## 屏蔽右键/ESC 误跳，让玩家从容读完或拖拽浏览
    key "game_menu" action NullAction()
    key "mouseup_3" action NullAction()

    add Solid("#000000")

    fixed:
        xsize 1200
        ysize 1080
        at el_letter_unfold

        ## 可拖拽 / 可滚轮阅读的横格信纸主体
        viewport id "el_vp":
            xsize 1200
            ysize 1080
            draggable True
            mousewheel True
            pagekeys True
            scrollbars None

            frame:
                background Tile("images/ui/ending_letter_paper.png")
                xsize 1200
                yminimum 1080
                padding (132, 134, 132, 110)

                vbox:
                    xfill True
                    spacing 46

                    for para in ENDING_LETTER_PARAGRAPHS:
                        text para style "el_letter_text"

                    null height 18

                    ## 右下角署名与电脑本机日期
                    vbox:
                        xalign 1.0
                        spacing 12

                        text "千早爱音" style "el_sign_name"
                        text "高松灯" style "el_sign_name"
                        null height 4
                        text "[date_str]" style "el_sign_date"

                    null height 34

                    ## 信尾收起按钮
                    textbutton "— 收起信件 —":
                        style "el_close_button"
                        text_style "el_close_button_text"
                        action Return()

        ## 信纸三折水平折痕光影（展开时渐淡保留轻微质感）
        vbox:
            xpos 0
            ypos 0.33
            xsize 1200
            at el_crease_fade
            add Solid("#2C241E") xsize 1200 ysize 2
            add Solid("#FFFFFF") xsize 1200 ysize 2

        vbox:
            xpos 0
            ypos 0.66
            xsize 1200
            at el_crease_fade
            add Solid("#2C241E") xsize 1200 ysize 2
            add Solid("#FFFFFF") xsize 1200 ysize 2

        ## 右侧纸缘极细垂直滚动指示条
        vbar:
            value YScrollValue("el_vp")
            xalign 1.0
            xoffset -18
            yalign 0.5
            xsize 5
            ysize 980
            top_bar Solid("#00000000")
            bottom_bar Solid("#00000000")
            thumb Solid("#8A7E7255")
            hover_thumb Solid("#8A7E72AA")

        ## 初入提示（引导向下拖拽/滚轮，数秒后自动淡隐）
        text "按住信纸拖拽或滚轮向下阅读 ↓":
            font "fonts/Xiaolai-Regular.ttf"
            size 18
            kerning 2.0
            color "#6E675F"
            xalign 0.5
            yalign 1.0
            yoffset -22
            at el_hint_pulse


# ==============================================================================
# 4. 剧情调用入口（由 game_credits 末尾必触调用）
# ==============================================================================

label ending_letter:

    $ _el_prev_skip = _skipping
    $ _skipping = False
    $ quick_menu = False
    window hide

    scene black with dissolve

    play music bgm_dialogue_warm fadein 2.5 loop
    play sound "audio/sfx/sfx_paper_crinkle.ogg" volume 0.85

    $ _el_date_str = el_today_date_str()
    call screen ending_letter_screen(_el_date_str)

    play sound "audio/sfx/sfx_page_turn.ogg" volume 0.75
    stop music fadeout 1.8
    scene black with fade

    $ _skipping = _el_prev_skip
    return
