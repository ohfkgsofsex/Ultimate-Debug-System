label uds_panel_mod_menu:
    $ _game_menu_screen = None
    $ _autosave = False

    play music "Ultimate-Debug-System/assets/industrial_beat_st.ogg" noloop
    queue music "Ultimate-Debug-System/assets/industrial_beat_lp.ogg" loop

    call screen uds_panel_settings

    stop music
    return
