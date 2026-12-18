################################################################################
## Initialization
################################################################################

init offset = -1


################################################################################
## Styles
################################################################################

style default:
    properties gui.text_properties()
    language gui.language

style input:
    properties gui.text_properties("input", accent=True)
    adjust_spacing False

style hyperlink_text:
    properties gui.text_properties("hyperlink", accent=True)
    hover_underline True

style gui_text:
    properties gui.text_properties("interface")


style button:
    properties gui.button_properties("button")

style button_text is gui_text:
    properties gui.text_properties("button")
    yalign 0.5


style label_text is gui_text:
    properties gui.text_properties("label", accent=True)

style prompt_text is gui_text:
    properties gui.text_properties("prompt")


style bar:
    ysize gui.bar_size
    left_bar Frame("gui/bar/left.png", gui.bar_borders, tile=gui.bar_tile)
    right_bar Frame("gui/bar/right.png", gui.bar_borders, tile=gui.bar_tile)

style vbar:
    xsize gui.bar_size
    top_bar Frame("gui/bar/top.png", gui.vbar_borders, tile=gui.bar_tile)
    bottom_bar Frame("gui/bar/bottom.png", gui.vbar_borders, tile=gui.bar_tile)

style scrollbar:
    ysize gui.scrollbar_size
    base_bar Frame("gui/scrollbar/horizontal_[prefix_]bar.png", gui.scrollbar_borders, tile=gui.scrollbar_tile)
    thumb Frame("gui/scrollbar/horizontal_[prefix_]thumb.png", gui.scrollbar_borders, tile=gui.scrollbar_tile)

style vscrollbar:
    xsize gui.scrollbar_size
    base_bar Frame("gui/scrollbar/vertical_[prefix_]bar.png", gui.vscrollbar_borders, tile=gui.scrollbar_tile)
    thumb Frame("gui/scrollbar/vertical_[prefix_]thumb.png", gui.vscrollbar_borders, tile=gui.scrollbar_tile)

style slider:
    ysize gui.slider_size
    base_bar Frame("gui/slider/horizontal_[prefix_]bar.png", gui.slider_borders, tile=gui.slider_tile)
    thumb "gui/slider/horizontal_[prefix_]thumb.png"

style vslider:
    xsize gui.slider_size
    base_bar Frame("gui/slider/vertical_[prefix_]bar.png", gui.vslider_borders, tile=gui.slider_tile)
    thumb "gui/slider/vertical_[prefix_]thumb.png"


style frame:
    padding gui.frame_borders.padding
    background Frame("gui/frame.png", gui.frame_borders, tile=gui.frame_tile)



################################################################################
## In-game screens
################################################################################


## Say screen ##################################################################
##
## The say screen is used to display dialogue to the player. It takes two
## parameters, who and what, which are the name of the speaking character and
## the text to be displayed, respectively. (The who parameter can be None if no
## name is given.)
##
## This screen must create a text displayable with id "what", as Ren'Py uses
## this to manage text display. It can also create displayables with id "who"
## and id "window" to apply style properties.
##
## https://www.renpy.org/doc/html/screen_special.html#say

## fill 决定卡片内部颜色：不传就是原来的白色实心；
## 传 "#ffffff00" 就只剩 2px 黑边（装饰层用），传半透明白就是半透明文本框。
screen say_ui_card(card_x, card_y, card_width, card_height, fill="#ffffff"):
    fixed:
        xpos card_x
        ypos card_y
        xsize card_width
        ysize card_height

        ## 边框画成四条细条，内部用 fill 单独铺，这样 fill 透明时只留方框。
        add Solid("#000000") xysize (card_width, 2)
        add Solid("#000000") xysize (card_width, 2) ypos (card_height - 2)
        add Solid("#000000") xysize (2, card_height)
        add Solid("#000000") xysize (2, card_height) xpos (card_width - 2)

        add Solid(fill) xpos 2 ypos 2 xysize (card_width - 4, card_height - 4)


screen say_ui_name_card(who, card_x, card_y, card_width, card_height, fill="#ffffff"):
    fixed:
        xpos card_x
        ypos card_y
        xsize card_width
        ysize card_height

        add Solid("#000000") xysize (card_width, 2)
        add Solid("#000000") xysize (card_width, 2) ypos (card_height - 2)
        add Solid("#000000") xysize (2, card_height)
        add Solid("#000000") xysize (2, card_height) xpos (card_width - 2)

        add Solid(fill) xpos 2 ypos 2 xysize (card_width - 4, card_height - 4)

        text who id "who":
            style "say_label"
            xsize card_width
            ysize card_height
            text_align 0.5


screen tomori_thought_intro(emotion):
    ## 内心描写首句之前的独立入场画面，不显示对白框或文字。
    zorder 90
    add renpy.displayable("tomori " + emotion) at tomori_thought_entry_fade


