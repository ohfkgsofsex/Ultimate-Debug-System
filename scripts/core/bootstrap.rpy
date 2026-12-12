init -89 python in uds_panel:
    import renpy.exports as renpy

    base_sections = frozenset(section_registry)
    state = PanelState()

init -69 python in uds_console:
    console.base_aliases = frozenset(console.commands)

init 999 python in uds_panel:
    import renpy.exports as renpy

    if cleanup_section_settings not in renpy.game.post_init:
        renpy.game.post_init.append(cleanup_section_settings)
    if 'uds_panel_layer' not in renpy.config.top_layers:
        renpy.config.top_layers.append('uds_panel_layer')
    if show_panel not in renpy.config.interact_callbacks:
        renpy.config.interact_callbacks.append(show_panel)
    renpy.store.mods['uds_panel_mod_menu'] = '{font=Ultimate-Debug-System/assets/cga.ttf}{size=24}[[Ultimate Debug System] Настройки{/size}{/font}'
