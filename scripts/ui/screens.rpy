init python:
    import sys
    import renpy.exports as renpy
    from store import config, ui, uds_panel, uds_console

style uds_panel_text is default:
    font 'Ultimate-Debug-System/assets/cga.ttf'
    size 8
    color '#fff'
    outlines []
    line_spacing 0
style uds_panel_button is default:
    padding (0, 0)
    margin (0, 0)
    background Solid('#fff')
    hover_background Solid('#999')
    hover_sound None
    activate_sound None
    keyboard_focus False
style uds_panel_button_text is uds_panel_text:
    color '#000'
style uds_panel_frame is default:
    padding (8, 8)
    margin (0, 0)
    background Solid('#0009')
style uds_panel_hbox is default:
    spacing 8
style uds_panel_vbox is default:
    spacing 0
style uds_panel_viewport is default:
    xfill False
    yfill False

screen uds_panel_overlay():
    layer 'uds_panel_layer'
    zorder 10000
    style_prefix 'uds_panel'
    default uds_tooltip = None
    frame:
        align (0.0, 0.0)
        xmaximum config.screen_width
        vbox:
            hbox:
                textbutton ('+' if uds_panel.state.minimized else '-'):
                    action Function(uds_panel.toggle_minimized)
                    hovered SetScreenVariable('uds_tooltip', 'Свернуть или развернуть панель.')
                    unhovered SetScreenVariable('uds_tooltip', None)
                text 'UDS - Панель'
                textbutton 'Консоль':
                    action Show('uds_console')
                    tooltip 'Открыть командную консоль UDS.'
                use uds_panel_controls()
                if uds_panel.state.minimized and uds_panel.state.active['perf']:
                    add DynamicDisplayable(uds_panel.perf_compact)
            if not uds_panel.state.minimized:
                text (uds_tooltip or GetTooltip() or 'Наведите курсор на кнопку для подсказки.') substitute False
                viewport:
                    ymaximum max(32, config.screen_height - 64)
                    xmaximum max(32, config.screen_width - 16)
                    mousewheel True
                    draggable True
                    vbox:
                        for uds_section in uds_panel.active_sections():
                            hbox:
                                textbutton ('-' if uds_panel.state.sections[uds_section] else '+'):
                                    action Function(uds_panel.toggle_section, uds_section)
                                    hovered SetScreenVariable('uds_tooltip', uds_panel.section_registry[uds_section]['description'])
                                    unhovered SetScreenVariable('uds_tooltip', None)
                                add uds_panel.DebugDisplay(uds_section, uds_panel.state.sections[uds_section])

screen uds_panel_controls():
    style_prefix 'uds_panel'
    hbox:
        textbutton '[[R]':
            action Function(renpy.reload_script)
            tooltip 'Перезагрузить все скрипты.'
        textbutton ('[[АВТО]' if renpy.get_autoreload() else '[[РУЧН]'):
            action Function(uds_panel.toggle_autoreload)
            tooltip 'Переключить автоперезагрузку при обновлении файлов.'

style uds_console_text is uds_panel_text:
    font 'Ultimate-Debug-System/assets/vga.ttf'
    size 16
style uds_console_button is uds_panel_button:
    keyboard_focus True
style uds_console_button_text is uds_console_text:
    color '#000'
style uds_console_input is uds_console_text
style uds_console_hbox:
    spacing 8
style uds_console_vbox:
    spacing 0

style uds_console_bar_glyph is uds_panel_text:
    antialias False
style uds_console_vbar_glyph is uds_console_text:
    antialias False
style uds_console_bar is default:
    ysize 8
    xminimum 24
    bar_vertical False
    bar_resizing False
    left_gutter 8
    right_gutter 8
    base_bar Frame(Text('▐═▌', style='uds_console_bar_glyph'), 8, 0, tile=True)
    thumb Text('█', style='uds_console_bar_glyph')
    hover_thumb Text('█', style='uds_console_bar_glyph', color='#999')
    thumb_shadow None
    thumb_offset 0
    unscrollable 'insensitive'
style uds_console_vbar is default:
    xsize 8
    yminimum 48
    bar_vertical True
    bar_resizing False
    top_gutter 16
    bottom_gutter 16
    base_bar Frame(Text('▄\n║\n▀', style='uds_console_vbar_glyph'), 0, 16, tile=True)
    thumb Text('█', style='uds_console_vbar_glyph')
    hover_thumb Text('█', style='uds_console_vbar_glyph', color='#999')
    thumb_shadow None
    thumb_offset 0
    unscrollable 'insensitive'
style uds_console_scrollbar is uds_console_bar
style uds_console_vscrollbar is uds_console_vbar:
    bar_invert True