screen say(who, what):

    ## 操作习惯：上滚轮 / ↑ 唤出历史记录（OpenHistory 负责快速淡入 + 书本声）。
    ## 右键、空格隐藏对话框由 config.keymap 里的 hide_windows 统一处理。
    key "history" action OpenHistory()

    $ is_thought = (who is None and renpy.get_say_image_tag() == "tomori")
    $ is_me = (who in ("高松灯", "我") or renpy.get_mode() == "say_me") and not is_thought
    $ tomori_line_attrs = getattr(renpy.store, "_tomori_line_image_attributes", ()) or ()
    $ has_tomori_avatar = is_me and renpy.get_say_image_tag() == "tomori" and bool(tomori_line_attrs)
    $ body_height = 279
    $ body_width = config.screen_width - 198
    $ body_x = (config.screen_width - body_width) // 2
    $ body_y = config.screen_height - body_height - 51
    $ avatar_size = body_height
    $ layer_offset = 15
    $ name_card_width = 309
    $ name_card_height = 99
    $ avatar_anchor_x = body_x + body_width - avatar_size
    ## 卡片基准位置只做"上下错开"，横向对齐——鼠标居中时是正的，靠视差才产生斜向错位。
    $ avatar_x = avatar_anchor_x
    $ avatar_y = body_y + layer_offset
    $ avatar_back_x = avatar_anchor_x
    $ avatar_back_y = body_y - layer_offset
    $ name_x = body_x
    $ name_y = body_y + layer_offset
    $ name_back_x = body_x
    $ name_back_y = body_y - layer_offset

    ## 对话框三层的白底不透明度：第一层 90%、第二层 60%、第三层 30%。
    $ front_fill = "#ffffffe6"   # 90%：姓名栏与头像栏
    $ body_fill = "#ffffff99"    # 60%：文本框
    $ back_fill = "#ffffff4d"    # 30%：背后的装饰方块

    ## 内心旁白没有姓名卡和头像；按当前台词情绪属性显示对应的全身立绘。
    if is_thought:
        $ thought_emotion = tomori_line_attrs[0] if tomori_line_attrs else "calm"
        if thought_emotion not in TOMORI_STANDEE_EMOTIONS:
            $ thought_emotion = "calm"
        if _tomori_thought_intro_completed:
            add renpy.displayable("tomori " + thought_emotion)
        else:
            add renpy.displayable("tomori " + thought_emotion) at ui_say_fade

    ## 第三层：背后的装饰方块，和第一层反向随鼠标移动。
    fixed:
        xfill True
        yfill True
        at ui_say_fade, ui_sway_back

        if who is not None:
            use say_ui_card(name_back_x, name_back_y, name_card_width, name_card_height, fill=back_fill)

        if has_tomori_avatar and not renpy.variant("small"):
            use say_ui_card(avatar_back_x, avatar_back_y, avatar_size, avatar_size, fill=back_fill)

    ## 第二层：文本框本身不随鼠标动，保证文字稳定好读；
    ## 画在装饰层之后，被半透明白盖住的黑线会按透明度变灰。
    fixed:
        xfill True
        yfill True
        at ui_say_fade

        use say_ui_card(body_x, body_y, body_width, body_height, fill=body_fill)

    ## Ren'Py 的 say window 保持在屏幕根层，使 id "what" 继续由 say 行为管理。
    ## 有姓名框时首行从姓名框底边下方 12px 开始；旁白与内心独白整段垂直居中。
    $ has_name_plate = (who is not None) or has_tomori_avatar
    $ dialogue_start_yoffset = name_y + name_card_height + 12 - (config.screen_height - gui.textbox_height) - gui.dialogue_ypos
    $ textbox_center_yoffset = body_y + body_height * 0.5 - (config.screen_height - gui.textbox_height * 0.5)
    window:
        id "window"
        at ui_say_fade
        background None

        if is_me:
            text what id "what":
                style "say_dialogue"
                xsize 1112
                yoffset dialogue_start_yoffset
        elif has_name_plate:
            text what id "what":
                style "say_dialogue"
                xsize 1294
                yoffset dialogue_start_yoffset
        else:
            text what id "what":
                style "say_dialogue"
                xsize 1294
                yalign 0.5
                yoffset textbox_center_yoffset

    ## 第一层：姓名卡和头像卡叠在 say window 上方，随鼠标小幅移动。
    fixed:
        xfill True
        yfill True
        at ui_say_fade, ui_sway_front

        if who is not None:
            use say_ui_name_card(who, name_x, name_y, name_card_width, name_card_height, fill=front_fill)

        if has_tomori_avatar and not renpy.variant("small"):
            use say_ui_card(avatar_x, avatar_y, avatar_size, avatar_size, fill=front_fill)

            add renpy.display.layout.Crop(
                (77, 0, 873, 873),
                SideImage(),
                xysize=(avatar_size - 4, avatar_size - 4)
            ) xpos (avatar_x + 2) ypos (avatar_y + 2)


style window is default
style say_label is default
style say_dialogue is default
style say_thought is say_dialogue

style namebox is default
style namebox_label is say_label


style window:
    xalign 0.5
    xfill True
    yalign gui.textbox_yalign
    ysize gui.textbox_height

style namebox:
    xpos gui.name_xpos
    ypos gui.name_ypos
    xsize gui.namebox_width
    ysize gui.namebox_height

    background "gui/namebox.png"
    padding (0, 0, 0, 0)

style say_label:
    font gui.name_text_font
    size gui.name_text_size
    color "#000000"
    outlines []
    xalign 0.5
    yalign 0.5

style say_dialogue:
    font gui.text_font
    size gui.text_size
    color "#000000"
    outlines []

    xpos gui.dialogue_xpos
    xsize gui.dialogue_width
    ypos gui.dialogue_ypos
    line_spacing 10

    adjust_spacing False


