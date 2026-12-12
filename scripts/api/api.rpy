init -60 python in uds_api:
    from store.uds_panel import register_section
    from store.uds_console import console as _console, CommandSyntaxError

    API_VERSION = (1, 10)
    register_command = _console.register

init -59 python in udm_api:
    from store.uds_api import API_VERSION, register_section, register_command, CommandSyntaxError