screen uds_console():
    layer 'uds_panel_layer'
    zorder 20000
    modal True
    style_prefix 'uds_console'
    default input_value = ''
    default hint = ''
    default command_input = ScreenVariableInputValue('input_value')
    default output_scroll = ui.adjustment()
    $ output_height = max(48, (config.screen_height - 144) // 16 * 16)
    $ suggestions = uds_console.console.row(uds_console.console.suggestions(input_value), max(0, config.screen_width - 120))
    $ history = uds_console.console.row(list(reversed(uds_console.console.input_history)), max(0, config.screen_width - 120))
    $ autocomplete = suggestions[0] if suggestions else ''
    $ syntax_hint = uds_console.console.syntax_hint(input_value)
    on 'show' action [Function(uds_console.console.start), command_input.Enable()]
    timer .1 repeat True action Function(uds_console.refresh_output, _update_screens=False)
    key 'K_TAB' action [SetScreenVariable('input_value', hint or autocomplete), command_input.Enable()]
    frame:
        background Solid('#000c')
        padding (16, 16)
        xfill True
        yfill True
        vbox:
            yalign 1.0
            xfill True
            hbox:
                viewport:
                    id 'uds_console_output'
                    xsize max(8, config.screen_width - 48)
                    ysize output_height
                    mousewheel True
                    draggable True
                    yadjustment output_scroll
                    yinitial 1.0
                    add uds_console.Output(output_height, output_scroll)
                vbar:
                    id 'uds_console_output_scrollbar'
                    style 'uds_console_vscrollbar'
                    ysize output_height
                    adjustment output_scroll
            null height 16
            fixed:
                id 'uds_console_history'
                ysize 16
                hbox:
                    text 'Команды:' id 'uds_console_row_title' color '#aaa'
                    for suggestion in (suggestions if input_value else history):
                        textbutton uds_panel.safe(suggestion, decode=False).replace('[', '[['):
                            action [SetScreenVariable('input_value', suggestion), SetScreenVariable('hint', ''), command_input.Enable()]
                            hovered SetScreenVariable('hint', suggestion if input_value else '')
                            unhovered SetScreenVariable('hint', '')
            fixed:
                ysize 16
                text (uds_panel.safe('Синтаксис: ' + syntax_hint, decode=False) if syntax_hint else ''):
                    id 'uds_console_syntax'
                    color uds_console.COLORS['warning']
                    substitute False
            null height 16
            hbox:
                text '> '
                fixed:
                    ysize 16
                    text uds_panel.safe(hint or autocomplete, decode=False) color '#888' substitute False
                    input:
                        id 'uds_console_input'
                        value command_input
                        pixel_width max(32, config.screen_width - 48)
                        copypaste True
            null height 16
            hbox:
                textbutton 'Выполнить ([[Enter])':
                    id 'uds_console_execute'
                    keysym ['noshift_K_RETURN', 'noshift_K_KP_ENTER']
                    action [Function(uds_console.console, input_value), SetScreenVariable('input_value', ''), SetScreenVariable('hint', ''), command_input.Enable()]
                textbutton 'Выполнить и закрыть ([[Shift + Enter])':
                    id 'uds_console_execute_close'
                    keysym ['shift_K_RETURN', 'shift_K_KP_ENTER']
                    action [Function(uds_console.console, input_value), Hide('uds_console')]
                textbutton 'Закрыть ([[Escape])':
                    id 'uds_console_close'
                    keysym 'game_menu'
                    action Hide('uds_console')

style uds_panel_menu_text is uds_panel_text:
    size 16
style uds_panel_menu_button is uds_panel_button:
    padding (8, 0)
    keyboard_focus True
style uds_panel_menu_button_text is uds_panel_menu_text:
    color '#000'
    selected_color '#fff'
    insensitive_color '#777'
style uds_panel_menu_button:
    selected_background Solid('#555')
    selected_hover_background Solid('#333')
style uds_panel_menu_frame is uds_panel_frame:
    padding (16, 16)
    background Solid('#111')
style uds_panel_menu_vbox is uds_panel_vbox:
    spacing 16
style uds_panel_menu_hbox is uds_panel_hbox:
    spacing 16
style uds_panel_menu_viewport is uds_panel_viewport

screen uds_panel_settings():
    modal True
    style_prefix 'uds_panel_menu'

    add Solid('#0009')

    default loaded_rpyc = len([i for i in renpy.list_files() if i.endswith('.rpyc')])

    frame:
        align (.5, .5)
        xmaximum 1440
        vbox:
            hbox:
                text 'Ultimate Debug System '.ljust(39, '.')
                textbutton 'Выключить музыку':
                    action PauseAudio('music', 'toggle')
                textbutton 'Назад':
                    keysym 'game_menu'
                    action Return()
            text '╔╗' * 32 + '\n' + '╝╚' * 32 color '#777'
            viewport:
                ymaximum max(64, (config.screen_height - 144) // 16 * 16)
                mousewheel True
                draggable False
                vbox:
                    hbox:
                        text 'Панель отладки '.ljust(61, '.')
                        textbutton ('✓' if uds_panel.state.enabled else 'X'):
                            selected uds_panel.state.enabled
                            action Function(uds_panel.set_enabled, not uds_panel.state.enabled)
                    text '╔╗' * 32 + '\n' + '╝╚' * 32 color '#777'
                    hbox:
                        text 'Разделы '.ljust(28, '.')
                        textbutton 'Восстановить значения по умолчанию':
                            action Function(uds_panel.reset_settings)
                    for uds_section index uds_section in uds_panel.state.order:
                        hbox:
                            text (uds_panel.section_registry[uds_section]['title'] + ' ').ljust(55, '.') substitute False
                            textbutton '↑':
                                sensitive uds_section != uds_panel.state.order[0]
                                action Function(uds_panel.move_section, uds_section, -1)
                            textbutton '↓':
                                sensitive uds_section != uds_panel.state.order[-1]
                                action Function(uds_panel.move_section, uds_section, 1)
                            textbutton ('✓' if uds_panel.state.active[uds_section] else 'X'):
                                selected uds_panel.state.active[uds_section]
                                action Function(uds_panel.toggle_section, uds_section, 'active')
                    text '╔╗' * 32 + '\n' + '╝╚' * 32 color '#777'
                    text 'Версия игры:   {}\nВерсия Ren\'Py: {}\nВерсия Python: {}\nЗагруженных скриптов: {}'.format(
                        config.version,
                        '.'.join(str(s) for s in renpy.version_tuple),
                        '.'.join(str(s) for s in sys.version_info),
                        loaded_rpyc
                    )

                    text 'Музыка: 140 kilograms of sex - industrial beat.':
                        size 16
                        xmaximum min(1280, config.screen_width - 96)