## Input screen ################################################################
##
## This screen is used to display renpy.input. The prompt parameter is used to
## pass a text prompt in.
##
## This screen must create an input displayable with id "input" to accept the
## various input parameters.
##
## http://www.renpy.org/doc/html/screen_special.html#input

screen input(prompt):
    style_prefix "input"

    window:

        vbox:
            xanchor gui.dialogue_text_xalign
            xpos gui.dialogue_xpos
            xsize gui.dialogue_width
            ypos gui.dialogue_ypos

            text prompt style "input_prompt"
            input id "input"

style input_prompt is default

style input_prompt:
    xalign gui.dialogue_text_xalign
    properties gui.text_properties("input_prompt")

style input:
    xalign gui.dialogue_text_xalign
    xmaximum gui.dialogue_width


## Choice screen ###############################################################
##
## This screen is used to display the in-game choices presented by the menu
## statement. The one parameter, items, is a list of objects, each with caption
## and action fields.
##
## http://www.renpy.org/doc/html/screen_special.html#choice

screen choice(items):
    style_prefix "choice"

    vbox:
        for i in items:
            textbutton i.caption:
                action i.action
                activate_sound UI_SFX_CLICK
                hovered Function(ui_hover_sound)


style choice_vbox is vbox
style choice_button is button
style choice_button_text is button_text

style choice_vbox:
    xalign 0.5
    yalign 0.5
    yanchor 0.5

    spacing gui.choice_spacing

style choice_button is default:
    properties gui.button_properties("choice_button")

style choice_button_text is default:
    properties gui.text_properties("choice_button")


## Quick Menu screen ###########################################################
##
## The quick menu is displayed in-game to provide easy access to the out-of-game
## menus.

screen quick_menu():

    ## Ensure this appears on top of other screens.
    zorder 100

    if quick_menu and not _tomori_thought_intro_active:

        hbox:
            style_prefix "quick"

            xalign 0.5
            yalign 0.985
            spacing 24

            textbutton _("日志"):
                xsize 141
                action OpenHistory()
                activate_sound UI_SFX_CLICK
                hovered Function(ui_hover_sound)
            textbutton _("自动"):
                xsize 141
                action Preference("auto-forward", "toggle")
                activate_sound UI_SFX_CLICK
                hovered Function(ui_hover_sound)
            textbutton _("保存"):
                xsize 141
                action [Function(ui_suppress_in_sound), Function(ui_open_menu, "save")]
                activate_sound UI_SFX_MENU_IN
                hovered Function(ui_hover_sound)
            textbutton _("设置"):
                xsize 141
                action [Function(ui_suppress_in_sound), Function(ui_open_menu)]
                activate_sound UI_SFX_MENU_IN
                hovered Function(ui_hover_sound)


## This code ensures that the quick_menu screen is displayed in-game, whenever
## the player has not explicitly hidden the interface.
init python:
    config.overlay_screens.append("quick_menu")

default quick_menu = True

style quick_button is default
style quick_button_text is button_text

style quick_button:
    background None
    padding (0, 0, 0, 0)
    xalign 0.5
    yalign 0.5

style quick_button_text:
    font gui.interface_text_font
    size 24
    idle_color "#999999"
    hover_color "#000000"
    selected_color "#000000"
    xalign 0.5
    yalign 0.5


################################################################################
## Main and Game Menu Screens
################################################################################

## Navigation screen ###########################################################
##
## This screen is included in the main and game menus, and provides navigation
## to other menus, and to start the game.

screen navigation():

    vbox:
        style_prefix "navigation"

        xpos gui.navigation_xpos
        ypos 290

        spacing gui.navigation_spacing

        if main_menu:

            textbutton _("开始") action Start()
            textbutton _("读取") action ShowMenu("load")
            textbutton _("设置") action ShowMenu("preferences")
            textbutton _("历史") action OpenHistory()
            textbutton _("关于") action ShowMenu("about")
            textbutton _("退出") action Quit(confirm=False)

        else:

            textbutton _("历史") action OpenHistory()
            textbutton _("保存") action ShowMenu("save")
            textbutton _("读取") action ShowMenu("load")
            textbutton _("设置") action ShowMenu("preferences")
            textbutton _("主菜单") action MainMenu()
            textbutton _("退出") action Quit(confirm=True)


style navigation_button is gui_button
style navigation_button_text is gui_button_text

style navigation_button:
    size_group "navigation"
    idle_background "gui/button/navigation_idle.png"
    hover_background "gui/button/navigation_hover.png"
    selected_background "gui/button/navigation_selected.png"
    xsize gui.navigation_button_width
    ysize gui.navigation_button_height

style navigation_button_text:
    font gui.name_text_font
    size 26
    idle_color "#ffffff"
    hover_color "#ffffff"
    selected_color "#ffffff"
    xalign 0.5
    yalign 0.5


## Main Menu screen ############################################################
##
## 主界面在 scripts/gui/10_ui_menu.rpy 里重写（左灰右白 + 右侧内容区），
## 这里不再定义 screen main_menu。
##
## http://www.renpy.org/doc/html/screen_special.html#main-menu


