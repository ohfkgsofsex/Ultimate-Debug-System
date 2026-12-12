init -120 python in uds_panel:
    import re
    import renpy.exports as renpy

    def to_text(value):
        if isinstance(value, unicode):
            return value
        if isinstance(value, str):
            return value.decode('utf-8', 'replace')
        try:
            return unicode(value)
        except Exception:
            try:
                return str(value).decode('utf-8', 'replace')
            except Exception:
                return repr(value).decode('utf-8', 'replace')

    _unicode_codes = re.compile(
        r'\\\\|\\u[dD][89aAbB][0-9a-fA-F]{2}\\u[dD][c-fC-F][0-9a-fA-F]{2}'
        r'|\\u[0-9a-fA-F]{4}|\\U[0-9a-fA-F]{8}|(?:\\x[0-9a-fA-F]{2})+')
    _unpaired_surrogates = re.compile(
        u'[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]')

    def display_text(value):
        def decode(match):
            code = match.group(0)
            if code == r'\\':
                return code
            if code.startswith(r'\x'):
                try:
                    raw = bytearray(int(code[i + 2:i + 4], 16)
                        for i in range(0, len(code), 4))
                    decoded = raw.decode('utf-8', 'strict')
                    if _unpaired_surrogates.search(decoded) or decoded.encode('utf-8') != raw:
                        return code
                    return decoded
                except UnicodeError:
                    return code
            number = int(code[2:6] if code[1] == 'u' else code[2:], 16)
            if len(code) == 12:
                number = 0x10000 + ((number - 0xd800) << 10) + int(code[8:], 16) - 0xdc00
            if number > 0x10ffff or 0xd800 <= number <= 0xdfff:
                return code
            return ('\\U%08x' % number).encode('ascii').decode('unicode_escape')
        return _unicode_codes.sub(decode, to_text(value))

    def safe(value, limit=512, decode=True):
        value = display_text(value) if decode else to_text(value)
        if len(value) > limit:
            value = value[:limit] + '...'
        return value.replace('{', '{{')

    def panel_text(value):
        return renpy.text.text.Text(value, style='uds_panel_text', substitute=False)
