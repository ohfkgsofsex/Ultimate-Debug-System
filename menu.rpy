label uds_panel_mod_menu:
    play music "ultimate_debug_system/assets/industrial_beat_st.ogg" noloop
    queue music "ultimate_debug_system/assets/industrial_beat_lp.ogg" loop
    show screen uds_panel_settings
    while renpy.get_screen('uds_panel_settings') is not None:
        pause
label uds_panel_settings_close:
    hide screen uds_panel_settings
    stop music
    return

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
    zorder 10001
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
                    keysym 'game_menu'
                    action PauseAudio('music', 'toggle')
                textbutton 'Назад':
                    keysym 'game_menu'
                    action Jump('uds_panel_settings_close')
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
                            text (uds_panel.DebugDisplay.INFO[uds_section][0] + ' ').ljust(55, '.') substitute False
                            textbutton '↑':
                                sensitive uds_section != uds_panel.state.order[0]
                                action Function(uds_panel.move_section, uds_section, -1)
                            textbutton '↓':
                                sensitive uds_section != uds_panel.state.order[-1]
                                action Function(uds_panel.move_section, uds_section, 1)
                            textbutton ('✓' if uds_panel.state.active[uds_section] else 'X'):
                                selected uds_panel.state.active[uds_section]
                                action Function(uds_panel.toggle_active, uds_section)
                    text '╔╗' * 32 + '\n' + '╝╚' * 32 color '#777'
                    text 'Версия игры:   {}\nВерсия Ren\'Py: {}\nВерсия Python: {}\nЗагруженных скриптов: {}'.format(
                        config.version,
                        '.'.join(str(s) for s in renpy.version_tuple),
                        '.'.join(str(s) for s in uds_panel.sys.version_info),
                        loaded_rpyc
                    )

                    text 'Музыка: 140 kilograms of sex - industrial beat.':
                        size 16
                        xmaximum min(1280, config.screen_width - 96)