style main_menu_frame is empty
style main_menu_vbox is vbox
style main_menu_text is gui_text
style main_menu_title is main_menu_text
style main_menu_version is main_menu_text

style main_menu_frame:
    xsize 440
    yfill True

    background None

style main_menu_vbox:
    xpos 560
    ypos 160
    xsize 760

style main_menu_text:
    properties gui.text_properties("main_menu", accent=True)

style main_menu_title:
    properties gui.text_properties("title")

style main_menu_version:
    properties gui.text_properties("version")


## Game Menu screen ############################################################
##
## This lays out the basic common structure of a game menu screen. It's called
## with the screen title, and displays the background, title, and navigation.
##
## The scroll parameter can be None, or one of "viewport" or "vpgrid". When
## this screen is intended to be used with one or more children, which are
## transcluded (placed) inside it.

screen game_menu(title, scroll=None):

    style_prefix "game_menu"

    if main_menu:
        add gui.main_menu_background
    else:
        add gui.game_menu_background

    frame:
        style "game_menu_outer_frame"

        hbox:

            ## Reserve space for the navigation section.
            frame:
                style "game_menu_navigation_frame"

            frame:
                style "game_menu_content_frame"

                if scroll == "viewport":

                    viewport:
                        scrollbars "vertical"
                        mousewheel True
                        draggable True
                        pagekeys True

                        side_yfill True

                        vbox:
                            transclude

                elif scroll == "vpgrid":

                    vpgrid:
                        cols 1
                        yinitial 1.0

                        scrollbars "vertical"
                        mousewheel True
                        draggable True
                        pagekeys True

                        side_yfill True

                        transclude

                else:

                    transclude

    use navigation

    textbutton _("Return"):
        style "return_button"

        action Return()

    label title

    if main_menu:
        key "game_menu" action ShowMenu("main_menu")
    else:
        ## 右键已改为"隐藏对话框"，菜单界面里单独把它还给"返回"，
        ## 顺手也支持空格/ESC（ESC 本来由引擎处理，这里不重复绑定）。
        key "mouseup_3" action Return()
        key "K_SPACE" action Return()


style game_menu_outer_frame is empty
style game_menu_navigation_frame is empty
style game_menu_content_frame is empty
style game_menu_viewport is gui_viewport
style game_menu_side is gui_side
style game_menu_scrollbar is gui_vscrollbar

style game_menu_label is gui_label
style game_menu_label_text is gui_label_text

style return_button is navigation_button
style return_button_text is navigation_button_text

style game_menu_outer_frame:
    bottom_padding 30
    top_padding 120

    background "gui/overlay/game_menu.png"

style game_menu_navigation_frame:
    xsize 440
    yfill True

style game_menu_content_frame:
    left_margin 40
    right_margin 40
    top_margin 10

style game_menu_viewport:
    xsize 1360

style game_menu_vscrollbar:
    unscrollable gui.unscrollable

style game_menu_side:
    spacing 10

style game_menu_label:
    xpos 50
    ysize 120

style game_menu_label_text:
    size gui.title_text_size
    color gui.accent_color
    yalign 0.5

style return_button:
    xpos gui.navigation_xpos
    yalign 1.0
    yoffset -30


## About screen ################################################################
##
## This screen gives credit and copyright information about the game and Ren'Py.
##
## There's nothing special about this screen, and hence it also serves as an
## example of how to make a custom screen.

screen about():

    tag menu

    ## This use statement includes the game_menu screen inside this one. The
    ## vbox child is then included inside the viewport inside the game_menu
    ## screen.
    use game_menu(_("About"), scroll="viewport"):

        style_prefix "about"

        vbox:

            label "[config.name!t]"
            text _("[config.version!t]\n")

            hbox:
                spacing 15
                text _("Updated Character Art") style "about_small"
                text _("Deji")

            hbox:
                spacing 15
                text _("Original Character Art") style "about_small"
                text _("Derik")

            null height 15

            hbox:
                spacing 15
                text _("Updated Background Art") style "about_small"
                text _("Mugenjohncel")

            hbox:
                spacing 15
                text _("Original Background Art") style "about_small"
                text _("DaFool")

            null height 15

            hbox:
                spacing 15
                text _("Music By") style "about_small"
                text _("Alessio")

            null height 15

            hbox:
                spacing 15
                text _("Update Written By") style "about_small"
                text _("Lore")

            hbox:
                spacing 15
                text _("Originally Written By ") style "about_small"
                text _("mikey (ATP Projects)")


            text _("\nMade with {a=https://www.renpy.org/}Ren'Py{/a} [renpy.version_only]")
            null height 15
            text _("[renpy.license!t]") size 20


style about_label is gui_label
style about_label_text is gui_label_text
style about_text is gui_text

style about_label_text:
    size gui.label_text_size

style about_small:
    size 20
    minwidth 260
    textalign 1.0
    yalign 0.9


## Load and Save screens #######################################################
##
## These screens are responsible for letting the player save the game and load
## it again. Since they share nearly everything in common, both are implemented
## in terms of a third screen, file_slots.
##
## https://www.renpy.org/doc/html/screen_special.html#save https://
## www.renpy.org/doc/html/screen_special.html#load

screen save():

    tag menu

    use file_slots(_("Save"))


screen load():

    tag menu

    use file_slots(_("Load"))


