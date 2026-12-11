# Apply after ES replaces the SDK keymap in control/keymap.rpyc (init 12).
init 999 python hide:
    for action, key in (
            ('input_left', 'repeat_K_LEFT'),
            ('input_right', 'repeat_K_RIGHT'),
            ('input_backspace', 'repeat_K_BACKSPACE'),
            ('input_delete', 'repeat_K_DELETE'),
            ('reload_game', 'shift_K_r'),
            ('console', 'shift_K_o')):
        if key not in config.keymap[action]:
            config.keymap[action].append(key)
    renpy.clear_keymap_cache()