screen file_slots(title):

    default page_name_value = FilePageNameInputValue(pattern=_("Page {}"), auto=_("Automatic saves"), quick=_("Quick saves"))

    use game_menu(title):

        fixed:

            ## This ensures the input will get the enter event before any of the
            ## buttons do.
            order_reverse True

            ## The page name, which can be edited by clicking on a button.
            button:
                style "page_label"

                key_events True
                xalign 0.5
                action page_name_value.Toggle()

                input:
                    style "page_label_text"
                    value page_name_value

            ## The grid of file slots.
            grid gui.file_slot_cols gui.file_slot_rows:
                style_prefix "slot"

                xalign 0.5
                yalign 0.5

                spacing gui.slot_spacing

                for i in range(gui.file_slot_cols * gui.file_slot_rows):

                    $ slot = i + 1

                    button:
                        action FileAction(slot)

                        has vbox

                        add FileScreenshot(slot) xalign 0.5

                        text FileTime(slot, format=_("{#file_time}%A, %B %d %Y, %H:%M"), empty=_("empty slot")):
                            style "slot_time_text"

                        text FileSaveName(slot):
                            style "slot_name_text"

                        key "save_delete" action FileDelete(slot)

            ## Buttons to access other pages.
            hbox:
                style_prefix "page"

                xalign 0.5
                yalign 1.0

                spacing gui.page_spacing

                textbutton _("<") action FilePagePrevious()
                key "save_page_prev" action FilePagePrevious()

                if config.has_autosave:
                    textbutton _("{#auto_page}A") action FilePage("auto")

                if config.has_quicksave:
                    textbutton _("{#quick_page}Q") action FilePage("quick")

                ## range(1, 10) gives the numbers from 1 to 9.
                for page in range(1, 10):
                    textbutton "[page]" action FilePage(page)

                textbutton _(">") action FilePageNext()
                key "save_page_next" action FilePageNext()


style page_label is gui_label
style page_label_text is gui_label_text
style page_button is gui_button
style page_button_text is gui_button_text

style slot_button is gui_button
style slot_button_text is gui_button_text
style slot_time_text is slot_button_text
style slot_name_text is slot_button_text

style page_label:
    xpadding 50
    ypadding 3

style page_label_text:
    textalign 0.5
    layout "subtitle"
    hover_color gui.hover_color

style page_button:
    properties gui.button_properties("page_button")

style page_button_text:
    properties gui.text_properties("page_button")

style slot_button:
    properties gui.button_properties("slot_button")

style slot_button_text:
    properties gui.text_properties("slot_button")


## Preferences screen ##########################################################
##
## The preferences screen allows the player to configure the game to better suit
## themselves.
##
## https://www.renpy.org/doc/html/screen_special.html#preferences

screen preferences():

    tag menu

    if renpy.mobile:
        $ cols = 2
    else:
        $ cols = 4

    use game_menu(_("Preferences"), scroll="viewport"):

        vbox:

            hbox:
                box_wrap True

                if renpy.variant("pc") or renpy.variant("web"):

                    vbox:
                        style_prefix "radio"
                        label _("Display")
                        textbutton _("Window") action Preference("display", "window")
                        textbutton _("Fullscreen") action Preference("display", "fullscreen")

                vbox:
                    style_prefix "check"
                    label _("Skip")
                    textbutton _("Unseen Text") action Preference("skip", "toggle")
                    textbutton _("After Choices") action Preference("after choices", "toggle")
                    textbutton _("Transitions") action InvertSelected(Preference("transitions", "toggle"))

                ## Additional vboxes of type "radio_pref" or "check_pref" can be
                ## added here, to add additional creator-defined preferences.

#begin language_picker

                vbox:
                    style_prefix "radio"
                    label _("Language")

                    textbutton "English" text_font "DejaVuSans.ttf" action Language(None)
                    textbutton "Česky" text_font "DejaVuSans.ttf" action Language("czech")
                    textbutton "Dansk" text_font "DejaVuSans.ttf" action Language("danish")
                    textbutton "Français" text_font "DejaVuSans.ttf" action Language("french")
                    textbutton "Italiano" text_font "DejaVuSans.ttf" action Language("italian")
                    textbutton "Bahasa Melayu" text_font "DejaVuSans.ttf" action Language("malay")
                    textbutton "Русский" text_font "DejaVuSans.ttf" action Language("russian")

                vbox:
                    style_prefix "radio"
                    label _(" ")

                    textbutton "Español" text_font "DejaVuSans.ttf" action Language("spanish")
                    textbutton "Українська" text_font "DejaVuSans.ttf" action Language("ukrainian")
                    textbutton "日本語" text_font "SourceHanSansLite.ttf" action Language("japanese")
                    textbutton "한국어" text_font "SourceHanSansLite.ttf" action Language("korean")
                    textbutton "简体中文" text_font "SourceHanSansLite.ttf" action Language("schinese")
                    textbutton "繁體中文" text_font "SourceHanSansLite.ttf" action Language("tchinese")

#end language_picker

            null height (4 * gui.pref_spacing)

            hbox:
                style_prefix "slider"
                box_wrap True

                vbox:

                    label _("Text Speed")

                    bar value Preference("text speed")

                    label _("Auto-Forward Time")

                    bar value Preference("auto-forward time")

                vbox:

                    if config.has_music:
                        label _("Music Volume")

                        hbox:
                            bar value Preference("music volume")

                    if config.has_sound:

                        label _("Sound Volume")

                        hbox:
                            bar value Preference("sound volume")

                            if config.sample_sound:
                                textbutton _("Test") action Play("sound", config.sample_sound)


                    if config.has_voice:
                        label _("Voice Volume")

                        hbox:
                            bar value Preference("voice volume")

                            if config.sample_voice:
                                textbutton _("Test") action Play("voice", config.sample_voice)

                    if config.has_music or config.has_sound or config.has_voice:
                        null height gui.pref_spacing

                        textbutton _("Mute All"):
                            action Preference("all mute", "toggle")
                            style "mute_all_button"


style pref_label is gui_label
style pref_label_text is gui_label_text
style pref_vbox is vbox

style radio_label is pref_label
style radio_label_text is pref_label_text
style radio_button is gui_button
style radio_button_text is gui_button_text
style radio_vbox is pref_vbox

style check_label is pref_label
style check_label_text is pref_label_text
style check_button is gui_button
style check_button_text is gui_button_text
style check_vbox is pref_vbox

style slider_label is pref_label
style slider_label_text is pref_label_text
style slider_slider is gui_slider
style slider_button is gui_button
style slider_button_text is gui_button_text
style slider_pref_vbox is pref_vbox

style mute_all_button is check_button
style mute_all_button_text is check_button_text

style pref_label:
    top_margin gui.pref_spacing
    bottom_margin 2

style pref_label_text:
    yalign 1.0

style pref_vbox:
    xsize 225

style radio_vbox:
    spacing gui.pref_button_spacing

style radio_button:
    properties gui.button_properties("radio_button")
    foreground "gui/button/radio_[prefix_]foreground.png"

style radio_button_text:
    properties gui.text_properties("radio_button")

style check_vbox:
    spacing gui.pref_button_spacing

style check_button:
    properties gui.button_properties("check_button")
    foreground "gui/button/check_[prefix_]foreground.png"

style check_button_text:
    properties gui.text_properties("check_button")

style slider_slider:
    xsize 350

style slider_button:
    properties gui.button_properties("slider_button")
    yalign 0.5
    left_margin 10

style slider_button_text:
    properties gui.text_properties("slider_button")

style slider_vbox:
    xsize 450


## History screen ##############################################################
##
## 玩家习惯：对话中按 ↑ / 上滚轮唤出；进来之后滚轮、↑↓、PgUp/PgDn 都是正常
## 翻阅历史（默认定位在最新一句）。右键 / 空格 / ESC 或点"返回"退出，回到
## 当前这句对话继续。
##
## 视觉上是一块居中的浅色纸面板，样式全部写在本屏幕内，方便后续换皮。

define gui.history_allow_tags = { "alt", "noalt", "rt", "rb", "art" }

screen history():

    tag menu

    ## Avoid predicting this screen, as it can be very large.
    predict False

    ## 鼠标滚轮专用按键单独处理并播放一声；键盘和拖动不播放翻页音效。
    ## 这个滚动值对象是全局的（为了加载更早历史时屏幕重建不丢位置），
    ## 所以这里不再用 default 声明，直接引用 hist_yadj。

    ## 书本摩擦声：走 OpenHistory 进来时由转场在"页面画完的那一帧"播放
    ## （见 07_history_fx.rpy 的 HistEnterDissolve），从菜单侧栏进来时在这里直接播。
    on "show" action [Function(hist_on_show), Function(ui_hist_hide_game_ui)]
    on "hide" action Function(ui_hist_show_game_ui)

    ## 盖在对话框与快捷菜单上面（它们是 zorder 0 / 100）
    zorder 250

    ## 退出：不论滚到哪儿，右键 / 空格 / ESC 都直接回游戏（一声"咔"，无淡出）
    key "mouseup_3" action CloseHistory()
    key "K_SPACE" action CloseHistory()
    key "game_menu" action CloseHistory()

    ## 鼠标滚轮：每个滚轮事件直接播放一声，不排队。
    key "mousedown_4" action HistoryScroll(hist_yadj, -1, wheel=True)
    key "mousedown_5" action HistoryScroll(hist_yadj, 1, wheel=True)

    ## 键盘翻页不播放滚轮音效。
    key "hist_up" action HistoryScroll(hist_yadj, -1)
    key "hist_down" action HistoryScroll(hist_yadj, 1)
    key "hist_pageup" action HistoryScroll(hist_yadj, -1, page=True)
    key "hist_pagedown" action HistoryScroll(hist_yadj, 1, page=True)

    ## 版面在 10_ui_menu.rpy 里：黑色遮罩 + 右侧面板从右滑出 + 历史卡片列表。
    ## 滚动值 hist_yadj、分片加载、滚轮音效、BGM 闪避全部沿用 07_history_fx.rpy。
    use ui_history_panel

## 历史界面的排版全部写在 ui_history_body() 里，故不再保留模板里的
## history_window / history_name / history_text 等旧样式。


## Help screen #################################################################
##
## A screen that gives information about key and mouse bindings. It uses other
## screens (keyboard_help, mouse_help, and gamepad_help) to display the actual
## help.

screen help():

    tag menu

    default device = "keyboard"

    use game_menu(_("Help"), scroll="viewport"):

        style_prefix "help"

        vbox:
            spacing 15

            hbox:

                textbutton _("Keyboard") action SetScreenVariable("device", "keyboard")
                textbutton _("Mouse") action SetScreenVariable("device", "mouse")

                if GamepadExists():
                    textbutton _("Gamepad") action SetScreenVariable("device", "gamepad")

            if device == "keyboard":
                use keyboard_help
            elif device == "mouse":
                use mouse_help
            elif device == "gamepad":
                use gamepad_help


screen keyboard_help():

    hbox:
        label _("Enter")
        text _("Advances dialogue and activates the interface.")

    hbox:
        label _("Space")
        text _("Hides the dialogue box (press again to restore).")

    hbox:
        label _("Up Arrow")
        text _("Opens the dialogue history.")

    hbox:
        label _("Arrow Keys")
        text _("Navigate the interface.")

    hbox:
        label _("Escape")
        text _("Accesses the game menu.")

    hbox:
        label _("Ctrl")
        text _("Skips dialogue while held down.")

    hbox:
        label _("Tab")
        text _("Toggles dialogue skipping.")

    hbox:
        label _("Page Up")
        text _("Rolls back to earlier dialogue.")

    hbox:
        label _("Page Down")
        text _("Rolls forward to later dialogue.")

    hbox:
        label "H"
        text _("Hides the user interface.")

    hbox:
        label "S"
        text _("Takes a screenshot.")

    hbox:
        label "V"
        text _("Toggles assistive {a=https://www.renpy.org/l/voicing}self-voicing{/a}.")

    hbox:
        label "Shift+A"
        text _("Opens the accessibility menu.")


screen mouse_help():

    hbox:
        label _("Left Click")
        text _("Advances dialogue and activates the interface.")

    hbox:
        label _("Middle Click")
        text _("Hides the user interface.")

    hbox:
        label _("Right Click")
        text _("Hides the dialogue box (press again to restore).")

    hbox:
        label _("Mouse Wheel Up")
        text _("Opens the dialogue history.")

    hbox:
        label _("Mouse Wheel Down")
        text _("Advances dialogue like left click or Enter.")


screen gamepad_help():

    hbox:
        label _("Right Trigger\nA/Bottom Button")
        text _("Advances dialogue and activates the interface.")

    hbox:
        label _("Left Trigger\nLeft Shoulder")
        text _("Rolls back to earlier dialogue.")

    hbox:
        label _("Right Shoulder")
        text _("Rolls forward to later dialogue.")

    hbox:
        label _("D-Pad, Sticks")
        text _("Navigate the interface.")

    hbox:
        label _("Start, Guide")
        text _("Accesses the game menu.")

    hbox:
        label _("Y/Top Button")
        text _("Hides the user interface.")

    textbutton _("Calibrate") action GamepadCalibrate()


style help_button is gui_button
style help_button_text is gui_button_text
style help_label is gui_label
style help_label_text is gui_label_text
style help_text is gui_text

style help_button:
    properties gui.button_properties("help_button")
    xmargin 8

style help_button_text:
    properties gui.text_properties("help_button")

style help_label:
    xsize 250
    right_padding 20

style help_label_text:
    size gui.text_size
    xalign 1.0
    textalign 1.0



################################################################################
## Additional screens
################################################################################


## Confirm screen ##############################################################
##
## The confirm screen is called when Ren'Py wants to ask the player a yes or no
## question.
##
## http://www.renpy.org/doc/html/screen_special.html#confirm

screen confirm(message, yes_action, no_action):

    ## 引擎自己的确认窗（退出、返回标题等）统一走我们那套黑标题条卡片，
    ## 免得游戏里出现两种长相的确认框。实现在 10_ui_menu.rpy。
    use ui_confirm_dialog(_(message), yes_action, no_action)


style confirm_frame is gui_frame
style confirm_prompt is gui_prompt
style confirm_prompt_text is gui_prompt_text
style confirm_button is gui_medium_button
style confirm_button_text is gui_medium_button_text

style confirm_frame:
    background Frame([ "gui/confirm_frame.png", "gui/frame.png"], gui.confirm_frame_borders, tile=gui.frame_tile)
    padding gui.confirm_frame_borders.padding
    xalign .5
    yalign .5

style confirm_prompt_text:
    textalign 0.5
    layout "subtitle"

style confirm_button:
    properties gui.button_properties("confirm_button")

style confirm_button_text:
    properties gui.text_properties("confirm_button")


## Skip indicator screen #######################################################
##
## The skip_indicator screen is displayed to indicate that skipping is in
## progress.
##
## https://www.renpy.org/doc/html/screen_special.html#skip-indicator

screen skip_indicator():

    zorder 100
    style_prefix "skip"

    frame:

        hbox:
            spacing 6

            text _("Skipping")

            text "▸" at delayed_blink(0.0, 1.0) style "skip_triangle"
            text "▸" at delayed_blink(0.2, 1.0) style "skip_triangle"
            text "▸" at delayed_blink(0.4, 1.0) style "skip_triangle"


## This transform is used to blink the arrows one after another.
transform delayed_blink(delay, cycle):
    alpha .5

    pause delay

    block:
        linear .2 alpha 1.0
        pause .2
        linear .2 alpha 0.5
        pause (cycle - .4)
        repeat


style skip_frame is empty
style skip_text is gui_text
style skip_triangle is skip_text

style skip_frame:
    ypos gui.skip_ypos
    background Frame("gui/skip.png", gui.skip_frame_borders, tile=gui.frame_tile)
    padding gui.skip_frame_borders.padding

style skip_text:
    size gui.notify_text_size

style skip_triangle:
    ## We have to use a font that has the BLACK RIGHT-POINTING SMALL TRIANGLE
    ## glyph in it.
    font "DejaVuSans.ttf"


## Notify screen ###############################################################
##
## The notify screen is used to show the player a message. (For example, when
## the game is quicksaved or a screenshot has been taken.)
##
## https://www.renpy.org/doc/html/screen_special.html#notify-screen

screen notify(message):

    zorder 100
    style_prefix "notify"

    frame at notify_appear:
        text "[message!tq]"

    timer 3.25 action Hide('notify')


transform notify_appear:
    on show:
        alpha 0
        linear .25 alpha 1.0
    on hide:
        linear .5 alpha 0.0


style notify_frame is empty
style notify_text is gui_text

style notify_frame:
    ypos gui.notify_ypos

    background Frame("gui/notify.png", gui.notify_frame_borders, tile=gui.frame_tile)
    padding gui.notify_frame_borders.padding

style notify_text:
    properties gui.text_properties("notify")


## NVL screen ##################################################################
##
## This screen is used for NVL-mode dialogue and menus.
##
## http://www.renpy.org/doc/html/screen_special.html#nvl


screen nvl(dialogue, items=None):

    window:
        style "nvl_window"

        has vbox:
            spacing gui.nvl_spacing

        ## Displays dialogue in either a vpgrid or the vbox.
        if gui.nvl_height:

            vpgrid:
                cols 1
                yinitial 1.0

                use nvl_dialogue(dialogue)

        else:

            use nvl_dialogue(dialogue)

        ## Displays the menu, if given. The menu may be displayed incorrectly if
        ## config.narrator_menu is set to True.
        for i in items:

            textbutton i.caption:
                action i.action
                style "nvl_button"

    add SideImage() xalign 0.0 yalign 1.0


screen nvl_dialogue(dialogue):

    for d in dialogue:

        window:
            id d.window_id

            fixed:
                yfit gui.nvl_height is None

                if d.who is not None:

                    text d.who:
                        id d.who_id

                text d.what:
                    id d.what_id


## This controls the maximum number of NVL-mode entries that can be displayed at
## once.
define config.nvl_list_length = 6

style nvl_window is default
style nvl_entry is default

style nvl_label is say_label
style nvl_dialogue is say_dialogue

style nvl_button is button
style nvl_button_text is button_text

style nvl_window:
    xfill True
    yfill True

    background None
    padding (280, 120, 280, 120)

style nvl_entry:
    xfill True
    ysize None

style nvl_label:
    xpos gui.nvl_name_xpos
    xanchor gui.nvl_name_xalign
    ypos gui.nvl_name_ypos
    yanchor 0.0
    xsize gui.nvl_name_width
    min_width gui.nvl_name_width
    textalign gui.nvl_name_xalign

style nvl_dialogue:
    xpos 0
    xanchor 0.0
    ypos 0
    xsize 1360
    min_width 1360
    textalign 0.0
    layout ("subtitle" if gui.nvl_text_xalign else "tex")

style nvl_thought:
    xpos 0
    xanchor 0.0
    ypos 0
    xsize 1360
    min_width 1360
    textalign 0.0
    layout ("subtitle" if gui.nvl_text_xalign else "tex")

style nvl_button:
    properties gui.button_properties("nvl_button")
    xpos gui.nvl_button_xpos
    xanchor gui.nvl_button_xalign

style nvl_button_text:
    properties gui.text_properties("nvl_button")



################################################################################
## Mobile Variants
################################################################################

style pref_vbox:
    variant "medium"
    xsize 450

## Since a mouse may not be present, we replace the quick menu with a version
## that uses fewer and bigger buttons that are easier to touch.
screen quick_menu():
    variant "touch"

    zorder 100

    if not _tomori_thought_intro_active:
        hbox:
            style_prefix "quick"

            xalign 0.5
            yalign 1.0

            textbutton _("Back") action Rollback()
            textbutton _("Skip") action Skip() alternate Skip(fast=True, confirm=True)
            textbutton _("Auto") action Preference("auto-forward", "toggle")
            textbutton _("Menu") action ShowMenu()


style window:
    variant "small"
    background "gui/phone/textbox.png"

style nvl_window:
    variant "small"
    background "gui/phone/nvl.png"

style main_menu_frame:
    variant "small"
    background "gui/phone/overlay/main_menu.png"

style game_menu_outer_frame:
    variant "small"
    background "gui/phone/overlay/game_menu.png"

style game_menu_navigation_frame:
    variant "small"
    xsize 340

style game_menu_content_frame:
    variant "small"
    top_margin 0

style game_menu_viewport:
    variant "small"
    xsize 870

style pref_vbox:
    variant "small"
    xsize 400

style slider_pref_vbox:
    variant "small"
    xsize None

style slider_pref_slider:
    variant "small"
    xsize 600

# Shrink the title.
style main_menu_vbox:
    variant "small"
    xsize 900
